"""Niyet modeli için eğitim verisi üretici (şablon + mini dilbilgisi + yazım hatası).

Şablon dili:
  [a|b|]        seçeneklerden biri ("|]" ile biten boş seçenek = hiçbiri)
  {O} {O2}      oyuncu adı (maskeli: OYUNCUADI);  {K} {K2} kulüp (KULUPADI)
  {O}'nun       ad + ek: kesme işaretiyle ("Salah'ın" → "OYUNCUADI in") ya da bitişik
                ("asensioya" → "OYUNCUADI") yazılmış gibi rastgele
  {YAS} {BUTCE} {POZ} {LIG} {BOLGE} {N} {DK}   gerçekçi değerlerle doldurulur

Üretilen metin, soru sırasında varliklar.cikar'ın ürettiği maskeli metinle aynı biçimdedir.
Doğrulama sızıntısız olsun diye şablonlar (cümle kalıpları) eğitim/test arasında ayrılır.
"""

import random
import re
from functools import lru_cache

from assistant.varliklar import KULUP_ETIKETI, OYUNCU_ETIKETI, _hazirla, ondalik_geri


NIYETLER = {
    "player_profile": [
        "{K} [takımında|kadrosunda|forması giyen] {O} [kaç yaşında|ne zaman doğdu|hangi mevkide]",
        "{K}'nin oyuncusu {O} hakkında [genel|] bilgi", "{O} [oyuncusu|futbolcusu] [kimdir|hakkında bilgi ver]",
        "{O} oyuncusu hangi mevkide ve hangi dizilişlerde rahat oynar", "{O}'nun asıl mevkisi ne",
        "{O}'nun [uyruğu|milliyeti] ne", "{O}'nun [kontrat|sözleşme] durumu", "{O} [kaç doğumlu|hangi yıl doğdu]",
        "{O} için kısa bir profil çıkar", "{K}'deki {O} [kim|nasıl bir oyuncu]",
        "{O} kaç yaşında", "{O}'nun yaşı kaç", "{O} [hakkında|ile ilgili] [bilgi ver|bilgi|ne biliyorsun]",
        "{O} kimdir", "{K}'de oynayan {O} kaç yaşında", "{O} hangi takımda oynuyor", "{O} şu an nerede oynuyor",
        "{O}'nun piyasa değeri ne kadar", "{O} kaç para", "{O}'nun değeri [kaç|ne]",
        "{O}'nun sözleşmesi ne zaman bitiyor", "{O}'nun kontratı [kaç yılına kadar|ne zaman bitecek]",
        "{O} hangi [mevkide|pozisyonda] oynuyor", "{O} [sağ|sol] ayaklı mı", "{O}'nun boyu kaç",
        "{O} nereli", "{O}'nun adil değeri ne", "{O} değerinin altında mı", "{O}'nun potansiyeli nasıl",
        "{O} hangi rolde oynar", "{O}'nun profilini [göster|aç|çıkar]", "{O} kim [ya|]",
        "{O} [hangi mevkide|nerede] daha [verimli|rahat] oynar", "{O}'nun oynadığı pozisyonlar",
        "bana {O}'yu anlat", "{O} nasıl bir oyuncu",
        "how old is {O}", "tell me about {O}", "who is {O}", "what is {O}'s market value",
        "when does {O}'s contract expire", "which position does {O} play", "where does {O} play now",
        "{O} profile",
    ],
    "player_stats": [
        "{O} oyuncusunun [topu|pasları] [ne kadar|] [verimli|isabetli] kullanma yüzdesi",
        "{O}'nun [kilit pas|şut|top kaybı|top çalma|hava topu] [sayısı|istatistiği|oranı]",
        "{O} oyuncusunun [son yılında|son sezonunda] kaç maça çıktığı ve [diğer|] istatistikleri",
        "{O} [eski|önceki] takımında [neden|niye] [oynamadı|süre alamadı|başarısız oldu]",
        "{O}'nun [dakika başına|90 dakikada] [gol|asist|şut] [ortalaması|sayısı]", "{O}'nun sezonlara göre gol sayıları",
        "{O}'nun beklenen asist değeri", "{O} kaç kez ilk 11'de başladı",
        "{O}'nun [bu sezonki|bu sezon] istatistikleri", "{O} bu sezon kaç gol attı", "{O} kaç asist yaptı",
        "{O} [son bir yılda|son yılında|bu sezon] kaç maça çıktı", "{O} kaç dakika oynadı",
        "{O}'nun [bütün|tüm|] istatistiklerini ver", "{O}'nun reytingi kaç", "{O}'nun xg değeri",
        "{O}'nun pas isabeti", "{O}'nun hatlar arası pas sayısı", "{O}'nun pas analizini yap",
        "{O} topu ne kadar verimli kullanıyor", "{O}'nun ikili mücadele başarısı",
        "{O}'nun geçen sezonki performansı", "{O}'nun sezon sezon istatistikleri",
        "{O} önceki takımında neden başarılı olamadı", "{O} son maçlarda nasıl oynadı", "{O}'nun formu nasıl",
        "{O}'nun 90 dakikada kaç şutu var", "{O} kaç top kazanıyor", "{O}'nun dripling sayıları",
        "{O}'nun performansı nasıl", "{O} bu sezon ne yaptı",
        "{O} stats", "how many goals has {O} scored this season", "how many matches did {O} play",
        "show me {O}'s statistics", "{O}'s pass accuracy", "how is {O} performing", "{O}'s numbers last season",
    ],
    "player_injuries": [
        "{O}'nun sakatlık geçmişi", "{O} sakat mı", "{O} ne zaman [dönüyor|sahalara dönecek]",
        "{O}'nun sakatlık riski [ne|nedir|nasıl|]", "{O} çok sakatlanıyor mu", "{O} kaç maç kaçırdı",
        "{O}'nun sakatlıkları [hangi dönemde|ne zaman] oldu", "{O} sakatlığa yatkın mı",
        "{O} [kaç gün|ne kadar] sakat kaldı", "{O}'nun son sakatlığı ne", "{O} [ağır|ciddi] sakatlık geçirdi mi",
        "{O}'nun sakatlık durumu", "{O} hamstring sakatlığı yaşadı mı", "{O} fiziksel olarak sağlam mı",
        "{O} oynayabilecek durumda mı",
        "is {O} injured", "{O} injury history", "how injury prone is {O}", "when will {O} be back",
        "how many games did {O} miss through injury",
    ],
    "player_goals": [
        "{O}'nun gollerinin kaçı penaltı", "{O} kaç penaltısız gol attı", "{O}'nun attığı gollerin kaçı penaltısız",
        "{O}'nun gollerinin kaçı skor değiştiren gol", "{O} kaç [eşitlik|beraberlik] golü attı",
        "{O} kaç kez takımını öne geçirdi", "{O}'nun galibiyet golleri", "{O} kaç maçı tek başına kazandırdı",
        "{O}'nun gollerinin kaçı takımının ilk golü", "{O} takımın [ilk|ikinci] golünü kaç kez attı",
        "{O}'nun golleri ne kadar [önemli|kritik|belirleyici]", "{O}'nun gol dökümü", "{O} gollerini ne zaman atıyor",
        "{O}'nun golleri maçın sonucunu değiştiriyor mu", "{O}'nun kritik golleri",
        "how many of {O}'s goals were penalties", "{O} non penalty goals", "how many winning goals did {O} score",
        "{O} goal breakdown", "does {O} score important goals",
    ],
    "compare_players": [
        "{O} ile {O2}'yi karşılaştır", "{O} mi {O2} mi daha iyi", "{O} {O2} karşılaştırma",
        "{O}'nun {O2}'ye göre artıları ve eksileri", "{O} ve {O2} [arasındaki farklar|kıyasla]",
        "{O} {O2}'den daha mı iyi", "{O}'yu {O2} ile kıyasla", "{O} mu yoksa {O2} mi almalıyız",
        "{O} ile {O2} arasında hangisi daha verimli", "{O}'nun {O2}'ye göre güçlü ve zayıf yönleri",
        "{O} vs {O2}", "{O} {O2} hangisi", "{O}, {O2} ve {O} karşılaştır",
        "compare {O} and {O2}", "{O} or {O2} who is better", "{O} versus {O2}",
        "pros and cons of {O} compared to {O2}", "is {O} better than {O2}",
    ],
    "find_players": [
        "{YAS} fiziksel olarak güçlü {POZ}ları {BOLGE}'dan sırala", "{K} [seviyesinde|klasmanında] oyuncular öner",
        "takımımıza uygun {YAS} {POZ} [bul|öner]", "{LIG} 1. liglerinde oynayan [ve|] sözleşmesi biten oyuncular",
        "[kiralık|ucuz] alabileceğimiz {POZ}lar", "{BOLGE} pazarında {BUTCE} altı {YAS} oyuncular kimler",
        "bu yaz [bedavaya|serbest] alabileceğimiz {POZ}lar", "{LIG}'de en çok gol atan {YAS} oyuncular",
        "{YAS} {POZ} [bul|öner|sırala|listele]", "{LIG}'de [oynayan|] {YAS} {POZ}",
        "{BUTCE} [altında|altı|kadar] {POZ} [öner|bul|lazım]", "{BOLGE}'dan {YAS} oyuncular",
        "{LIG}'de [performansı ile|] dikkat çeken {YAS} [futbolcular|oyuncular]",
        "bonservisi olmayan [oyuncuları|{POZ}] sırala", "sözleşmesi biten {POZ}lar", "serbest kalacak oyuncular kimler",
        "{LIG}'nin en iyi {POZ}ları", "{BUTCE} bütçeyle hangi {POZ}ları alabiliriz",
        "uzun boylu {POZ} [bul|lazım|arıyorum]", "sol ayaklı {POZ} [öner|bul]", "fiziksel olarak güçlü {POZ}lar",
        "{K} seviyesinde {YAS} {POZ}", "{BOLGE}'dan {BUTCE} altı {POZ}", "{YAS} yetenekli oyuncular kimler",
        "ucuz ve iyi {POZ} öner", "{POZ} arıyoruz {BUTCE} bütçemiz var", "{LIG}'deki en değerli {YAS} oyuncular",
        "değerinin altında [olan|kalan] {POZ}lar", "potansiyeli yüksek gençler", "{LIG} {POZ} listesi",
        "find {YAS} {POZ} in {LIG}", "best {POZ} under {BUTCE}", "young talents in {LIG}",
        "free agent {POZ}", "recommend a {POZ} from {BOLGE}", "list {LIG} {POZ} {YAS}",
    ],
    "similar_players": [
        "{O}'ya benzeyen oyuncular", "{O} yerine kimi alabiliriz", "{O} yerine [takıma|] hangi oyuncuyu alalım",
        "{O} gibi [bir oyuncu|oyuncular] [bul|öner|lazım]", "{O}'nun alternatifi kim", "{O} tarzında oyuncular",
        "{O}'ya benzer ama daha ucuz", "{O}'nun yerini kim doldurur", "{O} giderse yerine kim gelir",
        "{O} profilinde {BUTCE} altı oyuncu", "{O}'nun benzeri {YAS}", "{O}'nun yedeğini bul",
        "{O} gibi oynayan [genç|ucuz] oyuncu", "{O}'yu satarsak yerine kimi alırız",
        "players similar to {O}", "replacement for {O}", "who plays like {O}", "cheaper alternative to {O}",
        "find me a {O} type player",
    ],
    "team_analysis": [
        "rakip takım maçın {DK}. dakikasından sonra kaç gol attı", "rakip takım hangi dakikalarda gol yiyor",
        "{K} takımı fiziksel olarak hangi dakikalarda [yoruluyor|düşüyor]", "{K}'nin maç sonlarında gol yeme oranı",
        "{K} takımı bu sene attığı gollerin dakikalara dağılımı", "{K} hangi periyotta daha çok gol yemiş",
        "{K}'nin son oynadığı maçtaki dizilişi ve pozisyonları", "{K}'nin oyuncularının sahadaki ortalama pozisyonları",
        "{K} takımının [genel|] [oyun|maç] [taktiği|planı|anlayışı] ne", "rakibin muhtemel kadrosu ne",
        "{K} [önde|yüksek] baskı yapan bir takım mı", "{K}'nin gollerinin kaçı [kontradan|duran toptan|penaltıdan]",
        "{K} nasıl oynuyor", "{K}'nin dizilişi ne", "{K} hangi dizilişle oynuyor", "{K}'nin muhtemel 11'i",
        "{K}'nin kilit oyuncuları kimler", "{K}'nin genel maç taktiği ne", "{K}'nin oyun felsefesi",
        "{K} maçın {DK}. dakikasından sonra kaç gol attı", "{K} hangi dakikalarda gol yiyor",
        "{K}'nin gollerinin kaçı duran toptan", "{K} hangi periyotta daha çok gol atıyor",
        "{K}'nin son {N} maçı", "{K}'nin formu nasıl", "{K}'nin eksikleri kim", "{K}'de sakat oyuncular kimler",
        "{K}'nin hocası kim", "{K}'nin attığı ve yediği goller", "{K} [deplasmanda|evinde] nasıl",
        "{K}'nin şut haritası", "{K} kaç gol yedi", "{K} duran toptan gol yiyor mu", "{K}'yi analiz et",
        "{K} sence nasıl bir taktikle karşımıza çıkacak", "{K} hangi oyuncularla oynuyor",
        "{K} fiziksel olarak hangi dakikalarda düşüyor", "{K}'nin son maçtaki dizilişi ve oyuncuların pozisyonları",
        "{K}'nin kontra gol sayısı", "{K}'nin geçen sezonki dizilişleri", "rakip {K} hakkında bilgi",
        "how does {K} play", "{K} formation", "{K} probable lineup", "{K} key players", "analyse {K}",
        "when does {K} concede goals", "{K} recent form", "who is injured at {K}",
    ],
    "next_match": [
        "{K}'nin [önümüzdeki|gelecek] hafta oynayacağı rakibin dizilişi [ve|] hocası",
        "{K} bu hafta sonu kime karşı oynuyor ve rakip nasıl", "{K}'nin sıradaki rakibinin dikkat çeken oyuncuları",
        "{K}'nin [ligdeki|] bir sonraki maçı hangi takımla",
        "{K}'nin sıradaki rakibi kim", "{K} bu hafta kiminle oynuyor", "{K}'nin bir sonraki maçı ne zaman",
        "{K}'nin bundan sonraki hafta oynayacağı takım", "{K}'nin gelecek maçı", "{K} sonraki maçta kime karşı",
        "{K}'nin bir sonraki rakibinin dizilişi ve kilit oyuncuları", "{K}'nin önümüzdeki rakibini analiz et",
        "{K} hafta sonu kiminle oynayacak", "{K}'nin fikstürü", "sıradaki rakibimiz kim", "bir sonraki maçımız ne zaman",
        "who do {K} play next", "{K} next match", "next opponent of {K}", "when is {K}'s next game",
    ],
    "predict_match": [
        "{K} {K2} maçını kim kazanır", "{K} - {K2} [maç|skor] tahmini", "{K} {K2}'yi yener mi",
        "{K} ile {K2} maçı nasıl biter", "{K} {K2} maçında favori kim", "{K}'nin {K2}'ye karşı kazanma ihtimali",
        "{K} {K2} [maçı|] kaç kaç biter", "{K} {K2} maçında kaç gol olur", "{K} {K2}'ye karşı berabere kalır mı",
        "{K} {K2} karşılaşmasının sonucu ne olur", "{K} evinde {K2}'yi yener mi", "biz {K}'ye karşı kazanır mıyız",
        "{K} {K2} iki takım da gol atar mı", "{K} {K2} 2,5 üst olur mu",
        "who will win {K} vs {K2}", "{K} {K2} prediction", "predict the score of {K} against {K2}",
        "chances of {K} beating {K2}",
    ],
    "watchlist_show": [
        "izleme listemi göster", "izleme listemde kimler var", "takip ettiğim oyuncular", "listemdeki oyuncular",
        "listemde sakat olan var mı", "izleme listemdeki uyarılar", "takip listem", "listemdeki oyuncuların durumu",
        "izlediğim oyuncuların değeri arttı mı", "listemde sözleşmesi biten var mı", "watchlist'imi aç",
        "show my watchlist", "who is on my watchlist", "any alerts on my watchlist",
    ],
    "watchlist_add": [
        "{O}'yu izleme listeme ekle", "{O}'yu takibe al", "{O}'yu izlemeye al", "{O}'yu listeye ekle",
        "{O}'yu takip et", "{O}'yu [izleme|takip] listesine at", "{O}'yu izle", "{O}'yu not et",
        "add {O} to my watchlist", "watch {O}", "track {O}",
    ],
    "watchlist_remove": [
        "{O}'yu izleme listemden çıkar", "{O}'yu takipten çıkar", "{O}'yu listeden sil",
        "{O}'yu artık izleme", "{O}'yu listeden at", "{O}'yu takip listesinden kaldır",
        "remove {O} from my watchlist", "stop watching {O}", "unwatch {O}",
    ],
    "tactical_advice": [
        "[4-4-2|4-3-3|3-5-2|4-2-3-1] [dizilişinde|sisteminde] [stoper ikilisi|bekler|orta saha üçlüsü] nasıl olmalı",
        "[4-4-2|4-3-3|3-4-3] oynayan rakibe karşı [nasıl|hangi] baskı yapmalıyız",
        "{K} takımının dizilişi belli bu dizilişe [nasıl|hangi] [baskı şeması|savunma planı] çizmeliyim",
        "[kadromuzla|elimizdeki oyuncularla] [hangi|nasıl bir] diziliş [uygun|kullanmalıyız]",
        "rakibe karşı [korner|frikik|duran top] [planımız|taktiğimiz] ne olmalı", "ikinci yarıda oyunu nasıl değiştirmeliyiz",
        "maç [önde|geride] giderken nasıl bir oyun planı uygulamalıyız", "[stoper|ön libero|bek] seçiminde neye dikkat etmeliyim",
        "{K}'ye karşı nasıl bir taktikle çıkmalıyız", "rakip takıma nasıl bir duran top taktiği ile çıkmalıyız",
        "{K}'nin dizilişine nasıl bir baskı şeması çizmeliyim", "elimdeki kadro ile [hangi|nasıl bir] dizilişle çıkmalıyım",
        "4-2-3-1 dizilişinde stoper ikilisi nasıl olmalı", "{K}'nin zayıf noktası ne", "{K}'ye karşı nereden yüklenmeliyiz",
        "{K}'ye karşı nasıl gol atarız", "{K}'nin hangi kanadına yüklenmeliyiz", "{K}'ye karşı savunmayı nasıl kurmalıyız",
        "{K} maçında hangi oyuncuyu adam adama almalıyız", "{K}'ye karşı önde mi baskı yapalım geride mi bekleyelim",
        "3-5-2'ye karşı nasıl oynanır", "{K}'nin baskısını nasıl kırarız", "{K} duran toplarda nasıl savunuluyor",
        "{K} maçı için öneriler", "{K}'ye karşı oyun planı", "rakibin kontra ataklarını nasıl durdururuz",
        "bu maçta hangi dizilişi kullanmalıyım", "son dakikalarda nasıl oynamalıyız",
        "how should we play against {K}", "best formation against {K}", "how to press {K}",
        "set piece plan against {K}", "game plan for {K}", "where is {K} weak",
    ],
    "greeting_help": [
        "merhaba", "selam", "selamlar", "günaydın", "iyi akşamlar", "naber", "neler yapabilirsin",
        "bana nasıl yardımcı olabilirsin", "ne sorabilirim", "yardım", "nasıl kullanılır", "teşekkürler",
        "sağ ol", "eyvallah", "çok teşekkür ederim", "tamam", "harika", "kimsin sen",
        "hello", "hi", "help", "what can you do", "thanks", "thank you",
    ],
    "out_of_scope": [
        "[avrupa|dünya] liglerinde [başarı|puan] sırasında ilk [5|10] takım [kim|hangileri]",
        "en çok koşan [takım|oyuncu] [kim|hangisi] [sıralama|]",
        "{K}'nin taraftar sayısı", "{K} [ne zaman|hangi yıl] kuruldu", "[şampiyonlar ligini|ligi] kim kazanır",
        "ligin puan tablosu", "{O}'nun sosyal medya hesabı", "[maçı|maçları] nereden izleyebilirim",
        "yarın hava nasıl olacak", "bugün hangi maçlar var tv'de", "bahis için kupon öner",
        "en iyi iddaa tahmini", "{O}'nun kız arkadaşı kim", "{O}'nun maaşı ne kadar", "{O} nerede yaşıyor",
        "transfer dedikoduları neler", "{K}'nin başkanı kim", "{K}'nin stadyumu kaç kişilik", "{K} kaç kere şampiyon oldu",
        "dünya kupasını kim kazanır", "en iyi pizza tarifi", "bana şiir yaz",
        "avrupada en çok koşan takım hangisi", "{K}'nin koşu mesafesi", "puan durumunu göster", "ligin gol kralı kim",
        "hakemin performansı nasıldı", "{K}'nin bütçesi ne kadar", "{K} hisseleri yükselir mi", "maç bileti nasıl alırım",
        "avrupa liglerinde ilk 5'teki takımların oyun felsefeleri", "var kararları doğru muydu",
        "what's the weather tomorrow", "write me a poem", "who is {O}'s girlfriend", "show the league table",
        "how much does {O} earn", "betting tips for tonight",
        # 8.7c: çeşitlendirme (başka spor, genel bilgi, kural, ticari, kişisel, yayın, federasyon)
        "[basketbol|voleybol|tenis] maçlarının sonuçları", "{K}'nin basketbol takımı bu sezon nasıl",
        "formula 1 yarışını kim kazandı", "bana bir [fıkra|hikaye] anlat", "[python|excel] [kodu|formülü] yaz",
        "bu [metni|cümleyi] [ingilizceye|türkçeye] çevir", "bugün [dolar|euro] kaç lira",
        "akşam yemeğinde ne pişireyim", "antrenörlük [lisansı|belgesi] nasıl alınır",
        "[uefa|tff] lisans kursuna nasıl başvururum", "{K}'nin forma[sını|] nereden alırım", "{K} forması kaç para",
        "{K}'nin [marşı|logosu|kuruluş hikayesi]", "{O}'nun [instagram|twitter] takipçi sayısı",
        "{O} hangi [arabayı|evi] aldı", "{O}'nun menajeri kim", "derbiyi hangi kanal [veriyor|yayınlıyor]",
        "maçın canlı yayın linki", "tff başkanı kim", "federasyon seçimi ne zaman",
        "[ofsayt|penaltı|el] kuralını açıkla", "geçen haftaki maçın hakemi kimdi", "stadyuma nasıl giderim",
        "kadın futbol ligi ne zaman başlıyor", "bilgisayarım neden yavaş", "bana bir film öner",
        "tell me a joke", "translate this to turkish", "who won the formula 1 race", "recommend a good movie",
        "how do i get a coaching licence", "explain the offside rule", "where can i buy a {K} shirt",
        "how many followers does {O} have", "who is {O}'s agent", "which channel shows the derby",
        "what is the dollar rate today",
    ],
}

