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
