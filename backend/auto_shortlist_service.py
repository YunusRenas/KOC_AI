from team_analysis_service import takim_oyuncularini_getir
from team_need_service import (
    takim_profil_sayilari_hesapla,
    ihtiyac_onceligi_belirle,
    ana_rol_onerisi_belirle
)
from shortlist_engine import transfer_kisa_liste_raporu_olustur


# ============================================================
# YARDIMCI FONKSİYONLAR
# ============================================================

def safe_text(value, default="Bilinmiyor"):
    if value is None:
        return default

    value = str(value).strip()

    if value == "":
        return default

    return value


def safe_int(value, default=0):
    try:
        if value is None:
            return default
        return int(value)
    except:
        return default


def safe_float(value, default=0):
    try:
        if value is None:
            return default
        return float(value)
    except:
        return default


def format_number(value, digit=2):
    try:
        return round(float(value), digit)
    except:
        return 0


# ============================================================
# İHTİYAÇ ÖZETİ
# ============================================================

def ihtiyac_ozeti_olustur(ihtiyaclar):
    if len(ihtiyaclar) == 0:
        return "Belirgin ihtiyaç bulunamadı."

    metin = ""

    for sira, ihtiyac in enumerate(ihtiyaclar, start=1):
        metin += f"""
{sira}. İhtiyaç: {ihtiyac.get('need', 'Bilinmiyor')}
Öncelik: {ihtiyac.get('priority', 'Bilinmiyor')}
Otomatik Rol Önerisi: {ihtiyac.get('role', 'balanced')}
Gerekçe: {ihtiyac.get('reason', 'Bilinmiyor')}
"""

    return metin


def profil_sayilari_ozeti_olustur(sayilar):
    return f"""
Yeterli dakika alan oyuncu: {sayilar.get('reliable_count', 0)}
Yüksek dakika alan oyuncu: {sayilar.get('high_minutes_count', 0)}
32 yaş üstü yüksek dakika alan oyuncu: {sayilar.get('old_core_count', 0)}

Skorer profil sayısı: {sayilar.get('scorer_count', 0)}
Elit skorer profil sayısı: {sayilar.get('elite_scorer_count', 0)}

Yaratıcı profil sayısı: {sayilar.get('creator_count', 0)}
Elit yaratıcı profil sayısı: {sayilar.get('elite_creator_count', 0)}

Dengeli hücumcu profil sayısı: {sayilar.get('balanced_attacker_count', 0)}
Yüksek skor katkısı veren oyuncu sayısı: {sayilar.get('high_contributor_count', 0)}
Elit skor katkısı veren oyuncu sayısı: {sayilar.get('elite_contributor_count', 0)}
"""


# ============================================================
# ANA OTOMATİK KISA LİSTE
# ============================================================

def otomatik_rol_belirle(
    takim_adi,
    season="2024/2025",
    competition="EPL",
    min_minutes=700
):
    oyuncular = takim_oyuncularini_getir(
        takim_adi,
        season,
        competition,
        min_minutes,
        200
    )

    if len(oyuncular) == 0:
        return {
            "players": [],
            "profile_counts": {},
            "needs": [
                {
                    "priority": "Bilinmiyor",
                    "need": "Veri bulunamadı",
                    "role": "balanced",
                    "reason": "Bu takım için yeterli oyuncu verisi bulunamadı. Varsayılan rol balanced seçildi."
                }
            ],
            "recommended_role": "balanced"
        }

    sayilar = takim_profil_sayilari_hesapla(oyuncular)
    ihtiyaclar = ihtiyac_onceligi_belirle(sayilar, oyuncular)
    onerilen_rol = ana_rol_onerisi_belirle(ihtiyaclar)

    return {
        "players": oyuncular,
        "profile_counts": sayilar,
        "needs": ihtiyaclar,
        "recommended_role": onerilen_rol
    }


def takim_ihtiyacina_gore_kisa_liste_raporu_olustur(
    takim_adi,
    hedef_taktik,
    season="2024/2025",
    competition="EPL",
    min_minutes=700,
    top_n=10
):
    analiz = otomatik_rol_belirle(
        takim_adi,
        season,
        competition,
        min_minutes
    )

    onerilen_rol = analiz["recommended_role"]

    kisa_liste_raporu = transfer_kisa_liste_raporu_olustur(
        takim_adi,
        hedef_taktik,
        onerilen_rol,
        season,
        competition,
        min_minutes,
        top_n
    )

    rapor = f"""
========================================
      KOÇ AI OTOMATİK TRANSFER KISA LİSTE
========================================

Hedef Takım: {takim_adi}
Hedef Taktik: {hedef_taktik}
Veri Sezonu: {season}
Veri Ligi: {competition}
Minimum Dakika: {min_minutes}
Listelenecek Aday Sayısı: {top_n}

Otomatik Seçilen Rol Tipi: {onerilen_rol}

========================================
1. TAKIM İHTİYAÇ ÖZETİ
========================================

{profil_sayilari_ozeti_olustur(analiz['profile_counts'])}

========================================
2. ÖNCELİKLİ İHTİYAÇLAR
========================================

{ihtiyac_ozeti_olustur(analiz['needs'])}

========================================
3. OTOMATİK KARAR
========================================

KOÇ AI bu takım için kısa liste rol tipini otomatik olarak seçti:

{onerilen_rol}

Bu rol, takımın mevcut kadrosundaki skorerlik, yaratıcılık,
dengeli hücum katkısı, yaş riski ve skor katkısı derinliği verilerine göre seçildi.

========================================
4. OLUŞTURULAN KISA LİSTE
========================================

{kisa_liste_raporu}
"""

    return {
        "report": rapor,
        "recommended_role": onerilen_rol
    }