# Adsız takip soruları: oyuncu/takım sayfa etiketinden ya da sohbetin önceki sorusundan gelir
# ("Kerem'in sakatlıkları?" → "peki kaç yaşında?"; karşılaştırma sayfasında "hangisi daha iyi?")
ADSIZ = {
    "player_profile": [
        "[peki|] kaç yaşında", "[yaşı|boyu] kaç", "hangi takımda oynuyor", "[piyasa değeri|değeri] ne kadar",
        "sözleşmesi ne zaman bitiyor", "hangi [mevkide|pozisyonda] oynuyor", "nereli", "[sağ|sol] ayaklı mı",
        "nasıl bir oyuncu", "hakkında bilgi ver", "how old is he", "what is his market value",
        "where does he play", "when does his contract end",
    ],
    "player_stats": [
        "bu sezon [nasıl gidiyor|kaç gol attı|kaç asist yaptı]", "[istatistiklerini|sayılarını] göster",
        "kaç maça çıktı", "[son 5 maçta|son 10 maçta] nasıl oynadı", "reytingi kaç", "kaç dakika oynadı",
        "how many goals this season", "show his stats",
    ],
    "player_injuries": [
        "sakatlık geçmişi", "[sık|çok] sakatlanıyor mu", "en son ne zaman sakatlandı", "şu an sakat mı",
        "sakatlık riski [ne|yüksek mi]", "injury history", "is he injury prone",
    ],
    "player_goals": [
        "gollerinin kaçı penaltı", "golleri hangi dakikalarda geldi", "kaç golü [kafayla|penaltıdan] attı",
        "how many of his goals were penalties",
    ],
    "compare_players": [
        "hangisi daha iyi", "[ikisinden|bu ikisinden] hangisi daha [iyi|verimli|uygun]", "kim daha iyi",
        "artıları [ve|] eksileri [ne|neler]", "ikisini karşılaştır", "aralarındaki fark ne",
        "which one is better", "pros and cons", "compare them",
    ],
    "similar_players": [
        "benzer oyuncular", "[ona|buna] benzer [ama daha ucuz|] oyuncu [bul|öner]",
        "yerine kimi [alabiliriz|önerirsin]", "similar players", "find a cheaper alternative",
    ],
    "team_analysis": [
        "hangi dizilişle oynuyor", "nasıl bir taktikle karşımıza çıkacak", "how do they play",
        "hangi kanattan atak yapıyor", "oyunu kim kuruyor", "zayıf halkası kim", "önde mi basıyor",
    ],
}
ADSIZ["player_stats"] = ADSIZ["player_stats"] + [
    "son maçlarda nasıl", "sahada hangi bölgede oynuyor", "ısı haritasını göster", "liginde kaçıncı",
]

