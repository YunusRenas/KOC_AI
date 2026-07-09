from team_analysis_service import takim_oyuncularini_getir


# ============================================================
# YARDIMCI FONKSİYONLAR
# ============================================================

def safe_float(value, default=0):
    try:
        if value is None:
            return default
        return float(value)
    except:
        return default


def safe_int(value, default=0):
    try:
        if value is None:
            return default
        return int(value)
    except:
        return default


def safe_text(value, default="Bilinmiyor"):
    if value is None:
        return default

    value = str(value).strip()

    if value == "":
        return default

    return value


def format_number(value, digit=2):
    try:
        return round(float(value), digit)
    except:
        return 0


def ilk_n_oyuncu(oyuncular, key, n=5):
    sirali = sorted(
        oyuncular,
        key=lambda x: safe_float(x.get(key)),
        reverse=True
    )

    return sirali[:n]


# ============================================================
# PROFİL ANALİZİ
# ============================================================

def oyuncu_profil_sinyalleri_hesapla(oyuncu):
    minutes = safe_float(oyuncu.get("minutes"))
    age = safe_int(oyuncu.get("age"))

    goals_90 = safe_float(oyuncu.get("goals_90"))
    assists_90 = safe_float(oyuncu.get("assists_90"))
    xg_90 = safe_float(oyuncu.get("xg_90"))
    xa_90 = safe_float(oyuncu.get("xa_90"))
    contribution_90 = safe_float(oyuncu.get("goal_contribution_90"))

    return {
        "reliable": minutes >= 700,
        "high_minutes": minutes >= 1800,
        "old_core": age >= 32 and minutes >= 1000,

        "scorer": minutes >= 700 and (xg_90 >= 0.30 or goals_90 >= 0.30),
        "elite_scorer": minutes >= 700 and (xg_90 >= 0.45 or goals_90 >= 0.45),

        "creator": minutes >= 700 and (xa_90 >= 0.18 or assists_90 >= 0.18),
        "elite_creator": minutes >= 700 and (xa_90 >= 0.28 or assists_90 >= 0.28),

        "balanced_attacker": minutes >= 700 and xg_90 >= 0.18 and xa_90 >= 0.10,
        "high_contributor": minutes >= 700 and contribution_90 >= 0.40,
        "elite_contributor": minutes >= 700 and contribution_90 >= 0.70
    }


def takim_profil_sayilari_hesapla(oyuncular):
    sayilar = {
        "reliable_count": 0,
        "high_minutes_count": 0,
        "old_core_count": 0,

        "scorer_count": 0,
        "elite_scorer_count": 0,

        "creator_count": 0,
        "elite_creator_count": 0,

        "balanced_attacker_count": 0,
        "high_contributor_count": 0,
        "elite_contributor_count": 0
    }

    for oyuncu in oyuncular:
        sinyal = oyuncu_profil_sinyalleri_hesapla(oyuncu)

        for key in sayilar.keys():
            sinyal_key = key.replace("_count", "")

            if sinyal.get(sinyal_key, False):
                sayilar[key] += 1

    return sayilar


# ============================================================
# İHTİYAÇ ANALİZİ
# ============================================================

