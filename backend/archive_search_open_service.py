from global_archive_search_service import arsivde_ara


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


def rapor_dosyasi_oku(dosya_yolu):
    if dosya_yolu is None or str(dosya_yolu).strip() == "":
        return None

    try:
        with open(dosya_yolu, "r", encoding="utf-8") as dosya:
            return dosya.read()
    except Exception as e:
        print("Rapor dosyası okunurken hata oluştu:")
        print(repr(e))
        return None


def arama_sonuc_listesi_olustur(sonuclar):
    if len(sonuclar) == 0:
        return """
Arama sonucu bulunamadı.
"""

    metin = """
========================================
      ARŞİV ARAMA SONUÇLARI
========================================
"""

    for sira, sonuc in enumerate(sonuclar, start=1):
        metin += f"""
{sira}. {sonuc.get('title', 'Bilinmiyor')}
Rapor Tipi: {sonuc.get('type_name', 'Bilinmiyor')}
Tarih: {sonuc.get('created_at', 'Bilinmiyor')}
Eşleşme Skoru: {sonuc.get('score', 'Bilinmiyor')}

Önizleme:
{sonuc.get('preview', 'Bilinmiyor')}

Dosya:
{sonuc.get('txt_path', 'Bilinmiyor')}

----------------------------------------
"""

    return metin


def arsivde_ara_ve_sonuclari_getir(
    arama_metni,
    rapor_tipi="hepsi",
    limit=10
):
    sonuclar = arsivde_ara(
        arama_metni,
        rapor_tipi,
        limit
    )

    return sonuclar


def secilen_arsiv_raporunu_ac(sonuclar, secilen_numara):
    try:
        secilen_index = int(secilen_numara) - 1
    except:
        return {
            "success": False,
            "message": "Geçersiz giriş. Lütfen sayı gir.",
            "report": None
        }

    if secilen_index < 0 or secilen_index >= len(sonuclar):
        return {
            "success": False,
            "message": "Geçersiz seçim.",
            "report": None
        }

    secilen = sonuclar[secilen_index]
    dosya_yolu = secilen.get("txt_path")

    rapor_metni = rapor_dosyasi_oku(dosya_yolu)

    if rapor_metni is None:
        return {
            "success": False,
            "message": "Rapor dosyası okunamadı.",
            "report": None
        }

    baslik = f"""
========================================
      SEÇİLEN ARŞİV RAPORU
========================================

Başlık: {safe_text(secilen.get('title'))}
Rapor Tipi: {safe_text(secilen.get('type_name'))}
Tarih: {safe_text(secilen.get('created_at'))}
Dosya:
{safe_text(dosya_yolu)}

========================================
      RAPOR İÇERİĞİ
========================================
"""

    return {
        "success": True,
        "message": "Rapor başarıyla açıldı.",
        "report": baslik + "\n" + rapor_metni
    }