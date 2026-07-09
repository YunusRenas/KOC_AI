import os
import json
import csv
import shutil
from datetime import datetime


# ============================================================
# GENEL YARDIMCI FONKSİYONLAR
# ============================================================

def safe_text(value, default="Bilinmiyor"):
    if value is None:
        return default

    value = str(value).strip()

    if value == "":
        return default

    return value


def safe_float(value, default=None):
    try:
        if value is None:
            return default

        value = str(value).replace("%", "").strip()

        if value == "":
            return default

        return float(value)
    except:
        return default


def dosya_adi_temizle(metin):
    metin = safe_text(metin, "bilinmeyen")

    karakterler = {
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
        "Ç": "C",
        "Ğ": "G",
        "İ": "I",
        "Ö": "O",
        "Ş": "S",
        "Ü": "U",
        " ": "_",
        "/": "_",
        "\\": "_",
        ":": "_",
        "*": "_",
        "?": "_",
        "\"": "_",
        "<": "_",
        ">": "_",
        "|": "_",
        "\n": "_",
        "\t": "_"
    }

    for eski, yeni in karakterler.items():
        metin = metin.replace(eski, yeni)

    while "__" in metin:
        metin = metin.replace("__", "_")

    metin = metin.strip("_")

    if metin == "":
        metin = "bilinmeyen"

    return metin


def proje_klasoru_getir():
    backend_klasoru = os.path.dirname(os.path.abspath(__file__))
    proje_klasoru = os.path.dirname(backend_klasoru)

    return proje_klasoru


def transfer_reports_klasoru_getir():
    proje_klasoru = proje_klasoru_getir()

    output_klasoru = os.path.join(
        proje_klasoru,
        "outputs",
        "transfer_reports"
    )

    os.makedirs(output_klasoru, exist_ok=True)

    return output_klasoru


def tarih_formatla(timestamp):
    try:
        return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
    except:
        return "Bilinmiyor"


# ============================================================
# RAPOR METNİNDEN BİLGİ OKUMA
# ============================================================

def rapordan_satir_degeri_al(rapor_metni, baslik):
    if rapor_metni is None:
        return None

    satirlar = str(rapor_metni).splitlines()

    for satir in satirlar:
        temiz_satir = satir.strip()

        if temiz_satir.startswith(baslik + ":"):
            parcalar = temiz_satir.split(":", 1)

            if len(parcalar) == 2:
                return parcalar[1].strip()

    return None


def rapordan_genel_skor_al(rapor_metni):
    deger = rapordan_satir_degeri_al(
        rapor_metni,
        "Genel Transfer Uygunluk Skoru"
    )

    return safe_float(deger)


def rapordan_karar_al(rapor_metni):
    karar = rapordan_satir_degeri_al(
        rapor_metni,
        "KOÇ AI Kararı"
    )

    if karar is None:
        karar = rapordan_satir_degeri_al(
            rapor_metni,
            "Karar"
        )

    return karar


def rapordan_aksiyon_al(rapor_metni):
    aksiyon = rapordan_satir_degeri_al(
        rapor_metni,
        "- Aksiyon"
    )

    if aksiyon is None:
        aksiyon = rapordan_satir_degeri_al(
            rapor_metni,
            "Aksiyon"
        )

    return aksiyon


def rapordan_oyuncu_adi_al(rapor_metni):
    aday_basliklar = [
        "Oyuncu",
        "Oyuncu Adı",
        "Ad Soyad",
        "Futbolcu"
    ]

    for baslik in aday_basliklar:
        deger = rapordan_satir_degeri_al(rapor_metni, baslik)

        if deger is not None:
            return deger

    return None


def rapordan_hedef_takim_al(rapor_metni):
    aday_basliklar = [
        "Hedef Takım",
        "Takım",
        "Transfer Hedefi"
    ]

    for baslik in aday_basliklar:
        deger = rapordan_satir_degeri_al(rapor_metni, baslik)

        if deger is not None:
            return deger

    return None


def rapordan_hedef_taktik_al(rapor_metni):
    aday_basliklar = [
        "Hedef Taktik",
        "Taktik",
        "Taktik Plan"
    ]

    for baslik in aday_basliklar:
        deger = rapordan_satir_degeri_al(rapor_metni, baslik)

        if deger is not None:
            return deger

    return None


# ============================================================
# DOSYA İŞLEMLERİ
# ============================================================