def ihtiyac_onceligi_belirle(sayilar, oyuncular):
    ihtiyaclar = []

    reliable_count = sayilar["reliable_count"]
    scorer_count = sayilar["scorer_count"]
    creator_count = sayilar["creator_count"]
    balanced_count = sayilar["balanced_attacker_count"]
    contributor_count = sayilar["high_contributor_count"]
    old_core_count = sayilar["old_core_count"]

    if reliable_count == 0:
        ihtiyaclar.append(
            {
                "priority": "Çok yüksek",
                "need": "Veri yetersizliği",
                "role": "balanced",
                "reason": "Takımda yeterli dakika verisi olan oyuncu bulunamadı. Önce veri filtresi kontrol edilmeli."
            }
        )

        return ihtiyaclar

    if scorer_count <= 1:
        ihtiyaclar.append(
            {
                "priority": "Çok yüksek",
                "need": "Skorer / gol tehdidi",
                "role": "attacker",
                "reason": "Takımda xG/90 veya gol/90 tarafında güçlü skorer profili az görünüyor."
            }
        )

    if creator_count <= 1:
        ihtiyaclar.append(
            {
                "priority": "Yüksek",
                "need": "Yaratıcı oyuncu",
                "role": "creator",
                "reason": "Takımda xA/90 veya asist/90 tarafında güçlü yaratıcı oyuncu sayısı sınırlı."
            }
        )

    if balanced_count <= 1:
        ihtiyaclar.append(
            {
                "priority": "Orta-yüksek",
                "need": "Çok yönlü hücumcu",
                "role": "balanced",
                "reason": "Hem gol tehdidi hem yaratıcılık sunan dengeli hücumcu profili sınırlı."
            }
        )

    if contributor_count <= 2:
        ihtiyaclar.append(
            {
                "priority": "Orta",
                "need": "Skor katkısı derinliği",
                "role": "winger",
                "reason": "Gol katkısı/90 yüksek oyuncu sayısı az. Kadro derinliği için kanat veya hücumcu profili aranabilir."
            }
        )

    if old_core_count >= 2:
        ihtiyaclar.append(
            {
                "priority": "Orta",
                "need": "Kadro yenileme",
                "role": "balanced",
                "reason": "32 yaş üstü ve yüksek dakika alan oyuncu sayısı dikkat çekiyor. Daha genç alternatif planlanabilir."
            }
        )

    if len(ihtiyaclar) == 0:
        ihtiyaclar.append(
            {
                "priority": "Düşük",
                "need": "Belirgin acil ihtiyaç yok",
                "role": "balanced",
                "reason": "Takımın skorerlik, yaratıcılık ve skor katkısı dağılımı dengeli görünüyor."
            }
        )

    return ihtiyaclar


def ana_rol_onerisi_belirle(ihtiyaclar):
    if len(ihtiyaclar) == 0:
        return "balanced"

    ilk_ihtiyac = ihtiyaclar[0]

    return ilk_ihtiyac.get("role", "balanced")


def takim_bagimlilik_riski_hesapla(oyuncular):
    if len(oyuncular) == 0:
        return {
            "risk": "Bilinmiyor",
            "comment": "Oyuncu verisi bulunamadı."
        }

    toplam_katki = 0

    for oyuncu in oyuncular:
        toplam_katki += safe_float(oyuncu.get("goals")) + safe_float(oyuncu.get("assists"))

    if toplam_katki <= 0:
        return {
            "risk": "Bilinmiyor",
            "comment": "Takımın gol/asist katkısı verisi sınırlı."
        }

    sirali = sorted(
        oyuncular,
        key=lambda x: safe_float(x.get("goals")) + safe_float(x.get("assists")),
        reverse=True
    )

    ilk_3_katki = 0

    for oyuncu in sirali[:3]:
        ilk_3_katki += safe_float(oyuncu.get("goals")) + safe_float(oyuncu.get("assists"))

    oran = ilk_3_katki / toplam_katki * 100

    if oran >= 70:
        return {
            "risk": "Yüksek",
            "comment": f"Gol/asist katkısının yaklaşık %{format_number(oran)} kısmı ilk 3 oyuncudan geliyor. Takım belirli oyunculara fazla bağımlı olabilir."
        }

    if oran >= 55:
        return {
            "risk": "Orta",
            "comment": f"Gol/asist katkısının yaklaşık %{format_number(oran)} kısmı ilk 3 oyuncudan geliyor. Bağımlılık izlenmeli."
        }

    return {
        "risk": "Düşük",
        "comment": f"Gol/asist katkısı daha dengeli dağılmış görünüyor. İlk 3 oyuncu payı yaklaşık %{format_number(oran)}."
    }


# ============================================================
# RAPOR
# ============================================================

