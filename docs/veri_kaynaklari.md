# Veri Kaynakları — Aşama 1 Keşif Raporu

Tarih: 2026-10-19. Tüm denemeler az sayıda istekle, istekler arasında 2-3 saniye beklenerek yapıldı.

## Özet karar

| Kaynak | Karar | Ne için |
|---|---|---|
| **Kaggle Transfermarkt** | ✅ Ana taban | 31 lig: oyuncu, kulüp, değer geçmişi, transfer, maç, ilk 11, olaylar |
| **Transfermarkt (kendi toplayıcımız)** | ✅ Kullanılacak | Kaggle'da olmayan ligler + **sakatlık geçmişi** |
| **FotMob (normal sayfalar)** | ✅ Kullanılacak | Maç başı reyting, sezon istatistikleri (per-90 + yüzdelik), xG, şut haritası, güncel sakatlık |
| Sofascore | ❌ Kullanılmayacak | Tarayıcı taklidiyle bile 403 — erişim engeli aşılmaz |
| Understat | ❌ Gerek kalmadı | robots.txt tüm erişimi yasaklıyor; Top 5 xG zaten FotMob'da var |
| ClubElo | ⚠️ Yedek | API şu an 502 veriyor. Kendi Elo'muzu tüm ligler için hesaplayacağız; ClubElo çalışırsa sadece kontrol amaçlı |

## Kurallar (robots.txt)

- **Transfermarkt:** `User-agent: * → Allow: /` (yalnızca `wget` yasaklı). Kibar tempo: istek başı ≥3 sn, önbellek.
- **FotMob:** Normal sayfalar serbest, `/api/*` genel botlara kapalı → **sadece normal sayfalardaki gömülü veriyi (`__NEXT_DATA__`) okuyacağız, `/api` uçlarını kullanmayacağız.** Tek istisna: maç ısı haritası ucu (`/api/data/heatmap/...`), kullanıcı kararıyla (2026-10-31; uygulama ticari değil). Aynı kibar tempo + 1 yıllık önbellek.
- **Understat:** `Disallow: /` → kullanılmıyor.
- **Sofascore:** Otomatik erişimi aktif olarak engelliyor → kullanılmıyor.

## FotMob lig veri seviyeleri

Lig istatistik sayfasındaki oyuncu istatistik listesi sayısına göre:

| Seviye | Ne var | Ligler |
|---|---|---|
| **A — Tam** (≈37-38 istatistik) | xG, xA, xGOT, şut, pas, ikili, top kazanma, reyting, şut haritası | Süper Lig, Top 5, Championship, 2. Bundesliga, Serie B, LaLiga2, Ligue 2, Yunanistan, Brezilya A, Arjantin, Kolombiya |
| **B — Orta** (≈29-31 istatistik) | Reyting, şut, pas, ikili vb. — **xG yok** | TFF 1. Lig, Sırbistan, Hırvatistan, Romanya, Şili, Ekvador, Paraguay |
| **C — Temel** (2-5 istatistik) | Sadece gol, asist, kart | Bulgaristan, Bosna, Slovenya, K. Makedonya, Arnavutluk, Karadağ, Uruguay |
| **Yok** | FotMob kapsamıyor | Kosova (sadece Transfermarkt: kadro, değer, sakatlık) |
| **Kadro yok** | FotMob'da lig istatistikleri ve fikstür var ama takım kadroları boş (kadro sayfaları HTTP 500) | TFF 1. Lig → oyuncular sadece Transfermarkt'tan; fikstürler Elo için kullanılır (2026-10-19) |

Örnek: Championship'te bir kanat oyuncusu için 39 istatistik ve 15 şutluk şut haritası geldi. Bulgaristan'da lig maçlarında reyting 0, sadece Avrupa kupası maçlarında detaylı veri var.

**Sonuç:** Modeller lig seviyesine göre farklı özellik setleriyle çalışmalı. C seviyesindeki liglerde oyuncu değerlendirmesi gol/asist/dakika + Transfermarkt değeri + lig gücü + sakatlık geçmişine dayanacak; arayüz bu oyuncular için "sınırlı veri" uyarısı gösterecek.

## Transfermarkt sakatlık verisi

Sayfa: `/{oyuncu}/verletzungen/spieler/{id}`. Her satır: sezon, sakatlık türü, başlangıç, bitiş, gün sayısı, kaçırılan maç.