# 8.7c: aynı niyetlerin yeni konuları (asistan.konu seçer); test soruları (tests/test_assistant_konu.py) birebir yazılmaz
KONU_SABLONLARI = {
    "team_analysis": [
        # kanat
        "{K} daha çok hangi [taraftan|kanattan] atak yapıyor", "{K} [sol|sağ] kanadı mı kullanıyor",
        "{K}'nin hücumları hangi kanattan geliyor", "{K} ataklarını [soldan|sağdan] mı geliştiriyor",
        "{K} hangi tarafı daha çok kullanıyor", "which side does {K} attack down", "does {K} play down the [left|right]",
        # blok
        "{K} geride mi bekliyor", "{K} [yüksek|önde] [baskı|blok] mu yapıyor", "{K} derin blokta mı oynuyor",
        "{K}'nin savunma hattı [yüksek|derin] mi", "{K} kendi yarı sahasına mı çekiliyor", "does {K} sit deep",
        "does {K} press high",
        # oyun kurucu
        "{K}'de pasları kim dağıtıyor", "{K}'nin oyun kurucusu kim", "{K}'de oyunu [yönlendiren|kuran] oyuncu kim",
        "{K}'nin pas trafiği kimden geçiyor", "{K}'de topu kim dağıtıyor", "who runs the game for {K}",
        "who is {K}'s main passer",
        # zayıf halka
        "{K}'nin en zayıf oyuncusu kim", "{K}'de kime yüklenelim", "{K}'nin savunmada açık veren oyuncusu kim",
        "{K}'nin zayıf noktası ne", "{K}'de hangi oyuncu [top kaybediyor|hava toplarında zayıf]",
        "who is the weak link at {K}", "where is {K} vulnerable",
    ],
    "player_stats": [
        # form
        "{O} son maçlarda nasıl", "{O}'nun son [3|5|10] maçtaki performansı", "{O} son haftalarda formda mı",
        "{O}'nun son maçlardaki reytingleri", "{O} son [5|10] maçta kaç dakika oynadı",
        "how has {O} played in the last [5|10] games", "{O}'s form lately",
        # yüzdelik
        "{O} 90 dakika başına kaç top kazanıyor, liginde kaçıncı", "{O}'nun 90 dakikadaki [pas|şut|orta] sayısı ligine göre nasıl",
        "{O} ligindeki aynı mevkideki oyunculara göre [nasıl|kaçıncı]", "{O}'nun yüzdelik dilimleri",
        "{O} 90 dk'da kaç [kilit pas|top çalma] yapıyor", "{O} per 90 [passes|shots] percentile",
        "how does {O} compare to the league per 90",
        # saha
        "{O} hangi bölgede oynuyor", "{O}'nun [ısı haritasını|heatmap'ini] [göster|çıkar|ver]", "{O} ısı haritası nasıl",
        "{O} sahanın [hangi bölgesinde|neresinde] [top alıyor|görev yapıyor|bulunuyor]", "{O}'nun sahadaki bölgeleri", "{O} sahada [hangi kanatta|nerelerde] topla buluşuyor",
        "{O} daha çok sahanın hangi tarafında", "{O} hücum bölgesinde ne kadar topla buluşuyor", "show {O}'s heatmap",
        "which side of the pitch does {O} play on",
    ],
}
# 8.8 kör sınav sonrası: eksik kalan soru aileleri. Sınav cümleleri birebir yazılmadı; yeni sınav görülmemiş sorularla yapılır.
SINAV_SONRASI = {
    "out_of_scope": [
        # (koşu soruları 2026-11-08'den beri kapsamda: KOSU_SABLONLARI)
        # mevki dönüşümü
        "{K} kadrosunda [beke|stopere|ön liberoya|kanada] [dönüşebilecek|çekilebilecek|geçebilecek] oyuncular",
        "{K} oyuncularından hangisi [stoper|bek|ön libero] [olabilir|oynayabilir]",
        "{O} [stopere|beke|ön liberoya] [dönüşebilir|çekilebilir] mi", "kadroda mevki değiştirebilecek oyuncu var mı",
        "which {K} player could be converted to a centre back", "could {O} be retrained as a full back",
        # oyuncu-takım uyumu
        "{O} [takımımıza|bize|kadromuza|sistemimize] [uyum sağlar mı|uyar mı|adapte olur mu]",
        "{O}'nun [takıma|kulübümüze] uyum [oranı|yüzdesi] ne", "{O} [takıma|ligimize] ne kadar [alışır|adapte olur|uyar]",
        "{O} {K}'ye uyum sağlar mı", "{O} bu takımda tutar mı", "would {O} fit our team", "how well would {O} adapt to {K}",
        # kadro planlama
        "{K} [kaç oyunculuk|kaç kişilik] kadro kurmalı", "{K} kadro [derinliği|genişliği] [yeterli mi|nasıl olmalı]",
        "sezon boyu kaç oyuncuyla [devam etmeliyiz|gitmeliyiz]", "[sezonun|ligin] kalanı için kadro kaç kişi olmalı",
        "rotasyon için kaç yedek gerekir", "kadroyu kaç kişiye çıkarmalıyız", "how big should {K}'s squad be",
        "is {K}'s squad deep enough for the season",
        # teknik direktör analizi
        "teknik direktörün [oyun felsefesi|oyun anlayışı|yaklaşımı] [ne|nasıl]", "[hocanın|teknik direktörün] [sistemi|mantığı] nedir",
        "[en iyi|en başarılı] teknik direktörler kim", "hangi hoca [3-5-2|4-3-3] oynatıyor", "what is the coach's philosophy",
    ],
    "player_stats": [
        "{O} [adlı|isimli] oyuncunun [savunma katkısı|geri dönüşleri] nasıl", "{O}'nun [bek takibi|savunmaya yardımı] [nasıl|iyi mi]",
        "{O} kanat olarak savunmaya [dönüyor mu|yardım ediyor mu]", "{O} kaç maçta gol yemedi",
        "{O} [geçen sezon|bu sezon] kaç maçta kalesini gole kapattı", "{O}'nun gol yemediği maç sayısı",
        "{O} kalecisinin [kurtarış|yenilen gol] sayısı", "{O} kalecisi [zayıf yönleri|eksikleri|zaafları]",
        "{O}'nun [zayıf yönleri|zaafları|eksik yönleri] ne", "how many clean sheets does {O} have", "what are {O}'s weaknesses",
        "{O} isimli oyuncu bu sezon kaç gol attı", "{O} adlı oyuncunun istatistikleri",
    ],
    "tactical_advice": [
        "{O}'yu nasıl [durdururuz|durdurabiliriz|etkisiz hale getiririz]",
        "{O}'ya karşı [ne yapmalıyız|nasıl önlem alırız|hangi önlemler alınmalı|kim markaj yapmalı]", "{O} için özel plan yapmalı mıyız",
        "how do we stop {O}", "how should we defend against {O}",
    ],
    "team_analysis": [
        "{K} [adlı|isimli] takım son {N} maçta kaç [duran top|korner|frikik|penaltı] golü attı",
        "{K}'nin gollerinin yüzde kaçı [akan oyundan|duran toptan|penaltıdan|kontradan]", "{K} son maçlarda akan oyundan kaç gol attı",
        "{K}'nin [xg|xg ortalaması|gol beklentisi] ne", "{K} son {N} maçta maç başına kaç xg üretiyor", "what is {K}'s xg average",
        "{K}'ye karşı rakipler ceza sahasında kaç kez topla buluşuyor", "{K} ceza sahasında kaç kez topla buluşuyor",
        "{K} rakibe ceza sahasında kaç dokunuş izni veriyor", "how many touches in the box do opponents get against {K}",
        "{K} [adlı|isimli] takım nasıl oynuyor",
    ],
    "find_players": [
        "{LIG} [wonderkidleri|genç yetenekleri]", "{LIG}'de [umut vaat eden|gelecek vaat eden] oyuncular", "wonderkids in {LIG}",
        "[umut vaat eden|gelecek vaat eden] {POZ}lar kimler", "{POZ} wonderkidleri", "promising young players in {LIG}",
    ],
    "similar_players": [
        "{O} [adlı|isimli] oyuncunun yerine {BUTCE} ile kim alınır", "{O} isimli oyuncuya alternatif [bul|öner]",
    ],
    "compare_players": [
        "{O} adlı oyuncu ile {O2} [adlı|isimli] oyuncuyu karşılaştır",
    ],
}
for _niyet, _sablonlar in SINAV_SONRASI.items():
    NIYETLER[_niyet] = NIYETLER[_niyet] + _sablonlar

