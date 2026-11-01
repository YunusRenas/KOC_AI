# Maç başı istatistikler ve ısı haritası — veri katmanı + oyuncu profili (Aşama 8.7a) — Tasarım

Tarih: 2026-10-30 · Durum: uygulandı (2026-11-01, kullanıcı kabulü; 8.7a kapandı)

## 1. Amaç ve kapsam

Aşama 8.7 ("eksik veri: ısı haritası, maç başı pas istatistikleri, ortalama pozisyonlar") kullanıcı kararıyla
dört parçaya bölündü; bu belge yalnız **8.7a**'yı kapsar:

| Parça | İçerik |
|---|---|
| **8.7a (bu belge)** | Maç başı oyuncu istatistikleri + ısı haritası noktalarının toplanması, saklanması, sezon özeti; oyuncu profilinde ısı haritası ve yüzdelikli istatistik paneli |
| 8.7b | Rakip analizi: gerçek ortalama diziliş, takımın oynadığı bölgeler, kilit pasörler |
| 8.7c | Taktik motoru kuralları + asistan soru türleri |
| 8.7d | Karşılaştırma sayfası + benzer oyuncu modeline yeni özellikler (veri birikince) |

Kullanıcı kararları (2026-10-30):
- Veriler dört yerde kullanılacak (profil, rakip, taktik/asistan, karşılaştırma/benzer) → parçalara bölme kabul.
- **Bu sezon + geçen sezon** toplanır (geçen sezon tek seferlik 6–8 saatlik tarama).
- Profilde istatistikler **90 dakikaya oranlı + yüzdelik dilim** (aynı lig, aynı mevki, ≥450 dk).
- Isı haritası **"Bu sezon" + "Son 5 maç"** iki düğmeli tek saha, ortalama pozisyon işaretli.
- Saklama yaklaşımı **A**: geniş istatistik tablosu + nokta tablosu + hazır özet tablo (uzun/EAV tablo ve
  parquet'ten anlık hesap reddedildi).

Kapsam dışı (8.7a): rakip/takım düzeyi özetler, taktik kuralları, asistan niyetleri, karşılaştırma sayfası,
benzer oyuncu modeli, maç maç istatistik tablosu, kupa ve milli maçlar.

> **2026-10-30 karar:** ısı haritası ucu `/api/data/heatmap/...` FotMob `robots.txt` (`Disallow: /api/*`) ve proje kuralı (`/api` uçları kullanılmaz) nedeniyle **toplanmaz**; kullanıcı kararı "başka kaynak araştır". Aşağıdaki ısı haritası toplama/Opta eşleme/`match_touches` anlatımı bu yüzden geçersizdir; panel ısı haritası yerine "Isı haritası verisi şu an yok." notunu gösterir. Izgara/ortalama kodu ve `HeatMap` bileşeni kaynaktan bağımsız olarak durur.

## 2. Kaynak verisi (2026-10-30 keşfi, önbellekteki 400 maç sayfası)

- **Maç başı oyuncu istatistikleri** maç sayfasının `content.playerStats` bölümünde: oyuncu başına gruplar
  (`top_stats`, `attack`, `defense`, `duels`, kalecide kalecilik grubu). Her istatistiğin **sabit bir `key`'i**
  var (`accurate_passes`, `passes_into_final_third`, `aerials_won`, `matchstats.headers.tackles` …); eşleme
  bu anahtarla yapılır, görünen İngilizce etiketle değil. Değer türleri: sayı ya da kesir
  (`{"value": 61, "total": 70, "type": "fractionWithPercentage"}`).
  Var olan ligler: büyük 5, 2. ligler, TUR1/TUR2, SRB1, CRO1, GRE1, ARG1, BRA1, COL1, ECU1, CHI1, PAR1 vb.
  Yok (bölüm boş): URU1, BUL1, MNE1, ALB1 (örneklemde).
- **Sıfırlar yazılmıyor:** oyuncu bir şeyi hiç denemediyse FotMob o istatistiği sayfaya koymuyor (orta, çalım,
  şut, xG; 800 maçlık taramada bu anahtarlarda hiç 0 değer yok). Kural: **maçta herhangi bir oyuncuda görünen
  anahtar, görünmediği oyuncu için 0**; maçta hiçbir oyuncuda görünmeyen anahtar o lig/maç için boş (null).
- **Isı haritası** (2026-10-30: robots.txt nedeniyle KULLANILMIYOR, bkz. üstteki karar) sayfada değil, ayrı uçta: `https://www.fotmob.com/api/data/heatmap/match/{id}/heatmaps?heatmapUrl=…`
  (sayfadaki `heatmapUrl` alanı varsa). Cevap `{template, players: {"p<optaId>": "<circle cx= cy= r=/>…"}}`:
  oyuncu başına **topla buluşma noktaları**, saha 105×68. Var olan ligler: büyük 5, ENG2, FRA2, ITA2, GER2,
  ESP2, TUR1, GRE1, ARG1, BRA1, COL1. SRB1, CRO1, TUR2, ECU1, CHI1'de yok.
- **Kimlik:** ısı haritası anahtarları **Opta** kimliği; sayfadaki `playerStats[*].optaId` → FotMob oyuncu
  kimliği eşlemesi verir (örnek maçta 31/31 eşleşti).
- **Yön:** her iki takımın noktaları da **soldan sağa hücum**a çevrilmiş geliyor (iki kaleci x≈11–15; sol bek
  y≈9, sağ bek y≈57). y=0 hücum yönüne bakan takımın sol kenarı. Yön düzeltmesi yapılmaz.
- FotMob **ortalama pozisyon** vermiyor (`averagePosition: null`); sayfadaki `horizontalLayout` dizilişteki
  kâğıt üzerindeki yerdir. Ortalama pozisyon ısı haritası noktalarının ortalamasından hesaplanır → yalnız ısı
  haritası olan liglerde vardır.

## 3. Veri akışı

```
Haftalık zincir (mevcut)                                   Tek seferlik (geçen sezon)
  fotmob_maclar.run_league(lig)  ──────────────────────    python -m ingest.fotmob.matches --sezon 2
      │ maç sayfası (önbellek 1 yıl)
      ├─ parse_match → … + match_player_stats   (yeni, ek indirme yok)
      └─ heatmapUrl varsa → ısı haritası ucu (önbellek 1 yıl) → match_touches  (yeni)
  match_loader  → core.match_player_stats, core.match_player_touches   (baştan yazılır)
  features.match_profile → core.player_match_profile                    (yeni adım)
                                    │
             GET /api/v2/players/{id}/match-profile  →  PlayerPage: "Isı haritası" + "Maç istatistikleri"
```

## 4. Toplama (`ingest/fotmob/matches.py`, `parsers.py`)

> **2026-10-30 karar:** ısı haritası ucu `/api/data/heatmap/...` FotMob `robots.txt` (`Disallow: /api/*`) ve proje kuralı (`/api` uçları kullanılmaz) nedeniyle **toplanmaz**; kullanıcı kararı "başka kaynak araştır". Aşağıdaki ısı haritası toplama/Opta eşleme/`match_touches` anlatımı bu yüzden geçersizdir; panel ısı haritası yerine "Isı haritası verisi şu an yok." notunu gösterir. Izgara/ortalama kodu ve `HeatMap` bileşeni kaynaktan bağımsız olarak durur.

- `parse_match` genişler: `playerStats` → satır başına `match_id, team_ref ('fm:<id>'), player_ref ('fm:<id>'),
  opta_id` + eşleme tablosundaki her istatistik (kesirde `*_ok` / `*_total`). Eşleme tek bir sözlükte
  (`FOTMOB_ISTATISTIK`: FotMob `key` → sütun); bilinmeyen anahtar atlanır, hata değil.
- Isı haritası: sayfada `heatmapUrl` varsa uç indirilir (`max_age` 1 yıl; FotMob `min_delay` 2 sn), `<circle>`
  noktaları ayrıştırılır, Opta → FotMob kimliği çevrilir. Eşleşmeyen Opta kimliği atlanır ve sayılır (log).
- Yeni parquet'ler: `fotmob/match_player_stats`, `fotmob/match_touches` (mevcut `match_<veri>` düzeniyle).
- **Sezon sayısı:** maç toplayıcısının varsayılanı 1 → **2** sezon (haftalık zincir de 2 sezon toplar). Yükleyici
  her ligin yalnız son anlık görüntüsünü okuduğu için haftalık çalışma tek sezon yazsaydı geçen sezon silinirdi.
  Biten maç sayfaları ve ısı haritaları 1 yıl önbellekte olduğundan geçen sezonun haftalık maliyeti lig başına
  bir fikstür sayfası. Rakip analizi son N maça baktığı için etkilenmez.
- **Hata durumları:** ısı haritası isteği başarısızsa yalnız o maçın haritası eksik kalır (`run.failed` ile
  kayda düşer), istatistikler yine yazılır. `playerStats` tamamen boş gelen lig `items_skipped` ("kaynakta yok")
  olur; doğrulama raporunda BİLGİ (8.6/019 ile aynı yaklaşım). Isı haritası adresi olmayan maç atlanır, hata
  değildir.

## 5. Veri modeli (migration `021_match_player_stats.sql`)

- `core.match_player_stats` — PK `(source, match_id, player_ref)`; `team_ref`, `player_id` (eşleşirse),
  `club_id`, `date`, `season`, `competition_ref`, `minutes`, ve istatistik sütunları (SMALLINT/REAL, boş
  olabilir). Gruplar:
  - **Pas:** `passes_ok/passes_total`, `passes_final_third`, `chances_created`, `long_balls_ok/_total`,
    `crosses_ok/_total`
  - **Hücum:** `touches`, `touches_opp_box`, `dribbles_ok` (varsa `_total`), `dispossessed`, `xg`, `xa`
    (büyük liglerde var, diğerlerinde boş)
  - **Savunma:** `tackles`, `interceptions`, `clearances`, `blocks`, `recoveries`, `dribbled_past`
  - **İkili:** `ground_duels_ok/_total`, `aerial_duels_ok/_total`, `fouls`, `was_fouled`
  - **Kaleci:** `saves` ve görev 1'de bulunan kalecilik anahtarları
  Kesin liste (2026-10-30 taraması, 800 maç; en az bir ligde oyuncuların ≥%50'sinde görünen anahtarlar):
  `minutes, rating, goals, assists, total_shots, xg, xa, passes_ok/_total, passes_final_third, chances_created,
  long_balls_ok/_total, crosses_ok/_total, touches, touches_opp_box, dribbles_ok/_total, dispossessed, tackles,
  interceptions, clearances, blocks, recoveries, dribbled_past, defensive_actions, ground_duels_ok/_total,
  aerial_duels_ok/_total, duels_won, duels_lost, fouls, was_fouled, saves, saves_inside_box, goals_conceded,
  goals_prevented, xgot_faced, diving_saves, high_claims, sweeper_actions, punches, throws`.
  Yalnız Premier League'de olan fiziksel metrikler (mesafe, sprint) ve fantezi puanı alınmaz.
- `core.match_player_touches` — PK `(source, match_id, player_ref)`; `player_id`, `club_id`, `date`, `season`,
  `competition_ref`, `xs REAL[]`, `ys REAL[]` (0–105, 0–68).
- `core.player_match_profile` — PK `(player_id, season, competition_ref)`; `club_id`, `position_group`
  (GK/DEF/MID/ATT; `core.players.position`'dan), `matches`, `minutes`, `stats JSONB`
  (`{anahtar: {"p90": …, "pct": … (isabet yüzdesi, kesirlilerde), "percentile": … | null}}`),
  `peer_count`, `heat_season INTEGER[]` (21×14, satır satır), `heat_last5 INTEGER[]`, `avg_season`/`avg_last5`
  (`{x, y}` ya da null), `heat_matches_season`, `heat_matches_last5`, `updated_at`.
- Ham iki tablo `match_loader` her çalıştığında kaynak bazında baştan yazılır (mevcut maç tablolarıyla aynı).

## 6. Özet hesabı (`features/match_profile.py`, haftalık zincirde `match_loader`'dan sonra)

- **Sezon:** ligin en yeni sezonu (`team_matches.season`; Avrupa Temmuz başlangıçlı, Güney Amerika takvim
  yılı). Özet hem bu sezon hem geçen sezon için yazılır (8.7d geçen sezonu kullanacak; profil yalnız bu sezonu
  gösterir).
- **Satır:** oyuncu × sezon × lig; sezon içinde transfer olan oyuncunun iki ligi ayrı satır. Profil, oyuncunun
  şu anki kulübünün ligindeki satırı, yoksa o sezon en çok dakika aldığı satırı gösterir.
- **90 dakika:** toplam / dakika × 90; dakikası 0 olan maçlar sayılmaz. Kesirlilerde ayrıca isabet yüzdesi
  (toplam ok / toplam deneme; deneme 0 ise null).
- **Yüzdelik:** aynı sezon + lig + mevki grubunda **≥450 dakika** oynamış oyuncular arasında, her istatistiğin
  90 dk değerine göre (isabet yüzdesi olanlarda yüzdeye göre değil, 90 dk isabetli sayısına göre; isabet
  yüzdesi ayrıca gösterilir). Düşük olanın iyi olduğu istatistiklerde (`dispossessed`, `dribbled_past`,
  `fouls`) yüzdelik ters çevrilir. Oyuncu 450 dk altındaysa ya da grupta 5'ten az oyuncu varsa `percentile` null.
- **Isı ızgarası:** 21×14 hücre (5 m × ~4,86 m); her nokta bir hücreye sayılır. "Bu sezon" = sezonun tüm lig
  maçları; "Son 5 maç" = noktası olan son 5 lig maçı. Ortalama pozisyon = noktaların ortalaması.

## 7. API

`GET /api/v2/players/{id}/match-profile` (ana profil ucundan ayrı; panel kendi isteğiyle yüklenir)

```json
{
  "ok": true,
  "coverage": {"stats": true, "heatmap": true},
  "season": 2026, "competition": "TUR1", "club_id": 141, "position_group": "MID",
  "matches": 14, "minutes": 1180, "peer_count": 41, "min_minutes": 450,
  "groups": [{"key": "passing", "stats": [{"key": "passes", "p90": 48.3, "pct": 86, "percentile": 88}, …]}, …],
  "heatmap": {"season": {"grid": [...], "cols": 21, "rows": 14, "avg": {"x": 61.2, "y": 30.4}, "matches": 14},
              "last5": {…}}
}
```

- Oyuncu yoksa 404. Özet satırı yoksa `coverage` iki alanı da false, diğer alanlar null (sayfa notla kapanır).
- Grup sırası mevkiye göre: kaleci → `goalkeeping`, `passing`; diğerleri → `passing`, `attack`, `defense`,
  `duels`. Değeri hiç olmayan istatistik (o ligde yok, ör. xG) listeye konmaz.

## 8. Arayüz (`pages-v2/OyunBolumu.jsx`, `PlayerPage.jsx`'te "Bu sezon" panelinin altı)

- **Isı haritası paneli:** `components/pitch.jsx` sahası — uygulamadaki diğer sahalar gibi **dikey, hücum
  yukarı** (FotMob x → aşağıdan yukarı, y=0 → solda); ızgara yumuşatılmış renk katmanı olarak çizilir,
  ortalama pozisyon nokta ile; "Bu sezon / Son 5 maç" düğmeleri (tablist, ok tuşları); altında "N maç · lig
  maçları · hücum yönü ↑". Isı haritası verisi yoksa (2026-10-30 kararından beri her zaman): "Isı haritası verisi şu an yok."
- **Maç istatistikleri paneli:** üstte "Aynı lig ve mevkideki N oyuncuya göre (450+ dk)"; gruplar başlıklı;
  satır = ad, 90 dk değeri, (varsa) isabet yüzdesi, yüzdelik çubuğu + sayı. Çubuk rengi: üst dilim (≥67)
  olumlu, orta nötr, alt (≤33) uyarı tonu. 450 dk altı: çubuk yok, not var.
- Her iki panel de veri yoksa tek not: "Bu lig için maç başı istatistik yok".
- Tüm metinler ve istatistik adları `i18n/{tr,en}.js`'te; mobilde paneller alt alta, yatay taşma yok.

## 9. Test

- **Ayrıştırıcı:** önbellekten kesilmiş küçük örnekler — istatistikli/istatistiksiz lig, kesirli değer, bilinmeyen
  anahtar, Opta eşleşmesi, `<circle>` ayrıştırma, ısı haritası adresi yok.
- **Yükleyici + özet (veritabanı):** 90 dk hesabı, dakikası 0 maç, 450 dk eşiği, 5'ten az oyuncu, ters
  yüzdelik, ızgara sayımı ve sınır noktaları (x=105, y=68), ortalama pozisyon, son 5 maç seçimi, transferli
  oyuncunun iki satırı, profilde hangi satırın seçildiği.
- **API:** biçim, kapsam bayrakları, 404, grup sırası (kaleci).
- **Arayüz:** her istatistik/grup anahtarı iki dilde (node --test); eslint + build.
- **Görsel kontrol:** başsız Chrome ile bir TUR1 oyuncusu (ısı haritası var) ve bir SRB1 oyuncusu (yalnız
  istatistik), 1280 px ve 390 px.
- **Kabul:** gerçek veride kullanıcının tanıdığı birkaç oyuncunun ısı haritası ve yüzdelikleri futbol bilgisine
  uyuyor (kullanıcı bakar); doğrulama raporunda yeni tablolar için 0 KALDI.
