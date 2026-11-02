# 8.7d — Karşılaştırma + benzer oyuncu: son 12 ayın maç verisi

Tarih: 2026-11-02 · Durum: uygulandı (2026-11-02, kullanıcı kabulü; 8.7d kapandı) · Dal: `karsilastir-benzer-8-7d`

## 1. Amaç

8.7a'da toplanan maç sayfası verisi (maç başı oyuncu istatistikleri, dokunuş noktaları / ısı haritası) iki yerde
daha kullanılsın:

1. **Karşılaştırma ekranı (/karsilastir):** oyuncuların son 12 ayının 90 dk değerleri + kendi ligindeki yüzdelikler,
   yan yana ısı haritaları ve son 5 maç formu.
2. **Benzer oyuncu modeli:** oyuncunun sahada gerçekte top aldığı yer (ısı haritası) ve maç istatistiği
   yüzdelikleriyle daha isabetli benzerlik; kapsam TUR2 gibi liglere genişler.

### Kullanıcı kararları (2026-11-02)

- İkisi de yapılacak (ekran + model).
- Dönem: **son 12 ay** (sezon başında bu sezon tek başına az dakika; geçen sezonun maç sayfaları 8.7a'da toplandı).
- Farklı ligler yan yana: **ham 90 dk değeri + kendi ligindeki yüzdelik + uyarı** (lig gücüne göre düzeltme yok).
- Yaklaşım **A**: 12 ay özeti önceden hesaplanıp yeni tabloya yazılır; ekran ve model aynı tabloyu okur.
- Kalacak benzerlik modeline karşılaştırma raporundan sonra kullanıcı karar verir.

### Başarı ölçütü

- Yeni benzerlik modeli, iki modelin ortak kapsadığı oyuncularda "en benzer 5'in aynı alt mevkide olma oranı"nda
  eskisinden kötü değil ve kapsamı daha geniş (TUR2 dahil).
- Karşılaştırma ekranında maç verisi bölümü TR/EN, 1280 px ve telefon genişliğinde okunur.
- `dogrula` yeni tablo için 0 KALDI.

## 2. Veri katmanı: `core.player_profile_12m`

Migration `022_player_profile_12m.sql`. Oyuncu başına tek satır, her çalıştırmada baştan yazılır.

| Sütun | Anlam |
|---|---|
| `player_id` (PK) | core.players |
| `window_start`, `window_end` | pencere: `window_end` = core.match_player_stats'taki en son maç tarihi, başlangıç 365 gün öncesi |
| `competition_ref`, `club_id` | ana lig = pencerede en çok dakika alınan lig (eşitlikte son maçın ligi); o ligdeki son kulüp |
| `position_group` | GK / DEF / MID / ATT (core.players.position, 8.7a ile aynı eşleme) |
| `matches`, `minutes` | pencerede dakikası > 0 olan maçlar |
| `leagues` | JSONB `[{competition_ref, minutes, matches}]`, dakikaya göre azalan |
| `stats` | JSONB: 8.7a'nın `player_match_profile.stats` biçimiyle aynı (toplam, `p90`, kesirlilerde `pct`, `percentile`) |
| `peer_count` | yüzdeliğin hesaplandığı gruptaki oyuncu sayısı (null: yüzdelik yok) |
| `heat`, `heat_matches` | 12 ayın dokunuş ızgarası (8.7a ile aynı 21×14 ızgara) ve dokunuşu olan maç sayısı; ısı haritası yoksa null |
| `zones` | JSONB `{lanes: {left, center, right}, thirds: {own, middle, final}}` (yüzde, 8.7b `izgara_ozeti` ile aynı hesap) |
| `updated_at` | |

**Hesap kuralları**

- 90 dk değeri: toplam / dakika × 90 (8.7a `p90`); kesirlilerde isabet yüzdesi (8.7a kuralı).
- Oyuncunun bütün liglerdeki maçları toplanır (lig değiştiren oyuncunun iki ligi de sayılır).
- Yüzdelik: aynı **ana lig** + aynı mevki grubu + pencerede **≥ 450 dk** oyuncular arasında (8.7a `yuzdelik`,
  `TERS` istatistiklerde ters yön). Grupta 5'ten az oyuncu varsa yüzdelik yok (8.7a `EN_AZ_GRUP`).
- 450 dk altındaki oyuncunun satırı yine yazılır (90 dk değerleri görünür), `percentile` null.
- Isı haritası FotMob'un yayınlamadığı liglerde (TUR2, SRB1, ROU1, CRO1 vb.) `heat`/`zones` null; birden çok ligde
  oynamış oyuncuda yalnız dokunuşu olan maçlar ızgaraya girer, `heat_matches` bunu söyler.

**Modül:** `backend/features/profile_12m.py` (`python -m features.profile_12m`). `features/match_profile.py`'deki
`p90`, `yuzdelik`, `izgara`, `_istatistik_toplamlari`, `_oyuncu_istatistikleri`, `mevki_grubu` yeniden kullanılır
(gerekirse alt çizgisiz adla dışa açılır). `opponent_play.izgara_ozeti` bölge özetinde kullanılır.

**Çalışma sırası:** haftalık güncelleme ve `tarama_sonrasi`: `features.match_profile` → `features.profile_12m` →
`ml.similarity`. `ingest_run` kaydı tutulur (8.7a gibi).

**`dogrula`:** tablo boş değil; ≥ 450 dk oyuncu sayısı lig bazında mantıklı (BİLGİ); `window_end` en son maç
tarihiyle aynı; yüzdelikler 0–100.

## 3. Karşılaştırma ekranı

### 3.1 API

`GET /api/v2/players/{id}/profile-12m` →
`{ok, player:{id,name}, coverage:{stats, heatmap}, window:{start,end}, competition_name, club, position_group,
matches, minutes, min_minutes: 450, leagues:[{competition_ref, competition_name, minutes, matches}], stats, peer_count,
heat:{grid, matches}|null, zones|null, recent:[son 5 maç]}`.
Satır yoksa `ok: true, coverage: {stats: false, heatmap: false}` (404 değil; sayfa sütunu boş durum gösterir).
`recent` 8.7c `son_maclar` ile aynı. Yeri: `players_v2_routes.py` (profil uçlarının yanında).

### 3.2 Arayüz (`frontend/src/pages-v2/ComparePage.jsx` + yeni `KarsilastirMacVerisi.jsx`)

Mevcut tablo düzeni (oyuncular sütunda) içinde yeni bölüm **"Maç verisi — son 12 ay"**; her oyuncu için ayrı
`useQuery` (`["profile-12m", id]`), her hücre kendi yükleniyor/hata durumunu gösterir.

- **Dönem:** maç · dakika · ana lig; birden çok lig varsa altında "Premier League 900 dk · Championship 400 dk".
- **Form:** son 5 maç reytingi küçük sayılar (yeni → eski), tarih title'da.
- **İstatistik satırları:** başlıklar Pas / Hücum / Savunma / Kaleci. Hücre: `DilimCubugu` (90 dk değeri +
  yüzdelik çubuğu, kesirlilerde isabet). En iyi değer bugünkü gibi vurgulanır; `TERS` istatistiklerde düşük iyi.
  Satırlar karşılaştırılan oyuncuların mevki gruplarının birleşimi (kaleci satırları yalnız kaleci varsa);
  bütün oyuncularda boş satır gizlenir. 450 dk altında hücrede "yüzdelik için 450 dk" notu.
- **Isı haritası:** her sütunda küçük dikey saha (profil sayfasındaki çizim bileşeni `OyunBolumu.jsx`'ten) + altında
  "Sol %28 · Orta %32 · Sağ %40". Isı haritası yoksa "Bu ligde ısı haritası yok".
- Boş durum: "Son 12 ayda maç verisi yok".
- Mevcut **"Yüzdelik dilimler"** bölümü kalır (maç verisinde olmayan hatlar arası pas vb.), başlığı
  "Sezon istatistikleri (FotMob, bu sezon)" / "Season stats (FotMob, this season)" olur.
- Farklı lig uyarısına ek: "Yüzdelikler oyuncunun kendi liginde aynı mevkiye göre; ham değerleri lig gücüyle
  birlikte okuyun."
- Telefon: tablo bugünkü gibi yatay kayar, ilk sütun sabit; ısı haritası okunur boyutta.
- Bütün metinler `i18n/{tr,en}.js`.

## 4. Benzer oyuncu modeli

### 4.1 Özellikler (mevki grubu içinde)

**İstatistik yüzdelikleri** (`core.player_profile_12m.stats[*].percentile`; eksik → 50):

| Grup | İstatistikler |
|---|---|
| ATT | total_shots, xg, chances_created, xa, touches_opp_box, dribbles, passes_final_third, crosses, touches, was_fouled, aerial_duels, dispossessed, recoveries |
| MID | passes, passes_final_third, long_balls, chances_created, xa, touches, dribbles, total_shots, xg, recoveries, interceptions, tackles, duels_won, aerial_duels, dispossessed |
| DEF | tackles, interceptions, clearances, blocks, recoveries, aerial_duels, ground_duels, dribbled_past, passes, long_balls, passes_final_third, crosses, dribbles, touches |
| GK | saves, saves_inside_box, goals_prevented, goals_conceded, high_claims, sweeper_actions, punches, passes, long_balls |

**Sahadaki yer (6 sayı):** `zones` → sol/orta/sağ payı + kendi/orta/hücum üçte biri payı (0–100). Isı haritası
yoksa Transfermarkt ana mevkisinin saha koordinatından (`core.player_positions`, `pitch_x`/`pitch_y`) türetilir:
koordinatın düştüğü şerit ve üçte bir %100, diğerleri 0 (yumuşatma: komşu şeride/üçte bire %25, kalan normalize).
Bu 6 sayının toplam ağırlığı bugünkü konum ağırlığına (`KONUM_AGIRLIGI` × 2 sütun) eşitlenir.

**Kapsam:** `minutes ≥ 450` ve en az 8 istatistiği dolu oyuncular.

**Yöntem:** bugünkü gibi standartlaştırma → PCA (%90 varyans) → birim vektör → kosinüs; en benzer 50.

### 4.2 Karşılaştırma ve karar

`ml/similarity.py` iki modeli de kurar: `sezon` (bugünkü) ve `mac12` (yeni). Rapor (`docs/models/similarity.md`
+ `models/similarity.json`):

- Ortak kapsanan oyuncularda alt mevki uyumu (en benzer 5) ve rastgele 5'e karşı fark, mevki grubu bazında.
- Kapsam: model başına oyuncu sayısı, lig bazında.
- Örnekler: Haaland, Saka, bir TUR2 oyuncusu, bir SRB1 oyuncusu için iki modelin ilk 5'i yan yana.

Kazanan `models/similarity.json`'a `winner` olarak yazılır; **ilk seferde kullanıcı kararıyla** (öneri: `mac12`
alt mevki uyumunda kötü değilse `mac12`). Sonraki haftalık eğitimlerde kayıtlı karar kullanılır.

### 4.3 Tablo ve kullanım

Migration 022'de `core.player_similar`'a `model TEXT NOT NULL DEFAULT 'sezon'`. Yazılan liste: kazanan modelin
kapsadığı oyuncular için kazananın listesi; kazananın kapsamadığı ama diğer modelin kapsadığı oyuncular için diğerinin
listesi. Benzer oyuncu ucu (`/players/{id}/similar`), seviye filtresi ve asistan aracı aynı tabloyu okur;
uç cevabına `model` eklenir. Profil sayfasındaki listenin altında not: "Son 12 ayın maç verisine göre" /
"Sezon istatistiklerine göre".

Eğitim hata verirse tablo değişmez (yazma tek işlemde), hata günlüğe yazılır.

## 5. Hata durumları

- 12 ayda maç yok → API boş kapsam, ekranda "Son 12 ayda maç verisi yok".
- < 450 dk → yüzdelik null + not "Yüzdelik için en az 450 dk gerekiyor (şu an X dk)".
- Ana ligde eşit dakika → son maçın ligi.
- Yüzdelik grubunda < 5 oyuncu → yüzdelik yok.
- Isı haritası yok → `heat`/`zones` null; ekranda not; modelde Transfermarkt'tan türetilmiş bölge.
- Benzerlik eğitimi hatası → eski tablo kalır.

## 6. Testler

Backend (sahte verili, DB'siz ya da `db` işaretli küçük tablolar):
- Pencere sınırları (365. gün içeride, 366. dışarıda; `window_end` = en son maç).
- Lig değiştiren oyuncu: dakikalar toplanır, ana lig en çok dakika; eşitlikte son maç; yüzdelik ana ligde.
- 450 dk sınırı; < 5 oyunculu grup; ısı haritası olmayan lig.
- Transfermarkt koordinatından 6 bölge payı (sol bek, merkez forvet, sağ kanat örnekleri; toplam 100).
- Özellik matrisi: eksik → 50, konum ağırlığı; kapsam filtresi.
- Model karşılaştırma ölçütü ortak kapsamda; `player_similar` yazımında kazanan/diğer model önceliği.
- API ucu: dolu ve boş kapsam.

Frontend: yeni bileşen için `npm test` (saf yardımcılar: satır seçimi, en iyi değer, TERS), eslint, build.

## 7. Kabul (kullanıcıyla)

1. Gerçek veride `features.profile_12m` → `dogrula` (0 KALDI).
2. `ml.similarity` raporu → kullanıcı kazanan modeli seçer.
3. /karsilastir: Saka – Mbappé, Osimhen – bir TUR2 forveti, iki kaleci; TR/EN; 1280 px ekran görüntüsü,
   telefon görünümüne kullanıcı bakar.
4. Profil sayfasında benzer oyuncu listesi ve model notu.

## 8. Kapsam dışı

- Lig gücüne göre 90 dk düzeltmesi (kullanıcı kararı).
- Autoencoder (Aşama 9; bu özelliklerle sonra).
- Asistanın yeni 12 ay verisini kullanması (asistan 8.7c'de bu sezonun maç profilini kullanıyor; gerekirse 8.8 sonrası).

## 9. Kabul notları (2026-11-02)

- `features.profile_12m`: 10.823 oyuncu; `dogrula` 0 KALDI, 0 UYARI.
- `ml.similarity`: ortak kümede alt mevki uyumu (en benzer 5) ATT %79,5 / MID %59,7 / DEF %93,7 (`sezon`: %68,9 / %48,5 / %88,7);
  TUR2 333 oyuncuyla kapsamda. **Kullanıcı kararı: kazanan `mac12`** (`models/similarity.json` `winner`).
- Uygulamada spec'ten sapma: ısı haritası olmayan oyuncunun bölgesi, aynı gruptaki aynı alt mevkideki ısılı oyuncuların
  ortalamasından (yetmezse saha hücresi ortalaması, en son Transfermarkt koordinatı); düz koordinat ölçeği ısı haritasıyla uyuşmuyordu.
- Açık iyileştirme adayı: ısı haritası olmayan 7 ligin oyuncuları `mac12`'de birbirine kümeleniyor (forvette en benzer 5'in
  %77'si yine ısısız; taban %24, `sezon` modelinde %48).
- Ekran kabulü: Saka–Mbappé, Osimhen–TUR2 forvetleri, iki kaleci, TR/EN, 1280 px ve telefon (kullanıcı); profil sayfası benzer
  listesi ve model notu.