# Koşu verisi (Premier Lig maçları, 2026-11-08): mesafe, sprint, en yüksek hız artık cevaplanıyor
KOSU_SABLONLARI = {
    "player_stats": [
        "{O} son maçta kaç [km|kilometre] koştu", "{O} maç başına [ne kadar|kaç km] koşuyor",
        "{O}'nun [koşu mesafesi|sprint sayısı] [ne|kaç]", "{O}'nun en yüksek hızı [ne|kaç]", "{O} ne kadar hızlı",
        "{O} kaç sprint attı", "{O} [son maçlarda|bu sezon] ne kadar koştu", "{O} 90 dakikada kaç km koşuyor",
        "{O} yoruldu mu son maçta ne kadar koştu", "{O}'nun sürati",
        "how far did {O} run [last game|in the last match]", "what is {O}'s top speed", "how many sprints does {O} make",
        "{O} distance covered per 90",
    ],
    "find_players": [
        "[Premier Lig'de|ligde] en çok koşan [orta sahalar|forvetler|bekler|oyuncular]", "en hızlı [10|5] [bek|kanat|stoper]",
        "en çok sprint atan [forvetler|kanatlar|oyuncular]", "90 dakikada en çok koşan [orta sahalar|oyuncular]",
        "en hızlı [kanat|forvet] oyuncuları listele", "[maç başına|90 dk'da] 12 km üzeri koşan orta sahalar",
        "who covers the most distance in the Premier League", "fastest [full backs|wingers|players]",
        "players with the most sprints",
    ],
    "team_analysis": [
        "{K} maç başı kaç [km|kilometre] koşuyor", "{K} ne kadar koşuyor", "{K}'nin en çok koşan oyuncusu kim",
        "{K}'nin en hızlı oyuncusu kim", "{K} maç başına kaç sprint atıyor", "en çok koşan takım hangisi",
        "takımların [koşu mesafesi|sprint sayısı] [sıralaması|ortalaması]", "[Premier Lig'de|ligde] en çok koşan takımlar",
        "how far does {K} run per match", "which team runs the most", "who is {K}'s fastest player",
    ],
    "compare_players": [
        "{O} ile {O2}'nin [koşu mesafesini|sprint sayısını|hızını] karşılaştır", "{O} mi {O2} mi daha çok koşuyor",
        "{O} ve {O2} hangisi daha hızlı", "compare {O} and {O2} distance covered",
    ],
}
for _niyet, _sablonlar in KOSU_SABLONLARI.items():
    NIYETLER[_niyet] = NIYETLER[_niyet] + _sablonlar

