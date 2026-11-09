# Ertelenen küçük maddeler

Kapanmış işlerin son incelemelerinde "küçük (minor), sonra bakılır" diye bırakılan maddeler. Kaynak: `.superpowers/sdd/`
çalışma klasörleri (2026-11-09'da silindi; maddeler buraya taşındı). Hiçbiri yanlış veri göstermiyor; çoğu kod temizliği,
eksik test ya da nadir kenar durumu. Düzeltilen madde buradan silinir.

## 8.5 Asistan paneli (2026-10-23)

- Ctrl+Shift+K / AltGr+K de kısayolu tetikliyor; Mac'te kısayol etiketi de "Ctrl K".
- Cevap beklerken "Yeni sohbet" → geç gelen cevap yeni sohbete ekleniyor.
- 👎'ye yeniden basmak kayıtlı neden/notu siliyor.
- Örnek/öneri düğmesi yazılmış taslağı siliyor.
- Belirsiz ad seçiminden sonra "Tekrar dene" ham soruyu gösteriyor.
- Telefonda tam ekran panelde odak hapsi ve arka plan kaydırma kilidi yok; geri tuşu paneli kapatmıyor.
- Karşılaştırma sayfasında tek oyunculuk soru ilk oyuncuyu kullanıyor.
- Veri sağlığında niyet anahtarları ham görünüyor (`player_stats`).
- `Baglam.page` doğrulanmamış sözlük (yanlış tipte 422 yerine status error).
- İki sekmede sohbet geçmişi birbirinin üzerine yazar (geçmiş Aşama 10'a kadar tarayıcıda).
- `understood_pct`, `error` durumunu anlaşılmış sayıyor (oran hafif yüksek).
- Açılıştan hemen sonraki ilk soru model yüklemesini ~80 sn bekleyebilir.

## 8.7a Maç istatistikleri ve ısı haritası (2026-10-30)

- `_sayi` her zaman float döner (goals 1.0); kesirde value var total yok durumunun testi yok.
- Aynı `opta_id` iki oyuncuda olursa eşlemede sonuncusu kalır.
- `int(team_fotmob_id)`: teamId None gelirse tüm yüklemeyi düşürür.
- Dokunuş `team_ref` yolu testsiz; DB testi dokunuş `club_id`'sini doğrulamıyor.
- Yüzdelik hesabı grup başına O(G²) (≈10–20 sn); `searchsorted` ile O(G log G) olur.
- `competition_ref` üzerinde indeks yok; ızgara NaN/uzunluk farkını süzmüyor; kulüp seçimi dokunuş tarihlerine bakmıyor.
- Profil ısı haritasında season ve last5 ikisi de null ise sayfa çöker (spec'e göre imkânsız); Home/End tuşu yok;
  sabit id'ler; yükleme → yüklü düzen kayması; mobilde etiket kırpılması.
- `dogrula` eşleşme yüzde biçimi diğer uyarılardan farklı (%62 / 62%).
- Test eksikleri: last5 ısı haritası dalı, kesirli/ters yüzdelik, NULL mevki, aynı gün son-5 sıralaması, çok sezonlu fikstür.

## 8.7b Rakip oyun yapısı (2026-10-31)

- Düello isabetinde en az deneme sayısı yok (az denemeyle "hava toplarında zayıf" çıkabilir).
- `oyun_verisi` tam `takim_analizi`'ni çağırıyor; `aday_oyuncular` iki kez hesaplanıyor.
- `player_match_profile (competition_ref, season)` indeksi yok.
- Sapma notunun React key'i `player_id` null iken çakışabilir.
- Oyun sorgusu hatasında dört ayrı hata kutusu.
- Rota testinde `match_players` yok → `average_shape` uçtan uca test edilmiyor.

## 8.7c Taktik + asistan yeni veri (2026-11-01)

- M1: kategori filtresi bastıran kuralı görmüyor.
- M5: `takim_analizi` iki kez çağrılıyor.
- M8: oyuncu şerit sınırları belgelenmeli.

## 8.7d Karşılaştırma + benzer oyuncu 12 ay (2026-11-02)

- Isısız aynı alt mevki oyuncuları aynı bölge vektörünü alır; `isisiz_pay` oyuncunun kendisini sayar; koordinatsız oyuncu
  doğrudan `tm_bolgeleri(0.5, 0.5)`. (İlgili açık iyileştirme: ısı haritası olmayan 7 lig oyuncuları mac12'de birbirine kümeleniyor.)
- `pitch_y` tam 1/3'te float sınırı hücum üçte birine düşüyor; `LATERAL LIMIT 1` ORDER BY yok; `lanes/thirds` dict değilse AttributeError.
- Eşit dakikalı ligler `leagues` listesinde son tarihe göre sıralanmıyor; 450+ dk sayımında "ana lig" etiketi.
- Dokunuşlar lig lig yükleniyor (bellek en büyük ligle sınırlı).
- `bolgeMetni` eksik şeridi 0 gösterir; DilimCubugu yüzdeliksiz değeri çubuksuz gösterir; iskelet erişilebilirliği.
- Kod temizliği: `_oku` kopyası, `similarity.py` ~415 satır, test importları dosya ortasında, uçta model için ek sorgu.
- Test eksikleri: kesirli istatistik ligler arası birleşimi, yalnız 0 dk'lı lig, `profil_12m_kapsami` DB duman testi, sınır/NaN koordinat.

## Daha önceki (bellek notlarından)

- 8.4 taktik motoru: tükenmiş kadroda uyum 0 yuvaya oyuncu; negatif diziliş etkisi "+-5" yazımı; erişilebilirlik (saha aria,
  tablist ok tuşları); kendi takımına bakarken yanlış ipucu; "veya" dalında karar vermeyen sinyal güven notuna giriyor;
  mevcut diziliş eşitlik bozma; bilinmeyen topic sessiz / "next" rakip DB'de yoksa yanıltıcı mesaj.

Koşu verisi (Premier Lig, Bundesliga) işlerinin ertelenen maddeleri kendi spec'lerinin kabul notlarında (§7).