def txt_rapor_kaydet(rapor_metni, dosya_yolu):
    with open(dosya_yolu, "w", encoding="utf-8") as dosya:
        dosya.write(rapor_metni)


def json_metadata_kaydet(metadata, dosya_yolu):
    with open(dosya_yolu, "w", encoding="utf-8") as dosya:
        json.dump(
            metadata,
            dosya,
            ensure_ascii=False,
            indent=4
        )


def latest_rapor_kopyala(txt_dosya_yolu):
    output_klasoru = transfer_reports_klasoru_getir()

    latest_yolu = os.path.join(
        output_klasoru,
        "latest_transfer_report.txt"
    )

    shutil.copyfile(
        txt_dosya_yolu,
        latest_yolu
    )

    return latest_yolu


def rapor_id_olustur(oyuncu_adi, takim_adi, veri_sezonu, veri_ligi, tarih):
    temiz_oyuncu = dosya_adi_temizle(oyuncu_adi)
    temiz_takim = dosya_adi_temizle(takim_adi)
    temiz_sezon = dosya_adi_temizle(veri_sezonu)
    temiz_lig = dosya_adi_temizle(veri_ligi)

    return f"{temiz_oyuncu}_{temiz_takim}_{temiz_sezon}_{temiz_lig}_{tarih}"


def transfer_raporu_oku(dosya_yolu):
    if dosya_yolu is None:
        print("Transfer raporu okunurken hata oluştu:")
        print("Dosya yolu boş geldi.")
        return None

    if not os.path.exists(dosya_yolu):
        print("Transfer raporu okunurken hata oluştu:")
        print("Dosya bulunamadı:")
        print(dosya_yolu)
        return None

    try:
        with open(dosya_yolu, "r", encoding="utf-8") as dosya:
            return dosya.read()

    except Exception as e:
        print("Transfer raporu okunurken hata oluştu:")
        print(repr(e))
        return None


# ============================================================
# INDEX CSV
# ============================================================

def index_csv_yolu_getir():
    output_klasoru = transfer_reports_klasoru_getir()

    return os.path.join(
        output_klasoru,
        "transfer_report_index.csv"
    )


def index_csv_guncelle(metadata):
    index_yolu = index_csv_yolu_getir()

    alanlar = [
        "created_at",
        "report_id",
        "player_name",
        "target_team",
        "target_tactic",
        "data_season",
        "data_league",
        "general_score",
        "decision",
        "action",
        "txt_path",
        "json_path"
    ]

    dosya_var_mi = os.path.exists(index_yolu)

    with open(index_yolu, "a", encoding="utf-8-sig", newline="") as csvfile:
        writer = csv.DictWriter(
            csvfile,
            fieldnames=alanlar
        )

        if not dosya_var_mi:
            writer.writeheader()

        writer.writerow(
            {
                "created_at": metadata.get("created_at"),
                "report_id": metadata.get("report_id"),
                "player_name": metadata.get("player_name"),
                "target_team": metadata.get("target_team"),
                "target_tactic": metadata.get("target_tactic"),
                "data_season": metadata.get("data_season"),
                "data_league": metadata.get("data_league"),
                "general_score": metadata.get("general_score"),
                "decision": metadata.get("decision"),
                "action": metadata.get("action"),
                "txt_path": metadata.get("txt_path"),
                "json_path": metadata.get("json_path")
            }
        )

    return index_yolu


def index_csv_oku():
    index_yolu = index_csv_yolu_getir()

    if not os.path.exists(index_yolu):
        return []

    raporlar = []

    try:
        with open(index_yolu, "r", encoding="utf-8-sig", newline="") as csvfile:
            reader = csv.DictReader(csvfile)

            for row in reader:
                txt_path = row.get("txt_path")

                if txt_path is None:
                    continue

                txt_path = txt_path.strip()

                if txt_path == "":
                    continue

                if not os.path.exists(txt_path):
                    continue

                row["txt_path"] = txt_path
                raporlar.append(row)

        return raporlar

    except Exception as e:
        print("Transfer rapor index dosyası okunurken hata oluştu:")
        print(repr(e))
        return []


# ============================================================
# BOZUK INDEX İÇİN OTOMATİK KURTARMA
# ============================================================

