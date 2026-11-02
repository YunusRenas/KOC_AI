"""Niyet sınıflandırma: makine öğrenmesi (TF-IDF + lojistik) ile derin öğrenme (ince ayarlı
multilingual-e5-small) yarışır; iyi olan kalır.

Kullanım:  python -m assistant.niyet            (iki modeli eğitir, ölçer, kazananı kaydeder)
           python -m assistant.niyet --sadece-ml

Ölçüm:
  - test: eğitimde HİÇ görülmemiş şablonlardan üretilen örnekler (cümle kalıbı sızıntısı yok)
  - geliştirme: kullanıcının 30 sorusu (docs/asistan_gelistirme_seti.json), gerçek varlık
    çıkarma hattından geçirilerek. Bu sorular şablonları yazarken görüldüğü için iyimserdir;
    asıl ölçüm kullanıcının sonra yazacağı görülmemiş sorularla yapılacak.
Kazanan: test macro-F1 (eşitlikte geliştirme isabeti, sonra hız).
Güven eşiği: test setinde kabul edilen tahminlerin %95'i doğru olacak en düşük olasılık;
altında kalan sorulara asistan "anlamadım, şunu mu demek istedin?" der.
"""

import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.pipeline import FeatureUnion, make_pipeline

from assistant.veri_uret import NIYETLER, sablon_bol, uret
from ml.common import KART_DIR, MODEL_DIR, meta_oku, meta_yaz


AD = "intent_model"
DL_TABAN = "intfloat/multilingual-e5-small"
ML_DOSYA = MODEL_DIR / "intent_ml.joblib"
DL_DIZIN = MODEL_DIR / "intent_dl"
GELISTIRME = Path(__file__).resolve().parents[2] / "docs" / "asistan_gelistirme_seti.json"
ETIKETLER = list(NIYETLER)
HEDEF_KESINLIK = 0.95
KULLANILAN_ESIK = 0.0


# ---------------- veri ----------------

def veri():
    egitim_s, test_s = sablon_bol()
    return uret(egitim_s, ornek_sayisi=400, tohum=11), uret(test_s, ornek_sayisi=120, tohum=23)


def gelistirme_seti():
    """Kullanıcının soruları gerçek hattan (varlık çıkarma + maskeleme) geçirilir; veritabanı gerekir."""

    from assistant.varliklar import cikar

    sorular = json.loads(GELISTIRME.read_text(encoding="utf-8"))["sorular"]
    return [(cikar(s["metin"]).masked, s["niyet"], s["no"]) for s in sorular]


# ---------------- ML ----------------

class MLModel:
    ad = "ml_tfidf_logreg"

    def __init__(self, boru=None):
        self.boru = boru

    def egit(self, metinler, etiketler):
        ozellik = FeatureUnion([
            ("harf", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), lowercase=False, sublinear_tf=True, min_df=2)),
            ("kelime", TfidfVectorizer(ngram_range=(1, 2), lowercase=False, sublinear_tf=True)),
        ])
        self.boru = make_pipeline(ozellik, LogisticRegression(C=8.0, max_iter=3000, class_weight="balanced"))
        self.boru.fit(metinler, etiketler)
        return self

    def olasilik(self, metinler):
        p = self.boru.predict_proba(metinler)
        sira = [list(self.boru.classes_).index(e) for e in ETIKETLER]
        return p[:, sira]

    def kaydet(self):
        joblib.dump(self.boru, ML_DOSYA)

    @classmethod
    def yukle(cls):
        return cls(joblib.load(ML_DOSYA))


# ---------------- DL ----------------