def takim_ihtiyac_analizi_raporu_olustur(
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

    sayilar = takim_profil_sayilari_hesapla(oyuncular)
    ihtiyaclar = ihtiyac_onceligi_belirle(sayilar, oyuncular)
    ana_rol = ana_rol_onerisi_belirle(ihtiyaclar)
    bagimlilik = takim_bagimlilik_riski_hesapla(oyuncular)

    en_yuksek_xg90 = ilk_n_oyuncu(oyuncular, "xg_90", 5)
    en_yuksek_xa90 = ilk_n_oyuncu(oyuncular, "xa_90", 5)
    en_yuksek_katki90 = ilk_n_oyuncu(oyuncular, "goal_contribution_90", 5)
    en_cok_katki = sorted(
        oyuncular,
        key=lambda x: safe_float(x.get("goals")) + safe_float(x.get("assists")),
        reverse=True
    )[:5]

    rapor = f"""
========================================
      KOÇ AI TAKIM İHTİYAÇ ANALİZİ
========================================

Takım: {takim_adi}
Sezon: {safe_text(season)}
Lig: {safe_text(competition)}
Minimum Dakika: {min_minutes}
Analize Giren Oyuncu Sayısı: {len(oyuncular)}

========================================
1. KADRO PROFİL SAYILARI
========================================

Yeterli dakika alan oyuncu: {sayilar['reliable_count']}
Yüksek dakika alan oyuncu: {sayilar['high_minutes_count']}
32 yaş üstü yüksek dakika alan oyuncu: {sayilar['old_core_count']}

Skorer profil sayısı: {sayilar['scorer_count']}
Elit skorer profil sayısı: {sayilar['elite_scorer_count']}

Yaratıcı profil sayısı: {sayilar['creator_count']}
Elit yaratıcı profil sayısı: {sayilar['elite_creator_count']}

Dengeli hücumcu profil sayısı: {sayilar['balanced_attacker_count']}
Yüksek skor katkısı veren oyuncu sayısı: {sayilar['high_contributor_count']}
Elit skor katkısı veren oyuncu sayısı: {sayilar['elite_contributor_count']}

========================================
2. ÖNCELİKLİ İHTİYAÇLAR
========================================
"""

    if len(oyuncular) == 0:
        rapor += """
Bu takım için yeterli veri bulunamadı.

Deneyebileceğin şeyler:
- Takım adını kısa yaz: liverpool, city, arsenal
- Minimum dakikayı 0 yap
- Sezon ve lig filtresini boş bırakmayı dene
"""
        return rapor

    for sira, ihtiyac in enumerate(ihtiyaclar, start=1):
        rapor += f"""
{sira}. İhtiyaç: {ihtiyac['need']}
Öncelik: {ihtiyac['priority']}
27. Menü Rol Önerisi: {ihtiyac['role']}
Gerekçe: {ihtiyac['reason']}
"""

    rapor += f"""

========================================
3. TAKIM BAĞIMLILIK RİSKİ
========================================

Risk Seviyesi: {bagimlilik['risk']}
Yorum: {bagimlilik['comment']}

========================================
4. ÖNE ÇIKAN OYUNCULAR
========================================

En yüksek xG/90:
"""

    for oyuncu in en_yuksek_xg90:
        rapor += f"- {oyuncu['full_name']} | xG/90: {format_number(oyuncu['xg_90'])} | Gol: {int(oyuncu['goals'])}\n"

    rapor += "\nEn yüksek xA/90:\n"

    for oyuncu in en_yuksek_xa90:
        rapor += f"- {oyuncu['full_name']} | xA/90: {format_number(oyuncu['xa_90'])} | Asist: {int(oyuncu['assists'])}\n"

    rapor += "\nEn yüksek gol katkısı/90:\n"

    for oyuncu in en_yuksek_katki90:
        rapor += f"- {oyuncu['full_name']} | Katkı/90: {format_number(oyuncu['goal_contribution_90'])}\n"

    rapor += "\nEn çok toplam gol + asist katkısı:\n"

    for oyuncu in en_cok_katki:
        toplam_katki = safe_float(oyuncu.get("goals")) + safe_float(oyuncu.get("assists"))
        rapor += f"- {oyuncu['full_name']} | Gol+Asist: {int(toplam_katki)} | Dk: {int(oyuncu['minutes'])}\n"

    rapor += f"""

========================================
5. KOÇ AI ÖNERİSİ
========================================

Bu takım için 27. menüde önerilen ana rol tipi:

{ana_rol}

Önerilen kullanım:

27 - Transfer kısa liste oluştur

Hedef takım adı: {takim_adi}
Hedef taktik adı: gegenpress / possession / counter attack
Aranan rol tipi: {ana_rol}
Veri sezonu: {safe_text(season)}
Veri ligi: {safe_text(competition)}
Minimum dakika: 700
Kaç aday: 10

Not:
Bu ihtiyaç analizi sadece veriye dayalı ilk elemedir.
Son karar için transfer maliyeti, oyuncunun yaşı, sakatlık geçmişi,
taktik uyum ve video scout analizi ayrıca yapılmalıdır.
"""

    return rapor