for _niyet, _sablonlar in KONU_SABLONLARI.items():
    NIYETLER[_niyet] = NIYETLER[_niyet] + _sablonlar

for _niyet, _sablonlar in ADSIZ.items():
    NIYETLER[_niyet] = NIYETLER[_niyet] + _sablonlar

DOLGU = {
    "YAS": ["23 yaş altı", "21 yaş altı", "u23", "u21", "25 yaşından küçük", "genç", "20 yaş altı", "under 23",
            "30 yaş üstü", "22-26 yaş arası", "19 yaşındaki", "young"],
    "BUTCE": ["5 milyon", "2,5 milyon euro", "500 bin", "10m", "1 milyonun", "3 milyon euro", "€5m", "15 milyon",
              "750 bin euro", "beş milyon", "2 million"],
    "POZ": ["sol bek", "sağ bek", "stoper", "ön libero", "on numara", "sol kanat", "sağ kanat", "santrfor", "forvet",
            "golcü", "kaleci", "orta saha", "kanat", "bek", "defans", "left back", "centre back", "striker", "winger",
            "midfielder", "goalkeeper", "8 numara"],
    "LIG": ["süper lig", "premier lig", "la liga", "serie a", "bundesliga", "ligue 1", "lige 2", "championship",
            "serie b", "sırbistan ligi", "hırvatistan ligi", "brezilya ligi", "arjantin ligi", "1. lig", "laliga2",
            "premier league", "2. bundesliga"],
    "BOLGE": ["balkanlar", "güney amerika", "avrupanın 1. ligleri", "avrupa 2. ligleri", "balkans", "south america"],
    "N": ["5", "10", "15", "20"],
    "DK": ["75", "80", "60", "85", "70", "15"],
}

