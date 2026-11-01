# Rakip oyun yapısı — ortalama diziliş, bölgeler, kilit pasörler, zayıf halkalar (Aşama 8.7b) — Tasarım

Tarih: 2026-10-31 · Durum: uygulandı (2026-11-01, kullanıcı kabulü; 8.7b kapandı)

## 1. Amaç ve kapsam

Aşama 8.7'nin ikinci parçası. 8.7a'nın topladığı maç başı oyuncu istatistiklerini (`core.match_player_stats`) ve
dokunuş noktalarını (`core.match_player_touches`) rakip sayfasında **rakibe önlem almak** için kullanır.
Kullanıcı (2026-10-31): dört sorunun hepsi önemli, sıralamayı ve ayrıntıyı tasarım belirlesin.

| Bölüm | Cevapladığı soru | Veri |
|---|---|---|
| Gerçek ortalama diziliş | Sahada gerçekte nasıl diziliyorlar? | dokunuşlar + muhtemel 11 |
| Oynadıkları bölgeler | Hangi kanattan, sahanın neresinden oynuyorlar? | dokunuşlar |
| Kilit pasörler | Kimi durdurursak oyunları bozulur? | maç istatistikleri |
| Zayıf halkalar | Kime yüklenelim? | sezon yüzdelikleri (`core.player_match_profile`) + maç istatistikleri |