def txt_rapordan_metadata_uret(txt_path):
    rapor_metni = transfer_raporu_oku(txt_path)

    if rapor_metni is None:
        return None

    dosya_adi = os.path.basename(txt_path)
    report_id = os.path.splitext(dosya_adi)[0]

    created_at = tarih_formatla(
        os.path.getmtime(txt_path)
    )

    oyuncu_adi = rapordan_oyuncu_adi_al(rapor_metni)
    hedef_takim = rapordan_hedef_takim_al(rapor_metni)
    hedef_taktik = rapordan_hedef_taktik_al(rapor_metni)
    genel_skor = rapordan_genel_skor_al(rapor_metni)
    karar = rapordan_karar_al(rapor_metni)
    aksiyon = rapordan_aksiyon_al(rapor_metni)

    json_path = os.path.splitext(txt_path)[0] + ".json"

    return {
        "created_at": created_at,
        "report_id": report_id,
        "player_name": safe_text(oyuncu_adi),
        "target_team": safe_text(hedef_takim),
        "target_tactic": safe_text(hedef_taktik),
        "data_season": "Bilinmiyor",
        "data_league": "Bilinmiyor",
        "general_score": genel_skor,
        "decision": safe_text(karar),
        "action": safe_text(aksiyon),
        "txt_path": txt_path,
        "json_path": json_path if os.path.exists(json_path) else ""
    }


def json_dosyalarindan_raporlar_getir():
    output_klasoru = transfer_reports_klasoru_getir()

    raporlar = []

    for dosya_adi in os.listdir(output_klasoru):
        if not dosya_adi.lower().endswith(".json"):
            continue

        json_path = os.path.join(output_klasoru, dosya_adi)

        try:
            with open(json_path, "r", encoding="utf-8") as dosya:
                metadata = json.load(dosya)

            txt_path = metadata.get("txt_path")

            if txt_path is None or txt_path == "":
                continue

            if not os.path.exists(txt_path):
                continue

            metadata["txt_path"] = txt_path
            metadata["json_path"] = json_path

            raporlar.append(metadata)

        except:
            continue

    return raporlar


def txt_dosyalarindan_raporlar_getir():
    output_klasoru = transfer_reports_klasoru_getir()

    raporlar = []

    for dosya_adi in os.listdir(output_klasoru):
        if not dosya_adi.lower().endswith(".txt"):
            continue

        if dosya_adi == "latest_transfer_report.txt":
            continue

        txt_path = os.path.join(output_klasoru, dosya_adi)

        metadata = txt_rapordan_metadata_uret(txt_path)

        if metadata is not None:
            raporlar.append(metadata)

    return raporlar


def raporlari_birlestir(*rapor_listeleri):
    birlesmis = {}

    for liste in rapor_listeleri:
        for rapor in liste:
            txt_path = rapor.get("txt_path")

            if txt_path is None or txt_path == "":
                continue

            if not os.path.exists(txt_path):
                continue

            birlesmis[txt_path] = rapor

    raporlar = list(birlesmis.values())

    raporlar = sorted(
        raporlar,
        key=lambda r: os.path.getmtime(r.get("txt_path")),
        reverse=True
    )

    return raporlar


def index_csv_yeniden_olustur(raporlar):
    index_yolu = index_csv_yolu_getir()

    alanlar = [
        "created_at",
        "report_id",
        "player_name",
        "target_team",
        "target_tactic",
        "data_season",
        "data_league",
        "general_score",
        "decision",
        "action",
        "txt_path",
        "json_path"
    ]

    try:
        with open(index_yolu, "w", encoding="utf-8-sig", newline="") as csvfile:
            writer = csv.DictWriter(
                csvfile,
                fieldnames=alanlar
            )

            writer.writeheader()

            for rapor in reversed(raporlar):
                writer.writerow(
                    {
                        "created_at": rapor.get("created_at"),
                        "report_id": rapor.get("report_id"),
                        "player_name": rapor.get("player_name"),
                        "target_team": rapor.get("target_team"),
                        "target_tactic": rapor.get("target_tactic"),
                        "data_season": rapor.get("data_season"),
                        "data_league": rapor.get("data_league"),
                        "general_score": rapor.get("general_score"),
                        "decision": rapor.get("decision"),
                        "action": rapor.get("action"),
                        "txt_path": rapor.get("txt_path"),
                        "json_path": rapor.get("json_path")
                    }
                )

        return index_yolu

    except Exception as e:
        print("Transfer rapor index dosyası yeniden oluşturulurken hata oluştu:")
        print(repr(e))
        return None