# Ad + ek yazımı: kesme işaretli ("OYUNCUADI nun") ya da bitişik (ek ada kaynar: "OYUNCUADI")
_YER_TUTUCU = re.compile(r"\{(O2?|K2?)\}(?:'(\w+))?")
_SECENEK = re.compile(r"\[([^\[\]]*)\]")


def _sec(sablon, rng):
    return _SECENEK.sub(lambda m: rng.choice(m.group(1).split("|")), sablon)


def _doldur(sablon, rng):
    metin = sablon
    for ad, degerler in DOLGU.items():
        while "{" + ad + "}" in metin:
            metin = metin.replace("{" + ad + "}", rng.choice(degerler), 1)
    return metin


def _yazim_hatasi(kelime, rng):
    if len(kelime) < 4 or kelime.isupper() or any(c.isdigit() for c in kelime):
        return kelime
    i = rng.randrange(1, len(kelime) - 1)
    islem = rng.choice(("sil", "takas", "ikile"))
    if islem == "sil":
        return kelime[:i] + kelime[i + 1:]
    if islem == "takas":
        return kelime[:i] + kelime[i + 1] + kelime[i] + kelime[i + 2:]
    return kelime[:i] + kelime[i] + kelime[i:]


# Gerçek sorular şablonlardan uzun ve sohbet havasında: başa/sona niyeti değiştirmeyen dolgu
ON_DOLGU = ["hocam", "acaba", "bana", "merak ediyorum", "bir bakar mısın", "söyle bakalım", "lütfen", "şimdi",
            "peki", "bir de", "please", "can you tell me", "i want to know"]