Lig sakat listesi: `/x/verletztespieler/wettbewerb/{kod}` (lig başına tek sayfa; Premier Lig 2026-11-19: 80 oyuncu). Haftalık tarama bu liste + FotMob maç "eksik oyuncular" + 12 haftalık sıralı yenilemeyle yalnız gereken oyuncuları indirir (2026-11-19, `backend/ingest/README.md` "Akıllı sakatlık taraması").

| Lig | Örnek | Sonuç |
|---|---|---|
| Premier Lig | Salah | 26 kayıt |
| Bulgaristan (Levski) | 4 oyuncu | 3'ünde kayıt (ör. "Meniscus tear, 35 gün, 4 maç") |
| TFF 1. Lig (Bursaspor) | 4 oyuncu | 2'sinde kayıt |
| Uruguay (Racing) | 4 oyuncu | 1'inde kayıt |

**Önemli uyarı (modelleme için):** Alt liglerde sakatlıklar daha eksik kaydediliyor. "Kayıt yok" ≠ "hiç sakatlanmadı". Yatkınlık modeli lig seviyesini bir özellik olarak almalı ve kayıt yoğunluğu düşük liglerde güven aralığı geniş gösterilmeli.

**Ölçek:** Hedef liglerde ~25 bin oyuncu × 1 sayfa × 3 sn ≈ 21 saat ilk tarama. Sonrasında haftalık güncelleme: sadece FotMob'da "sakat" görünen veya son haftada maç kaçıran oyuncuların sayfası yenilenir.

## Kaggle verisinde eksik olup Transfermarkt'tan çekilecek ligler

Avrupa 2. ligleri (GB2, L2, IT2, ES2, FR2, TR2), Bulgaristan (BU1), Bosna, Slovenya, K. Makedonya, Arnavutluk, Karadağ, Kosova, Uruguay (URU1), Şili, Ekvador, Paraguay, Kolombiya (Kaggle'da kısmi). Lig sayfaları ve kadro sayfaları sorunsuz açıldı (BU1, GB2, URU1, TR2 denendi).

## Kalan açık noktalar

1. ~~Kaggle API anahtarı~~ → alındı (`KAGGLE_API_TOKEN`, backend/.env). Not: veri seti en son 2026-09-05'te güncellenmiş, son maç 2026-07-06 → 2026/27 sezonu tamamen kendi toplayıcılarımızdan geliyor.
2. ~~Yunanistan, K. Makedonya, Arnavutluk, Kosova'nın FotMob seviyesi~~ → ölçüldü (yukarıdaki tablo). Ekvador'un güncel TM kodu: **EC1N**.
3. ClubElo 2026-10-19 akşamı da 502 verdi → Aşama 4'te kendi Elo'muz kullanılacak.
4. FotMob ve Transfermarkt oyuncularını eşleştirme (isim + doğum tarihi + kulüp) Aşama 2'de.

## Koşu verisi (fiziksel) kaynakları — 2026-11-08/09

| Kaynak | Durum | Ne var |
|---|---|---|
| **FotMob maç sayfası** (`__NEXT_DATA__`, playerStats `physical_metrics_*`) | ✅ Kullanılıyor | Maç başı mesafe, koşu temposu, sprint mesafesi/sayısı, en yüksek hız — **yalnız Premier Lig** (2025/26 341/380, 2026/27 tamamı). Diğer 28 ligde alan adı var, değer yok. |
| **FotMob oyuncu sezon sayfası** | ✅ Zaten vardı | Sezon toplamı + per90 (ENG1 2026/27; 2025/26 neredeyse yok) |
| **bundesliga.com oyuncu sayfası** (`/en/bundesliga/player/<ad>`) | 🔎 Uygun, kullanılmıyor | Sunucuda hazır HTML: sezon toplamı mesafe (km), sprint, yoğun koşu, en yüksek hız (ör. Kane 9 maç 89,3 km, 34 sprint, 32,09 km/s). robots.txt genel botlara açık (yalnız /de_old/, *.php, *.jsp ve bazı botlar kapalı). Lig sıralama sayfaları (`/stats/players/distance`) listeyi JS ile yüklüyor → HTML'de yok. Maç başı değer bu sayfada yok. |
| legaseriea.it | ❓ Bakılmadı | `/en/player/...` → `en.legaseriea.it` yönlendiriyor (301) |
| laliga.com oyuncu sayfası | ❌ HTML'de yok | Sayfa JS ile doluyor; koşu alanı sunucu HTML'inde bulunamadı |
| Süper Lig | ❌ | Ücretsiz oyuncu bazında kaynak bulunamadı (CIES yalnız takım raporu, haberler tekil) |