# ============================================================
# ANA KAYDETME FONKSİYONU
# ============================================================

def transfer_raporunu_dosyaya_kaydet(
    rapor_metni,
    oyuncu_adi,
    takim_adi,
    veri_sezonu="2024/2025",
    veri_ligi="EPL",
    taktik_adi=None,
    extra_metadata=None
):
    try:
        output_klasoru = transfer_reports_klasoru_getir()

        tarih = datetime.now().strftime("%Y%m%d_%H%M%S")
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        oyuncu_adi = safe_text(oyuncu_adi)
        takim_adi = safe_text(takim_adi)
        veri_sezonu = safe_text(veri_sezonu, "2024/2025")
        veri_ligi = safe_text(veri_ligi, "EPL")
        taktik_adi = safe_text(taktik_adi, "Bilinmiyor")

        report_id = rapor_id_olustur(
            oyuncu_adi,
            takim_adi,
            veri_sezonu,
            veri_ligi,
            tarih
        )

        txt_dosya_yolu = os.path.join(
            output_klasoru,
            report_id + ".txt"
        )

        json_dosya_yolu = os.path.join(
            output_klasoru,
            report_id + ".json"
        )

        txt_rapor_kaydet(
            rapor_metni,
            txt_dosya_yolu
        )

        genel_skor = rapordan_genel_skor_al(rapor_metni)
        karar = rapordan_karar_al(rapor_metni)
        aksiyon = rapordan_aksiyon_al(rapor_metni)

        metadata = {
            "created_at": created_at,
            "report_id": report_id,
            "player_name": oyuncu_adi,
            "target_team": takim_adi,
            "target_tactic": taktik_adi,
            "data_season": veri_sezonu,
            "data_league": veri_ligi,
            "general_score": genel_skor,
            "decision": karar,
            "action": aksiyon,
            "txt_path": txt_dosya_yolu,
            "json_path": json_dosya_yolu,
            "format": {
                "txt": True,
                "json": True,
                "pdf_ready": False,
                "word_ready": False
            }
        }

        if extra_metadata is not None and isinstance(extra_metadata, dict):
            metadata["extra"] = extra_metadata
        else:
            metadata["extra"] = {}

        json_metadata_kaydet(
            metadata,
            json_dosya_yolu
        )

        latest_yolu = latest_rapor_kopyala(
            txt_dosya_yolu
        )

        index_yolu = index_csv_guncelle(
            metadata
        )

        print("\nRapor dosyaya kaydedildi:")
        print(txt_dosya_yolu)

        print("\nRapor metadata dosyası oluşturuldu:")
        print(json_dosya_yolu)

        print("\nSon rapor kopyası oluşturuldu:")
        print(latest_yolu)

        print("\nRapor index dosyası güncellendi:")
        print(index_yolu)

        return txt_dosya_yolu

    except Exception as e:
        print("Rapor dosyaya kaydedilirken hata oluştu:")
        print(repr(e))
        return None


# ============================================================
# LİSTELEME / OKUMA
# ============================================================

def son_transfer_raporlarini_listele(limit=10):
    """
    Sağlam listeleme sistemi.

    Önce index.csv okur.
    Index bozuksa veya eksikse json/txt dosyalarından raporları geri toplar.
    Sonra index.csv dosyasını yeniden oluşturur.
    """

    index_raporlari = index_csv_oku()
    json_raporlari = json_dosyalarindan_raporlar_getir()
    txt_raporlari = txt_dosyalarindan_raporlar_getir()

    tum_raporlar = raporlari_birlestir(
        index_raporlari,
        json_raporlari,
        txt_raporlari
    )

    if len(tum_raporlar) > 0:
        index_csv_yeniden_olustur(tum_raporlar)

    return tum_raporlar[:limit]


def son_transfer_raporunu_oku():
    output_klasoru = transfer_reports_klasoru_getir()

    latest_yolu = os.path.join(
        output_klasoru,
        "latest_transfer_report.txt"
    )

    if os.path.exists(latest_yolu):
        return transfer_raporu_oku(latest_yolu)

    raporlar = son_transfer_raporlarini_listele(limit=1)

    if len(raporlar) == 0:
        return None

    return transfer_raporu_oku(
        raporlar[0].get("txt_path")
    )