Kullanıcı kararları (2026-10-31):
- Zayıf halkalar bu parçaya dahil (8.7c'ye bırakılmadı).
- Yaklaşım **A**: istek anında hesap, ayrı uç. Hazır haftalık takım tablosu (sabit pencereler, migration) ve
  mevcut `/opponent/{id}` cevabına gömme (cevap büyür, ısı haritası olmayan ligde boşuna sorgu) reddedildi.
- Eşikler onaylandı: sapma notu 10 m, ortalama pozisyon için en az 30 dokunuş, kilit pasör ve zayıf halka için son
  N maçta en az 180 dk, zayıf halka en kötü %25, sezon kıyası için 450 dk.

Kapsam dışı: lig ortalamasına göre bölge kıyası (ligin bütün dokunuşlarını okumak gerekir; istenirse sonra),
taktik motoru kuralları ve asistan soruları (8.7c), karşılaştırma sayfası ve benzer oyuncu (8.7d), kupa maçları.

## 2. Veri kapsamı

- Maç istatistikleri: hemen her ligde. **Yok:** URU1, BUL1, MNE1, ALB1 (sayfada `playerStats` boş).
- Dokunuşlar (ısı haritası): büyük 5, 2. ligler, TUR1, GRE1, ARG1, BRA1, COL1. **Yok:** SRB1, CRO1, TUR2, ECU1,
  CHI1. Bu liglerde ortalama diziliş ve bölgeler gösterilmez; kilit pasörler ve zayıf halkalar gösterilir.
- Koordinatlar: dokunuşlar 0–105 × 0–68, iki takım da soldan sağa hücum, y=0 hücum eden takımın sol kenarı.
  Muhtemel 11 yerleşimi FotMob `horizontalLayout`: x 0 (kendi kalesi) → 1 (rakip kale), y 0 sol → 1 sağ.
  **Uygulama ön koşulu:** önbellekteki gerçek bir maçta bilinen bir sol bekle iki koordinatın aynı yöne baktığı
  doğrulanır; bakmıyorsa dönüşüm buna göre düzeltilir ve teste yazılır.

## 3. Veri akışı

```
OpponentPage (son N maç seçimi)
   ├─ GET /api/v2/opponent/{id}?last=N         (mevcut)
   └─ GET /api/v2/opponent/{id}/play?last=N    (yeni)  → RakipOyunBolumu.jsx (4 panel)
            │
   opponent_routes.oyun_yapisi
     mac_verisi(cur, club_id, N)  → maçlar + match_players (muhtemel 11 için, mevcut)
     core.match_player_stats      ┐ (source, match_id, team_ref) ile yalnız bu takımın satırları
     core.match_player_touches    ┘
     core.player_match_profile    → oyuncuların sezon yüzdelikleri + mevki grubunun isabet dağılımı
            │
   opponent_play.py  (saf fonksiyonlar, DataFrame girer → sözlük çıkar)
     ortalama_dizilis · bolgeler · kilit_pasorler · zayif_halkalar
```

Yeni tablo ya da migration yok. Sorgular mevcut birincil anahtarı kullanır (`source, match_id, …`).

## 4. Hesap kuralları (`backend/opponent_play.py`)

**Genel:** rakip sayfasında seçili son N maçın içindeki, istatistiği olan lig maçları kullanılır ("N maça göre").
Oyuncu satırları `team_ref` ile analiz edilen takıma ait olanlardır; karşı takım hiçbir hesaba girmez.

### 4.1 Gerçek ortalama diziliş (dokunuş olan liglerde)
- Oyuncular: muhtemel 11 (`opponent.muhtemel_11`). Muhtemel 11 kurulamazsa bölüm null.
- **Gerçek yer:** oyuncunun son N maçtaki bütün dokunuş noktalarının ortalaması (Opta/FotMob ortalama pozisyonu
  da dokunuşlardan hesaplanır).
- **Kâğıttaki yer:** muhtemel 11'deki `x, y` (0–1) → metre: `x × 105`, `y × 68`.
- Dokunuşu **30'dan az** olan oyuncunun `real` alanı null (az veriyle yanıltıcı).
- **Sapma notu:** gerçek ile kâğıttaki yer arasındaki uzaklık **10 m'den fazlaysa** not adayı. Her aday için
  baskın eksen yön anahtarı olur: x farkı büyükse `forward`/`back`, y farkı büyükse `left`/`right`; `meters` o
  eksendeki fark (yuvarlanmış). Uzaklığa göre en büyük **3** not döner.

### 4.2 Oynadıkları bölgeler (dokunuş olan liglerde)
- Takımın bütün oyuncularının son N maçtaki dokunuşları tek ızgarada: **21 × 14** (profildekiyle aynı ızgara ve
  sınır kuralı: x=105 son sütuna, y=68 son satıra), hücre sayısı / dokunuşu olan maç sayısı (ondalık 1).
- **Kanat dağılımı:** kaleci hariç dokunuşların yüzdesi; şeritler y ∈ [0, 22.67) sol, [22.67, 45.33) orta,
  [45.33, 68] sağ.
- **Üçte birler:** kaleci hariç; x ∈ [0, 35) kendi yarı alanı, [35, 70) orta, [70, 105] hücum.
- Yüzdeler tam sayıya yuvarlanır; yuvarlama farkı en büyük dilime eklenerek toplam 100 tutulur.

### 4.3 Kilit pasörler (istatistik olan her ligde)
- Adaylar: son N maçta **≥180 dk** oynayan, kaleci olmayan oyuncular.
- 90 dakika değerleri: `chances_created`, `passes_final_third`, `xa` (ligde hiç yoksa null). `pass_pct` =
  toplam `passes_ok` / toplam `passes_total` (deneme 0 ise null).
- `pass_share` = oyuncunun `passes_total` toplamı / takımın aynı maçlardaki `passes_total` toplamı (%, tam sayı).
- Sıra: `chances_created` p90 azalan, eşitlikte `pass_share` azalan, sonra dakika azalan. İlk **5**.

### 4.4 Zayıf halkalar (istatistik olan her ligde)
- Adaylar: muhtemel 11 ∪ son N maçta ≥180 dk oynayanlar; kaleci hariç.
- Kıyas: oyuncunun şu anki kulübünün ligindeki **bu sezon** `player_match_profile` satırı; sezonda **<450 dk**
  ise ya da satır yoksa kıyas dışı.
- Sinyaller (her biri bir yüzdelik, 0–100, yüksek = iyi):
  - `dribbled_past` — profildeki yüzdelik (zaten ters çevrili: çok çalım yiyen düşük).
  - `dispossessed` — profildeki yüzdelik (ters çevrili).
  - `aerial_lost` — `aerial_duels.pct` (hava ikilisi isabeti) için, aynı sezon + lig + mevki grubundaki ≥450 dk
    oyuncuların `pct` dağılımında yüzdelik (8.7a'nın `yuzdelik` fonksiyonu). Grup <5 oyuncuysa sinyal yok.
  - `ground_lost` — aynı şekilde `ground_duels.pct` için.
- Oyuncu, en düşük sinyali **≤25** ise listeye girer; o sinyal ve yüzdeliği döner. Sıra: yüzdelik artan,
  eşitlikte sezon dakikası azalan. En çok **5** oyuncu.

## 5. API

`GET /api/v2/opponent/{club_id}/play?last=10` — `last` mevcut uçla aynı sınırlar (3–60, varsayılan 10).

```json
{
  "ok": true,
  "coverage": {"stats": true, "touches": true},
  "based_on": {"stats": 9, "touches": 9, "requested": 10},
  "average_shape": {
    "formation": "4-2-3-1",
    "players": [{"player_id": 12, "name": "…", "position": "RB",
                 "paper": {"x": 30.5, "y": 58.0}, "real": {"x": 44.6, "y": 61.2}, "touches": 412}],
    "notes": [{"player_id": 12, "name": "…", "kind": "forward", "meters": 14}]
  },
  "zones": {"grid": [0.0, 1.5, …], "cols": 21, "rows": 14,
            "lanes": {"left": 38, "center": 27, "right": 35},
            "thirds": {"own": 24, "middle": 43, "final": 33}},
  "playmakers": [{"player_id": 7, "name": "…", "minutes": 780, "chances_created": 2.4,
                  "passes_final_third": 6.1, "xa": 0.28, "pass_pct": 84, "pass_share": 14}],
  "weak_links": [{"player_id": 4, "name": "…", "position_group": "DEF",
                  "signal": "aerial_lost", "percentile": 12, "season_minutes": 1240}]
}
```

`requested` = istenen N; `stats` / `touches` = son N maçtan istatistiği / dokunuşu olan maç sayısı.

Hata ve eksik veri:
- Kulüp yok → 404.
- Son N maçta istatistik satırı yok → `coverage.stats` false; dört bölüm null / boş liste.
- Dokunuş yok → `coverage.touches` false; `average_shape` ve `zones` null.
- Muhtemel 11 kurulamaz → `average_shape` null (bölgeler gelir).
- Listeler boş olabilir (kimse 180 dk'yı geçmedi, kimse ≤25 değil); hata değil.
- Notlar ve sinyaller anahtar olarak döner; cümleyi arayüz iki dilde kurar.

## 6. Arayüz

- Yeni dosya `frontend/src/pages-v2/RakipOyunBolumu.jsx`; `OpponentPage.jsx` kendi sorgusuyla (react-query,
  anahtar `["opponent-play", id, last]`) yükler; her panel kendi yükleniyor/hata durumunu gösterir.
- Yerleşim (mevcut iki sütun; mobilde alt alta, yatay taşma yok):
  - Sol: Form → Muhtemel 11 → **Gerçek ortalama diziliş** → **Oynadıkları bölgeler** → Kilit oyuncular → Şutlar
  - Sağ: Eksikler → **Kilit pasörler** → **Zayıf halkalar** → Dizilişler → Gol zamanları → Gol türleri
- **Gerçek ortalama diziliş:** yeni `AverageShapePitch` (`components/pitch.jsx`): dikey saha, hücum yukarı;
  kâğıttaki yer boş daire, gerçek yer dolu daire, aralarında ince çizgi; ad dolu dairenin altında; `real` null
  ise yalnız boş daire. Altta sapma notları ("Sağ bek kâğıttakinden 14 m önde") ve "N maça göre · dokunuş
  ortalaması".
- **Oynadıkları bölgeler:** mevcut `HeatMap` (takım ızgarası); altında iki yığılmış yüzde çubuğu
  (Sol/Orta/Sağ, Kendi yarısı/Orta/Hücum bölgesi), değerler yazılı.
- **Kilit pasörler:** tablo — oyuncu (profil bağlantısı), dk, yaratılan pozisyon/90, son üçte bire pas/90, xA/90
  (ligde yoksa sütun gizli), pas isabeti %, pas payı %.
- **Zayıf halkalar:** liste — oyuncu (bağlantı), mevki, sinyal cümlesi ("Hava toplarında zayıf: ligdeki aynı
  mevkideki oyuncuların %12'sinden iyi"), sezon dakikası; altta "Sezon geneli, aynı lig ve mevkideki 450+ dk
  oyunculara göre."
- Boş durumlar: istatistik yoksa dört panel yerine tek not "Bu lig için maç başı istatistik yok"; dokunuş yoksa
  diziliş ve bölge panellerinde "Bu lig için ısı haritası verisi yok"; eksik maçta başlık altında
  "10 maçtan 9'una göre"; boş liste notları.
- Dokunulan kodda iyileştirme: `HeatMap` ekran okuyucu etiketini dışarıdan alabilir (`ariaLabel`); bulanıklık
  filtresinin kimliği `useId` ile her haritaya özel (sabit `isiBulanik` çakışmasın).
- Bütün metinler, sinyal ve not anahtarları `i18n/{tr,en}.js`'te iki dilde.

## 7. Test

- **`tests/test_opponent_play.py`** (veritabanısız, küçük DataFrame'ler):
  ortalama diziliş — metre dönüşümü, <30 dokunuş null, 10 m eşiği, en büyük 3 not, yön anahtarı;
  bölgeler — sınır noktaları, kaleci hariç, yüzde toplamı 100, maç sayısına bölme;
  kilit pasörler — 180 dk eşiği, p90 ve pas payı, sıralama/eşitlik, xA yokken null;
  zayıf halkalar — ≤25 eşiği, ters istatistikler, isabet yüzdeliği, grup <5, 450 dk altı kıyas dışı, en çok 5;
  karşı takımın oyuncuları hiçbir hesaba girmez.
- **API** (yeni `tests/test_opponent_play_route.py`, `test_match_profile_route.py` düzeninde): biçim, 404, istatistiksiz ve dokunuşsuz lig
  kapsam bayrakları, `based_on`, `last` sınırları.
- **Arayüz:** yeni anahtarların iki dilde varlığı (`node --test`), eslint + build.
- **Görsel kontrol:** başsız Chrome, 1280 px ve 390 px: dokunuşu olan bir rakip (TUR1) ve yalnız istatistiği
  olan bir rakip (SRB1).
- **Kabul:** kullanıcının tanıdığı birkaç rakipte (ör. Galatasaray, Beşiktaş) ortalama diziliş, kanat tercihi,
  kilit pasörler ve zayıf halkalar futbol bilgisine uyuyor.

## 8. Sıra ve dal

- Dal: `mac-istatistik-8-7a` üstünde yeni dal `rakip-oyun-8-7b`. 8.7a tarama + kapanışı bitmeden main'e alınmaz.
- Gerçek veriyle denemeler tarama ve `match_loader` → `features.match_profile` bittikten sonra; o zamana kadar
  testler küçük örneklerle.