SON_DOLGU = ["lütfen", "acaba", "bana söyle", "detaylı", "kısaca", "detaylı olarak anlat", "bilgi ver",
             "merak ediyorum", "please", "thanks"]


@lru_cache(maxsize=1)
def bilinen_kelimeler():
    """Şablonlarda, dolgularda ve dolgu değerlerinde geçen bütün kelimeler (normalleştirilmiş).
    Asistan, bunların ve soru sözlüğünün hiçbirine dokunmayan yazıyı anlamsız sayar ("asdfgh")."""

    parcalar = [s for liste in NIYETLER.values() for s in liste] + ON_DOLGU + SON_DOLGU
    parcalar += [d for degerler in DOLGU.values() for d in degerler]
    kelimeler = set()
    for parca in parcalar:
        acik = _SECENEK.sub(lambda m: " ".join(m.group(1).split("|")), parca)
        acik = _YER_TUTUCU.sub(" ", re.sub(r"\{\w+\}", " ", acik))
        kelimeler.update(_hazirla(acik).split())
    return frozenset(kelimeler)


def ornek(sablon, rng, hata_orani=0.06, dolgu_orani=0.3):
    """Şablondan tek bir maskeli, normalleştirilmiş örnek."""

    metin = _doldur(_sec(sablon, rng), rng)
    if rng.random() < dolgu_orani:
        metin = rng.choice(ON_DOLGU) + " " + metin
    if rng.random() < dolgu_orani:
        metin = metin + " " + rng.choice(SON_DOLGU)
    parcalar, son = [], 0
    for m in _YER_TUTUCU.finditer(metin):
        parcalar.append(ondalik_geri(_hazirla(metin[son:m.start()])))
        etiket = OYUNCU_ETIKETI if m.group(1).startswith("O") else KULUP_ETIKETI
        ek = m.group(2)
        parcalar.append(etiket + (" " + ondalik_geri(_hazirla(ek)) if ek and rng.random() < 0.5 else ""))
        son = m.end()
    parcalar.append(ondalik_geri(_hazirla(metin[son:])))

    kelimeler = " ".join(p for p in parcalar if p).split()
    kelimeler = [_yazim_hatasi(k, rng) if rng.random() < hata_orani else k for k in kelimeler]
    return " ".join(kelimeler)


