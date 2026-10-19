"""Takım Elo puanı (saf hesaplama, ağ/veritabanı yok).

Yöntem (World Football Elo'dan uyarlandı):
  beklenen  E = 1 / (1 + 10^((R_rakip - R_takım - iç_saha) / 400))
  güncelleme Δ = K × G × (S - E)       S: 1 galibiyet, 0.5 beraberlik, 0 mağlubiyet
  G (gol farkı çarpanı): fark ≤1 → 1, 2 → 1.5, ≥3 → (11 + fark) / 8

Kararlar ve nedenleri:
  - Avrupa kupası maçlarında K daha yüksek: ligleri birbirine bağlayan tek bilgi bu maçlar.
  - Kupa maçlarında K daha düşük: rotasyon yüzünden takımın gerçek gücünü daha az yansıtır.
  - Yeni kulübün başlangıcı: kadro değeri biliniyorsa ondan tahmin edilir (baslangic_fn);
    bilinmiyorsa lig maçıyla geldiyse ligin o anki alt çeyreği (genelde yeni yükselen takım),
    sadece kupa/eleme maçıyla geldiyse "dışarıdan" başlangıç değeri (veri setinin kapsamadığı,
    daha zayıf lig/alt lig takımı). İlk maçlarında K büyütülür ki hızlı otursun.
  - Sezon geçişinde puan %20 kendi liginin ortalamasına çekilir: kadro değişimini yansıtır,
    ligler arası farkı silmez.
"""

from collections import defaultdict
from dataclasses import dataclass, field


BASLANGIC = 1500.0
IC_SAHA = 65.0

K_DEGERI = {
    "league": 20.0,
    "continental": 30.0,
    "cup": 15.0,
}

YENI_KULUP_MAC = 20      # bu kadar maçtan az oynamış kulüpte K büyütülür
YENI_KULUP_KATSAYI = 1.5
SEZON_DONUSU = 0.20


def beklenen(r_ev, r_dep, ic_saha=IC_SAHA):
    """Ev sahibinin beklenen skoru (0-1)."""

    return 1.0 / (1.0 + 10 ** ((r_dep - r_ev - ic_saha) / 400.0))


def gol_farki_carpani(fark):
    fark = abs(fark)

    if fark <= 1:
        return 1.0

    if fark == 2:
        return 1.5

    return (11.0 + fark) / 8.0


def sonuc(gol_ev, gol_dep):
    if gol_ev > gol_dep:
        return 1.0

    if gol_ev < gol_dep:
        return 0.0

    return 0.5


@dataclass
class EloSistemi:
    puan: dict = field(default_factory=dict)          # kulüp → puan
    mac_sayisi: dict = field(default_factory=lambda: defaultdict(int))
    lig: dict = field(default_factory=dict)            # kulüp → son oynadığı lig
    sezon: dict = field(default_factory=dict)          # kulüp → son oynadığı sezon
    # (lig, sezon) → o sezona girilirken ligin ortalaması. Bir kez alınır ki sezon dönüşü
    # maç sırasından bağımsız olsun (ilk dönen takım ortalamayı değiştirmesin).
    sezon_basi_ortalama: dict = field(default_factory=dict)
    # İsteğe bağlı: (kulüp, lig_ref, tarih) → başlangıç puanı ya da None. Kadro değerinden
    # tahmin için kullanılır; None dönerse aşağıdaki kurallar uygulanır.
    baslangic_fn: object = None
    # Ligi bilinmeyen (sadece kupa/eleme maçında görülen) kulübün başlangıç puanı
    disaridan_baslangic: float = BASLANGIC
    k_degeri: dict = field(default_factory=lambda: dict(K_DEGERI))

    def lig_puanlari(self, lig_ref):
        return [self.puan[k] for k, l in self.lig.items() if l == lig_ref and k in self.puan]

    def lig_ortalamasi(self, lig_ref):
        puanlar = self.lig_puanlari(lig_ref)
        return sum(puanlar) / len(puanlar) if puanlar else None

    def _baslangic_puani(self, kulup, lig_ref, yerel_lig, tarih):
        if self.baslangic_fn is not None:
            tahmin = self.baslangic_fn(kulup, lig_ref if yerel_lig else None, tarih)

            if tahmin is not None:
                return tahmin

        if not yerel_lig:
            return self.disaridan_baslangic

        puanlar = sorted(self.lig_puanlari(lig_ref)) if lig_ref else []

        if len(puanlar) >= 4:
            return puanlar[len(puanlar) // 4]  # alt çeyrek

        return BASLANGIC

    def _hazirla(self, kulup, lig_ref, sezon, yerel_lig, tarih=None):
        if kulup not in self.puan:
            self.puan[kulup] = self._baslangic_puani(kulup, lig_ref, yerel_lig, tarih)

        if sezon is not None and kulup in self.sezon and self.sezon[kulup] != sezon:
            anahtar = (self.lig.get(kulup), sezon)

            if anahtar not in self.sezon_basi_ortalama:
                self.sezon_basi_ortalama[anahtar] = self.lig_ortalamasi(anahtar[0])

            ortalama = self.sezon_basi_ortalama[anahtar]

            if ortalama is not None:
                self.puan[kulup] = (1 - SEZON_DONUSU) * self.puan[kulup] + SEZON_DONUSU * ortalama

        if sezon is not None:
            self.sezon[kulup] = sezon

        # Kulübün "ligi" sadece lig maçlarından öğrenilir (kupa/Avrupa maçı ligini değiştirmez)
        if yerel_lig and lig_ref:
            self.lig[kulup] = lig_ref

    def oyna(self, ev, dep, gol_ev, gol_dep, tur="league", lig_ref=None, sezon=None, tarih=None):
        """Maçı işler; maç ÖNCESİ puanları ve ev sahibinin beklenen skorunu döndürür."""

        yerel_lig = tur == "league"
        self._hazirla(ev, lig_ref, sezon, yerel_lig, tarih)
        self._hazirla(dep, lig_ref, sezon, yerel_lig, tarih)

        r_ev, r_dep = self.puan[ev], self.puan[dep]
        e = beklenen(r_ev, r_dep)
        s = sonuc(gol_ev, gol_dep)
        g = gol_farki_carpani(gol_ev - gol_dep)
        k = self.k_degeri.get(tur, self.k_degeri["league"])

        k_ev = k * (YENI_KULUP_KATSAYI if self.mac_sayisi[ev] < YENI_KULUP_MAC else 1.0)
        k_dep = k * (YENI_KULUP_KATSAYI if self.mac_sayisi[dep] < YENI_KULUP_MAC else 1.0)

        self.puan[ev] = r_ev + k_ev * g * (s - e)
        self.puan[dep] = r_dep - k_dep * g * (s - e)
        self.mac_sayisi[ev] += 1
        self.mac_sayisi[dep] += 1

        return r_ev, r_dep, e