class DLModel:
    ad = "dl_e5_small"
    MAKS_UZUNLUK = 48

    def __init__(self, model=None, tokenizer=None, cihaz="cpu"):
        self.model, self.tokenizer, self.cihaz = model, tokenizer, cihaz

    @staticmethod
    def _hazirla(metinler):
        return ["query: " + m for m in metinler]          # e5 modellerinin beklediği önek

    def egit(self, metinler, etiketler, donem=4, parti=32, oran=5e-5, tohum=13):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

        torch.manual_seed(tohum)
        self.cihaz = "cuda" if torch.cuda.is_available() else "cpu"
        self.tokenizer = AutoTokenizer.from_pretrained(DL_TABAN)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            DL_TABAN, num_labels=len(ETIKETLER), id2label=dict(enumerate(ETIKETLER)),
            label2id={e: i for i, e in enumerate(ETIKETLER)},
        ).to(self.cihaz)

        kod = self.tokenizer(self._hazirla(metinler), padding=True, truncation=True, max_length=self.MAKS_UZUNLUK,
                             return_tensors="pt")
        y = torch.tensor([ETIKETLER.index(e) for e in etiketler])
        n = len(y)
        adim = donem * ((n + parti - 1) // parti)
        opt = torch.optim.AdamW(self.model.parameters(), lr=oran, weight_decay=0.01)
        plan = get_linear_schedule_with_warmup(opt, int(0.1 * adim), adim)
        olcek = torch.amp.GradScaler(enabled=self.cihaz == "cuda")
        uretec = torch.Generator().manual_seed(tohum)

        self.model.train()
        for d in range(donem):
            sira = torch.randperm(n, generator=uretec)
            toplam = 0.0
            for i in range(0, n, parti):
                j = sira[i:i + parti]
                with torch.autocast(self.cihaz, enabled=self.cihaz == "cuda"):
                    cikti = self.model(input_ids=kod["input_ids"][j].to(self.cihaz),
                                       attention_mask=kod["attention_mask"][j].to(self.cihaz),
                                       labels=y[j].to(self.cihaz))
                opt.zero_grad()
                olcek.scale(cikti.loss).backward()
                olcek.step(opt)
                olcek.update()
                plan.step()
                toplam += float(cikti.loss) * len(j)
            print(f"  DL dönem {d + 1}/{donem}: kayıp {toplam / n:.4f}")

        self.model.eval()
        return self

    def olasilik(self, metinler, parti=64):
        import torch

        sonuc = []
        with torch.no_grad():
            for i in range(0, len(metinler), parti):
                kod = self.tokenizer(self._hazirla(metinler[i:i + parti]), padding=True, truncation=True,
                                     max_length=self.MAKS_UZUNLUK, return_tensors="pt").to(self.cihaz)
                sonuc.append(torch.softmax(self.model(**kod).logits.float(), dim=-1).cpu().numpy())
        return np.vstack(sonuc)

    def cpu_ya(self):
        self.model.to("cpu")
        self.cihaz = "cpu"
        return self

    def kaydet(self):
        DL_DIZIN.mkdir(parents=True, exist_ok=True)
        self.model.save_pretrained(DL_DIZIN)
        self.tokenizer.save_pretrained(DL_DIZIN)

    @classmethod
    def yukle(cls):
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        model = AutoModelForSequenceClassification.from_pretrained(DL_DIZIN).eval()
        return cls(model, AutoTokenizer.from_pretrained(DL_DIZIN), "cpu")


class DLGomuluModel:
    """Dil modeli sabit (ince ayar yok): cümlenin anlam vektörü (ortalama havuzlama) + lojistik regresyon.

    Az veride ince ayardan daha kararlı olabilir; eğitimi saniyeler sürer.
    """

    ad = "dl_e5_embed_logreg"
    DIZIN = MODEL_DIR / "intent_dl_embed"

    def __init__(self, kodlayici=None, tokenizer=None, siniflayici=None, cihaz="cpu"):
        self.kodlayici, self.tokenizer, self.siniflayici, self.cihaz = kodlayici, tokenizer, siniflayici, cihaz

    def _vektor(self, metinler, parti=128):
        import torch

        sonuc = []
        with torch.no_grad():
            for i in range(0, len(metinler), parti):
                kod = self.tokenizer(DLModel._hazirla(metinler[i:i + parti]), padding=True, truncation=True,
                                     max_length=DLModel.MAKS_UZUNLUK, return_tensors="pt").to(self.cihaz)
                gizli = self.kodlayici(**kod).last_hidden_state
                maske = kod["attention_mask"].unsqueeze(-1).to(gizli.dtype)
                v = (gizli * maske).sum(1) / maske.sum(1)
                sonuc.append(torch.nn.functional.normalize(v, dim=-1).float().cpu().numpy())
        return np.vstack(sonuc)

    def egit(self, metinler, etiketler):
        import torch
        from transformers import AutoModel, AutoTokenizer

        self.cihaz = "cuda" if torch.cuda.is_available() else "cpu"
        self.tokenizer = AutoTokenizer.from_pretrained(DL_TABAN)
        self.kodlayici = AutoModel.from_pretrained(DL_TABAN).to(self.cihaz).eval()
        self.siniflayici = LogisticRegression(C=20.0, max_iter=5000, class_weight="balanced")
        self.siniflayici.fit(self._vektor(metinler), etiketler)
        return self

    def olasilik(self, metinler):
        p = self.siniflayici.predict_proba(self._vektor(metinler))
        sira = [list(self.siniflayici.classes_).index(e) for e in ETIKETLER]
        return p[:, sira]

    def cpu_ya(self):
        self.kodlayici.to("cpu")
        self.cihaz = "cpu"
        return self

    def kaydet(self):
        self.DIZIN.mkdir(parents=True, exist_ok=True)
        self.kodlayici.save_pretrained(self.DIZIN)
        self.tokenizer.save_pretrained(self.DIZIN)
        joblib.dump(self.siniflayici, self.DIZIN / "siniflayici.joblib")

    @classmethod
    def yukle(cls):
        from transformers import AutoModel, AutoTokenizer

        return cls(AutoModel.from_pretrained(cls.DIZIN).eval(), AutoTokenizer.from_pretrained(cls.DIZIN),
                   joblib.load(cls.DIZIN / "siniflayici.joblib"), "cpu")


class KarmaModel:
    """ML ve ince ayarlı DL olasılıklarının ortalaması: biri yüzey kalıplarını, diğeri anlamı yakalar.

    Tek başına DL yanlışken de çok emin olabiliyor; ML ile ortalama güveni daha dürüst kılar.
    """

    ad = "ensemble_ml_dl"

    def __init__(self, ml=None, dl=None):
        self.ml, self.dl = ml, dl

    def egit(self, metinler, etiketler, **dl_ayar):
        self.ml = MLModel().egit(metinler, etiketler)
        self.dl = DLModel().egit(metinler, etiketler, **dl_ayar)
        return self

    def olasilik(self, metinler):
        return 0.5 * self.ml.olasilik(metinler) + 0.5 * self.dl.olasilik(metinler)

    def cpu_ya(self):
        self.dl.cpu_ya()
        return self

    def kaydet(self):
        self.ml.kaydet()
        self.dl.kaydet()

    @classmethod
    def yukle(cls):
        return cls(MLModel.yukle(), DLModel.yukle())


MODEL_SINIFLARI = {m.ad: m for m in (MLModel, DLModel, DLGomuluModel, KarmaModel)}
ACIKLAMA = {
    "ml_tfidf_logreg": "ML: TF-IDF (harf 2-5 + kelime 1-2) + lojistik regresyon",
    "dl_e5_small": "DL: multilingual-e5-small, ince ayar",
    "dl_e5_embed_logreg": "DL: multilingual-e5-small anlam vektörü (sabit) + lojistik regresyon",
    "ensemble_ml_dl": "Topluluk: ML + DL ince ayar (olasılık ortalaması)",
}


# ---------------- ölçüm ----------------

def olc(model, test, gelistirme):
    metinler, gercek = [m for m, _ in test], [e for _, e in test]
    p = model.olasilik(metinler)
    tahmin = [ETIKETLER[i] for i in p.argmax(axis=1)]

    sonuc = {
        "test_accuracy": round(accuracy_score(gercek, tahmin), 4),
        "test_macro_f1": round(f1_score(gercek, tahmin, average="macro"), 4),
        "test_report": classification_report(gercek, tahmin, output_dict=True, zero_division=0),
    }

    # Bilgi için: kabul edilenlerin HEDEF_KESINLIK kadarı doğru olacak en düşük eşik
    maks = p.max(axis=1)
    dogru = np.array(tahmin) == np.array(gercek)
    esik_hedef = None
    for t in np.round(np.arange(0.0, 0.96, 0.05), 2):
        kabul = maks >= t
        if kabul.sum() and dogru[kabul].mean() >= HEDEF_KESINLIK:
            esik_hedef = float(t)
            break
    # Kullanılan eşik sabit (kullanıcı kararı 2026-11-02): asistan her soruya cevap verir; yanlış niyette
    # "şunu mu demek istediniz" alternatifleri zaten gösteriliyor. Hedef eşik 0,8'de soruların ~%46'sı geri sorulurdu.
    kabul = maks >= KULLANILAN_ESIK
    sonuc |= {"threshold": KULLANILAN_ESIK, "coverage_at_threshold": round(float(kabul.mean()), 4),
              "precision_at_threshold": round(float(dogru[kabul].mean()), 4) if kabul.any() else None,
              "threshold_for_target_precision": esik_hedef}

    if gelistirme:
        gp = model.olasilik([m for m, _, _ in gelistirme])
        sira = np.argsort(-gp, axis=1)
        gtahmin = [ETIKETLER[i] for i in sira[:, 0]]
        ikinci = [ETIKETLER[i] for i in sira[:, 1]]
        sonuc["dev_accuracy"] = round(float(np.mean([t == e for t, (_, e, _) in zip(gtahmin, gelistirme)])), 4)
        sonuc["dev_top2"] = round(float(np.mean([e in (a, b) for a, b, (_, e, _) in zip(gtahmin, ikinci, gelistirme)])), 4)
        sonuc["dev_errors"] = [
            {"no": no, "masked": m, "expected": e, "predicted": t, "p": round(float(gp[i].max()), 3)}
            for i, ((m, e, no), t) in enumerate(zip(gelistirme, gtahmin)) if t != e
        ]

    # Sunucuda ekran kartı olmayacak: tek soru için işlemcide süre
    ornek = metinler[:200]
    t0 = time.perf_counter()
    for m in ornek:
        model.olasilik([m])
    sonuc["cpu_ms_per_query"] = round(1000 * (time.perf_counter() - t0) / len(ornek), 2)
    return sonuc


def model_karti(sonuclar, kazanan, n_egitim, n_test):
    def satir(ad, s):
        return (f"| {ad} | {s['test_accuracy']:.3f} | {s['test_macro_f1']:.3f} | {s.get('dev_accuracy', '—')} | "
                f"{s.get('dev_top2', '—')} | {s['cpu_ms_per_query']} |")

    tablo = "\n".join(satir(ACIKLAMA[ad], s) for ad, s in sonuclar.items())
    k = sonuclar[kazanan]
    hatalar = "\n".join(f"| {h['no']} | `{h['masked']}` | {h['expected']} | {h['predicted']} | {h['p']} |"
                        for h in k.get("dev_errors", []))
    sinif = "\n".join(f"| {e} | {k['test_report'][e]['precision']:.2f} | {k['test_report'][e]['recall']:.2f} | "
                      f"{k['test_report'][e]['f1-score']:.2f} |" for e in ETIKETLER if e in k["test_report"])
    (KART_DIR / "intent.md").write_text(
        f"""# Model kartı: Asistan niyet modeli

Üretim: `python -m assistant.niyet`

## Ne yapar
Soruyu {len(ETIKETLER)} niyetten birine ayırır (oyuncu profili, istatistik, sakatlık, gol dökümü,
karşılaştırma, oyuncu bulma, benzer oyuncu, takım analizi, sıradaki maç, maç tahmini, izleme listesi
göster/ekle/çıkar, taktik tavsiye, selam/yardım, kapsam dışı). Oyuncu ve kulüp adları önce
`assistant/varliklar.py` ile bulunup maskelenir; model isimleri değil soru kalıbını görür.
Dış hizmet yok, internet gerekmez.

## Veri
Şablonlardan üretilmiş Türkçe + İngilizce sorular (`assistant/veri_uret.py`), yazım hatası eklenmiş.
Eğitim: {n_egitim:,} örnek. Test: {n_test:,} örnek, **eğitimde hiç kullanılmayan şablonlardan** (cümle kalıbı
düzeyinde ayrım; aynı kalıbın varyasyonları teste sızmaz).
Geliştirme seti: kullanıcının 30 sorusu (`docs/asistan_gelistirme_seti.json`). Şablonlar yazılırken bu sorular
görüldüğü için bu sayı iyimserdir; asıl ölçüm kullanıcının yeni, görülmemiş sorularıyla yapılacak.

## Karşılaştırma
| Model | Test isabet | Test macro-F1 | Geliştirme isabet | Geliştirme ilk-2 | İşlemcide ms/soru |
|---|---|---|---|---|---|
{tablo}

**Kazanan: {kazanan}** (ölçüt: test macro-F1, eşitlikte geliştirme isabeti, sonra hız).

Güven eşiği {k['threshold']}: test setinde soruların %{k['coverage_at_threshold'] * 100:.1f}'i kabul edilir,
kabul edilenlerin %{(k['precision_at_threshold'] or 0) * 100:.1f}'i doğru. Eşiğin altındaki sorularda asistan
"anlamadım" der ve en olası iki niyeti öneri olarak sunar. Eşik bilerek düşük tutuluyor (kullanıcı kararı
2026-11-02): kabul edilenlerin %{HEDEF_KESINLIK * 100:.0f}'i doğru olsun diye gereken eşik
{k.get('threshold_for_target_precision')} olurdu ve asistan çok sık geri sorardı.

### Sınıf bazında (kazanan, test)
| Niyet | Kesinlik | Duyarlılık | F1 |
|---|---|---|---|
{sinif}

### Geliştirme setinde yanlış sınıflananlar (kazanan)
| No | Maskeli soru | Beklenen | Tahmin | Olasılık |
|---|---|---|---|---|
{hatalar or "| — | — | — | — | — |"}

## Sınırlar
- Öğretilen 16 niyetin dışındaki istekleri anlamaz; "kapsam dışı" ya da düşük güvenle "anlamadım" der.
- Şablonlardan üretilmiş veriyle eğitildi; gerçek kullanıcı soruları ve 👍/👎 geri bildirimiyle yeniden eğitilecek.
- Bir soruda birden çok istek varsa ("X'in yaşı ve sakatlıkları") tek niyet seçilir.
""",
        encoding="utf-8",
    )


def main(argv):
    sadece_ml = "--sadece-ml" in argv
    egitim, test = veri()
    print(f"Eğitim {len(egitim):,}, test {len(test):,} örnek")

    try:
        gelistirme = gelistirme_seti()
    except Exception as hata:                       # veritabanı yoksa geliştirme ölçümü atlanır
        print(f"Geliştirme seti atlandı: {hata}")
        gelistirme = None

    metinler, etiketler = [m for m, _ in egitim], [e for _, e in egitim]
    modeller = {"ml_tfidf_logreg": MLModel().egit(metinler, etiketler)}
    if not sadece_ml:
        donem = int(argv[argv.index("--donem") + 1]) if "--donem" in argv else 10
        oran = float(argv[argv.index("--oran") + 1]) if "--oran" in argv else 8e-5
        print(f"DL eğitiliyor (ekran kartı, {donem} dönem, öğrenme hızı {oran})...")
        modeller["dl_e5_small"] = DLModel().egit(metinler, etiketler, donem=donem, oran=oran)
        modeller["dl_e5_embed_logreg"] = DLGomuluModel().egit(metinler, etiketler)
        modeller["ensemble_ml_dl"] = KarmaModel(modeller["ml_tfidf_logreg"], modeller["dl_e5_small"])

    sonuclar = {}
    for ad, model in modeller.items():
        if hasattr(model, "cpu_ya"):
            gpu = olc(model, test, gelistirme)       # isabet aynı; süre işlemcide ölçülsün
            model.cpu_ya()
            gpu["cpu_ms_per_query"] = olc(model, test[:200], None)["cpu_ms_per_query"]
            sonuclar[ad] = gpu
        else:
            sonuclar[ad] = olc(model, test, gelistirme)
        s = sonuclar[ad]
        print(f"{ad}: test isabet {s['test_accuracy']}, macro-F1 {s['test_macro_f1']}, "
              f"geliştirme {s.get('dev_accuracy')}, ilk-2 {s.get('dev_top2')}, {s['cpu_ms_per_query']} ms/soru")

    kazanan = max(sonuclar, key=lambda a: (sonuclar[a]["test_macro_f1"], sonuclar[a].get("dev_accuracy") or 0,
                                          -sonuclar[a]["cpu_ms_per_query"]))

    # Ölçüm bitti: kullanılacak model BÜTÜN şablonlarla yeniden eğitilir (test şablonlarındaki
    # kalıplar da öğrenilsin). Yayımlanan sayılar yukarıdaki ayrılmış-şablon ölçümüdür.
    tum = uret(NIYETLER, ornek_sayisi=500, tohum=31)
    tm, te = [m for m, _ in tum], [e for _, e in tum]
    print(f"Kazanan {kazanan}; bütün şablonlarla ({len(tum):,} örnek) yeniden eğitiliyor...")
    dl_ayar = {"donem": donem, "oran": oran} if not sadece_ml else {}
    sinif = MODEL_SINIFLARI[kazanan]
    nihai = sinif().egit(tm, te, **dl_ayar) if sinif in (DLModel, KarmaModel) else sinif().egit(tm, te)
    nihai.kaydet()
    if kazanan not in ("ml_tfidf_logreg", "ensemble_ml_dl"):
        MLModel().egit(tm, te).kaydet()               # yedek: DL yüklenemezse kullanılır
    nihai_gelistirme = olc(nihai.cpu_ya() if hasattr(nihai, "cpu_ya") else nihai, test[:50], gelistirme)

    meta_yaz(AD, {
        "winner": kazanan, "labels": ETIKETLER, "threshold": sonuclar[kazanan]["threshold"],
        "metrics": {ad: {k: v for k, v in s.items() if k != "test_report"} for ad, s in sonuclar.items()},
        "n_train": len(egitim), "n_test": len(test), "n_final": len(tum),
        # Bütün şablonlarla eğitilmiş nihai modelin kullanıcı sorularındaki sonucu (iyimser: şablonlar
        # bu soruları görerek yazıldı); asıl ölçüm kör sınavda
        "final_dev": {k: nihai_gelistirme.get(k) for k in ("dev_accuracy", "dev_top2", "dev_errors")},
    })
    model_karti(sonuclar, kazanan, len(egitim), len(test))
    print(f"Kazanan: {kazanan} → models/{AD}.json, docs/models/intent.md")


# ---------------- çalışma anı ----------------

class NiyetTahmincisi:
    """Kaydedilmiş kazananı yükler. Dönen: [(niyet, olasılık), ...] büyükten küçüğe."""

    def __init__(self):
        self.meta = meta_oku(AD)
        if self.meta is None:
            raise RuntimeError("Niyet modeli eğitilmemiş: python -m assistant.niyet")
        try:
            self.model = MODEL_SINIFLARI[self.meta["winner"]].yukle()
        except Exception:
            self.model = MLModel.yukle()                # DL kütüphaneleri yoksa ML yedeği
        self.esik = self.meta["threshold"]

    def tahmin(self, maskeli, k=3):
        p = self.model.olasilik([maskeli])[0]
        sira = np.argsort(-p)[:k]
        return [(ETIKETLER[i], float(p[i])) for i in sira]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")      # konsol cp1254 iken "→" yazdırma hatası
    main(sys.argv[1:])
