"""Akıllı sakatlık taraması: her hafta hangi oyuncuların sakatlık geçmişi yeniden indirilecek?

Her oyuncunun sayfasını her hafta indirmek ~11 saat sürüyordu. Bunun yerine yalnız değişmiş
olması muhtemel oyuncular indirilir (bkz. docs/superpowers/specs/2026-11-19-akilli-sakatlik-taramasi-design.md):

  1. fotmob     — son 14 günün maçlarında FotMob'da "sakat" görünenler
  2. tm_listesi — Transfermarkt'ın lig "sakat oyuncular" listesindekiler
  3. acik       — bitiş tarihi boş ya da ileride olan sakatlığı olanlar (iyileşince bitişi yakalamak için)
  4. yeni       — hiç kontrol edilmemiş (kadroya yeni gelen)
  5. sirali     — kalanlardan en uzun süredir bakılmamış olanlar, kadronun 1/12'si kadar
"""

import math

import pandas as pd


KOTA_BOLEN = 12
FOTMOB_PENCERE_GUN = 14


def acik_sakatliklar(onceki, bugun):
    """Önceki sakatlık görüntüsünde bitişi boş ya da bugünden sonra olan oyuncular."""

    if onceki is None or onceki.empty or "date_until" not in onceki.columns:
        return set()

    bitis = pd.to_datetime(onceki["date_until"], errors="coerce")
    acik = bitis.isna() | (bitis > pd.Timestamp(bugun))

    return {int(i) for i in onceki.loc[acik, "player_tm_id"]}


def secilecekler(kadro, isaretler, kontroller, kota_bolen=KOTA_BOLEN):
    """Kadro + işaretler + son kontrol tarihleri → {tm_id: neden}.

    İşaretler sözlüğün sırasıyla öncelik alır; sonra 'yeni', sonra en eski kontrol önce 'sirali'.
    """

    kadro_kumesi = set(kadro)
    secim = {}

    for neden, kimlikler in isaretler.items():
        for tm_id in sorted(kimlikler & kadro_kumesi):
            secim.setdefault(tm_id, neden)

    for tm_id in kadro:
        if tm_id not in kontroller:
            secim.setdefault(tm_id, "yeni")

    kalanlar = sorted((kontroller[i], i) for i in kadro_kumesi if i not in secim)

    for _, tm_id in kalanlar[:math.ceil(len(kadro_kumesi) / kota_bolen)]:
        secim[tm_id] = "sirali"

    return secim