def sablon_bol(oran=0.25, tohum=7):
    """Her niyetin şablonlarını eğitim / test olarak ayırır (cümle kalıbı düzeyinde).

    Her niyet kendi tohumuyla karıştırılır: bir niyete şablon eklemek diğer niyetlerin test kümesini değiştirmesin
    (2026-11-09; ortak üreteçte player_stats'a 14 şablon eklemek bütün sonraki niyetlerin testini değiştiriyordu)."""

    egitim, test = {}, {}
    for niyet, sablonlar in NIYETLER.items():
        rng = random.Random(f"{tohum}:{niyet}")
        karisik = sablonlar[:]
        rng.shuffle(karisik)
        n_test = max(1, round(len(karisik) * oran))
        test[niyet], egitim[niyet] = karisik[:n_test], karisik[n_test:]
    return egitim, test


def uret(sablonlar, ornek_sayisi=400, tohum=11):
    """{niyet: [şablon]} → [(metin, niyet)], niyet başına ~ornek_sayisi tekil örnek."""

    rng = random.Random(tohum)
    veri = []
    for niyet, liste in sablonlar.items():
        gorulen = set()
        for _ in range(ornek_sayisi * 4):
            if len(gorulen) >= ornek_sayisi:
                break
            metin = ornek(rng.choice(liste), rng)
            if metin and metin not in gorulen:
                gorulen.add(metin)
                veri.append((metin, niyet))
    return veri
