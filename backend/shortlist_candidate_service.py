import os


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


def safe_float(value, default=0):
    try:
        if value is None:
            return default

        value = str(value).replace("%", "").strip()

        if value == "":
            return default

        return float(value)
    except:
        return default


def proje_klasoru_getir():
    backend_klasoru = os.path.dirname(os.path.abspath(__file__))
    proje_klasoru = os.path.dirname(backend_klasoru)
    return proje_klasoru


def latest_shortlist_path_getir():
    return os.path.join(
        proje_klasoru_getir(),
        "outputs",
        "shortlists",
        "latest_shortlist_report.txt"
    )


def dosya_oku(path):
    try:
        with open(path, "r", encoding="utf-8") as dosya:
            return dosya.read()
    except:
        return None


def rapordan_satir_degeri_al(rapor_metni, baslik):
    if rapor_metni is None:
        return None

    for satir in str(rapor_metni).splitlines():
        temiz = satir.strip()

        if temiz.startswith(baslik + ":"):
            parcalar = temiz.split(":", 1)

            if len(parcalar) == 2:
                return parcalar[1].strip()

    return None


# ============================================================
# KISA LİSTE PARSE
# ============================================================

def aday_bloklarini_ayir(rapor_metni):
    """
    Kısa liste raporundaki aday bloklarını ayırır.
    Her aday bloğu şu formatla başlar:

    1. Oyuncu: ...
    2. Oyuncu: ...
    """

    if rapor_metni is None:
        return []

    satirlar = rapor_metni.splitlines()

    bloklar = []
    aktif_blok = []

    for satir in satirlar:
        temiz = satir.strip()

        yeni_aday_baslangici = False

        if ". Oyuncu:" in temiz:
            sol_parca = temiz.split(". Oyuncu:", 1)[0]

            try:
                int(sol_parca.strip())
                yeni_aday_baslangici = True
            except:
                yeni_aday_baslangici = False

        if yeni_aday_baslangici:
            if len(aktif_blok) > 0:
                bloklar.append("\n".join(aktif_blok))

            aktif_blok = [satir]
        else:
            if len(aktif_blok) > 0:
                aktif_blok.append(satir)

    if len(aktif_blok) > 0:
        bloklar.append("\n".join(aktif_blok))

    return bloklar


def aday_blok_parse_et(blok):
    oyuncu_adi = None

    ilk_satir = blok.splitlines()[0].strip()

    if ". Oyuncu:" in ilk_satir:
        oyuncu_adi = ilk_satir.split(". Oyuncu:", 1)[1].strip()

    takim = rapordan_satir_degeri_al(blok, "Takım")
    yas = rapordan_satir_degeri_al(blok, "Yaş")
    mevki = rapordan_satir_degeri_al(blok, "Mevki")
    veri = rapordan_satir_degeri_al(blok, "Veri")
    skor = rapordan_satir_degeri_al(blok, "Kısa Liste Skoru")
    seviye = rapordan_satir_degeri_al(blok, "Seviye")
    rol_profili = rapordan_satir_degeri_al(blok, "Rol Profili")

    return {
        "player_name": safe_text(oyuncu_adi),
        "team": safe_text(takim),
        "age": safe_text(yas),
        "position": safe_text(mevki),
        "data": safe_text(veri),
        "shortlist_score": safe_text(skor),
        "shortlist_score_number": safe_float(skor),
        "level": safe_text(seviye),
        "role_profile": safe_text(rol_profili)
    }


def son_kisa_liste_bilgisi_getir():
    """
    latest_shortlist_report.txt dosyasını okuyup:
    - hedef takım
    - hedef taktik
    - sezon
    - lig
    - aday listesi
    bilgilerini döndürür.
    """

    latest_path = latest_shortlist_path_getir()

    if not os.path.exists(latest_path):
        return {
            "exists": False,
            "path": latest_path,
            "target_team": None,
            "target_tactic": None,
            "season": None,
            "competition": None,
            "candidates": [],
            "message": "Son kısa liste raporu bulunamadı. Önce 27. menüden kısa liste oluştur."
        }

    rapor_metni = dosya_oku(latest_path)

    if rapor_metni is None:
        return {
            "exists": False,
            "path": latest_path,
            "target_team": None,
            "target_tactic": None,
            "season": None,
            "competition": None,
            "candidates": [],
            "message": "Son kısa liste raporu okunamadı."
        }

    hedef_takim = rapordan_satir_degeri_al(rapor_metni, "Hedef Takım")
    hedef_taktik = rapordan_satir_degeri_al(rapor_metni, "Hedef Taktik")
    sezon = rapordan_satir_degeri_al(rapor_metni, "Veri Sezonu")
    lig = rapordan_satir_degeri_al(rapor_metni, "Veri Ligi")

    bloklar = aday_bloklarini_ayir(rapor_metni)

    adaylar = []

    for blok in bloklar:
        aday = aday_blok_parse_et(blok)

        if aday["player_name"] != "Bilinmiyor":
            adaylar.append(aday)

    return {
        "exists": True,
        "path": latest_path,
        "target_team": safe_text(hedef_takim),
        "target_tactic": safe_text(hedef_taktik),
        "season": safe_text(sezon, "2024/2025"),
        "competition": safe_text(lig, "EPL"),
        "candidates": adaylar,
        "message": "Son kısa liste başarıyla okundu."
    }


def son_kisa_liste_aday_ozeti_olustur():
    bilgi = son_kisa_liste_bilgisi_getir()

    if not bilgi["exists"]:
        return bilgi["message"]

    rapor = f"""
========================================
      SON KISA LİSTE ADAYLARI
========================================

Kısa Liste Dosyası:
{bilgi['path']}

Hedef Takım: {bilgi['target_team']}
Hedef Taktik: {bilgi['target_tactic']}
Veri: {bilgi['season']} - {bilgi['competition']}
Aday Sayısı: {len(bilgi['candidates'])}

========================================
ADAYLAR
========================================
"""

    if len(bilgi["candidates"]) == 0:
        rapor += """
Son kısa listede aday bulunamadı.
Önce 27. menüden yeni kısa liste oluştur.
"""
        return rapor

    for sira, aday in enumerate(bilgi["candidates"], start=1):
        rapor += f"""
{sira}. {aday['player_name']}
   Takım: {aday['team']}
   Yaş: {aday['age']}
   Mevki: {aday['position']}
   Skor: {aday['shortlist_score']}
   Seviye: {aday['level']}
   Rol: {aday['role_profile']}
"""

    return rapor