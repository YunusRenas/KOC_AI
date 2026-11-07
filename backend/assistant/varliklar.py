"""Sorudan varlık çıkarma: oyuncu/kulüp adları, yaş, bütçe, boy, pozisyon, lig, bölge, dönem.

Yaklaşım (dil modeli yok):
  1. Sayısal ve sözlüklü kalıplar düzenli ifadelerle bulunur ve metinden düşülür
     ("23 yaş altı", "2,5 milyon", "sol bek", "lige 2", "son 10 maç", "75. dakikadan sonra").
  2. Kalan kelimelerden kökü soru sözlüğünde olanlar elenir ("takıma" → takım, "atmış" → at).
  3. Geriye kalan kelimelerin 1-3 kelimelik bütün alt grupları kulüp ve oyuncu olarak denenir;
     çakışmayan en uzun ve en iyi eşleşmeler seçilir ("kerem aktürkoğlunun asensioya" →
     Kerem Aktürkoğlu + Asensio). Önce kulüpler çözülür, oyunculara bağlam olurlar
     ("fenerde oynayan irfancan" → Fenerbahçe'deki İrfan Can).
Bulunan adlar maskelenir (OYUNCUADI / KULUPADI): niyet modeli isimleri değil soru kalıbını öğrenir.
Etiketler gerçek kelimelere benzemez ki "oyuncuları sırala"daki 'oyuncu' ile karışmasın.
"""

import re
from dataclasses import dataclass, field
from datetime import date

from rapidfuzz import fuzz

from assistant.cozumle import TAKMA_AD, hoca_bul, kulup_bul, normalize, oyuncu_bul, tam_ad_konumlari


# ---------------- sözlükler ----------------

# "kanat" santrforu, "bek" stoperi kapsamaz: grup yerine iki taraf da açıkça yazılır
BEKLER, KANATLAR = ("Left-Back", "Right-Back"), ("Left Winger", "Right Winger")

POZISYON = {
    # ifade → (pozisyon grubu, Transfermarkt alt pozisyonu ya da alt pozisyonları)
    "kaleci": ("Goalkeeper", None), "goalkeeper": ("Goalkeeper", None), "keeper": ("Goalkeeper", None),
    "stoper": ("Defender", "Centre-Back"), "centre back": ("Defender", "Centre-Back"),
    "central defender": ("Defender", "Centre-Back"), "centre defender": ("Defender", "Centre-Back"),
    "center defender": ("Defender", "Centre-Back"),
    "center back": ("Defender", "Centre-Back"), "defans": ("Defender", None), "defender": ("Defender", None),
    "sol bek": ("Defender", "Left-Back"), "left back": ("Defender", "Left-Back"),
    "sag bek": ("Defender", "Right-Back"), "right back": ("Defender", "Right-Back"),
    "bek": ("Defender", BEKLER), "full back": ("Defender", BEKLER), "kanat bek": ("Defender", BEKLER), "wing back": ("Defender", BEKLER),
    "on libero": ("Midfield", "Defensive Midfield"), "defensive midfielder": ("Midfield", "Defensive Midfield"),
    "alti numara": ("Midfield", "Defensive Midfield"), "6 numara": ("Midfield", "Defensive Midfield"),
    "merkez orta saha": ("Midfield", "Central Midfield"), "sekiz numara": ("Midfield", "Central Midfield"),
    "8 numara": ("Midfield", "Central Midfield"), "central midfielder": ("Midfield", "Central Midfield"),
    "orta saha": ("Midfield", None), "midfielder": ("Midfield", None),
    "on numara": ("Midfield", "Attacking Midfield"), "10 numara": ("Midfield", "Attacking Midfield"),
    "attacking midfielder": ("Midfield", "Attacking Midfield"),
    "sol kanat": ("Attack", "Left Winger"), "left winger": ("Attack", "Left Winger"),
    "sag kanat": ("Attack", "Right Winger"), "right winger": ("Attack", "Right Winger"),
    "kanat": ("Attack", KANATLAR), "winger": ("Attack", KANATLAR),
    "santrfor": ("Attack", "Centre-Forward"), "santrafor": ("Attack", "Centre-Forward"), "forvet": ("Attack", "Centre-Forward"), "golcu": ("Attack", "Centre-Forward"),
    "dokuz numara": ("Attack", "Centre-Forward"), "9 numara": ("Attack", "Centre-Forward"),
    "striker": ("Attack", "Centre-Forward"), "centre forward": ("Attack", "Centre-Forward"),
    "hucumcu": ("Attack", None), "forward": ("Attack", None),
}

BOLGE = {
    "balkan": "balkans", "balkans": "balkans",
    "guney amerika": "south_america", "south america": "south_america",
    "avrupa 2 lig": "europe2", "avrupanin 2 lig": "europe2", "ikinci lig": "europe2",
    "top 5": "top5", "buyuk 5 lig": "top5", "avrupanin 1 lig": "top5", "avrupa 1 lig": "top5",
    "avrupanin buyuk lig": "top5", "big five": "top5", "top five": "top5",
}

LIG = {
    "super lig": "TUR1", "tff 1 lig": "TUR2", "turkiye 1 lig": "TUR2",
    "almanya 2": "GER2", "ispanya 2": "ESP2", "italya 2": "ITA2", "fransa 2": "FRA2", "ingiltere 2": "ENG2",
    "premier lig": "ENG1", "premier league": "ENG1", "ingiltere": "ENG1", "championship": "ENG2",
    "la liga": "ESP1", "laliga": "ESP1", "ispanya": "ESP1", "segunda": "ESP2", "laliga2": "ESP2",
    "serie a": "ITA1", "italya": "ITA1", "serie b": "ITA2",
    "2 bundesliga": "GER2", "bundesliga": "GER1", "almanya": "GER1",
    "ligue 1": "FRA1", "lig 1": "FRA1", "fransa": "FRA1", "ligue 2": "FRA2", "lige 2": "FRA2", "lig 2": "FRA2",
    "sirbistan": "SRB1", "hirvatistan": "CRO1", "romanya": "ROU1", "yunanistan": "GRE1", "bulgaristan": "BUL1",
    "bosna": "BIH1", "slovenya": "SVN1", "makedonya": "MKD1", "arnavutluk": "ALB1", "karadag": "MNE1", "kosova": "KOS1",
    "brezilya": "BRA1", "arjantin": "ARG1", "kolombiya": "COL1", "sili": "CHI1", "ekvador": "ECU1",
    "paraguay": "PAR1", "uruguay": "URU1",
}

# Takip etmediğimiz ligler: oyuncu listesi yerine bunu söylemek gerekir. Uyruk değil ("Hollandalı") yalnız lig/ülke.
_TAKIPSIZ_ULKE = {"portekiz": "Portekiz ligi", "belcika": "Belçika ligi", "iskocya": "İskoçya ligi", "avusturya": "Avusturya ligi",
                  "isvicre": "İsviçre ligi", "danimarka": "Danimarka ligi", "norvec": "Norveç ligi", "isvec": "İsveç ligi",
                  "polonya": "Polonya ligi", "cekya": "Çekya ligi", "rusya": "Rusya ligi", "ukrayna": "Ukrayna ligi",
                  "japonya": "Japonya ligi", "meksika": "Meksika ligi", "katar": "Katar ligi"}
TAKIPSIZ_LIG = [
    (r"\beredivisie\w*|\bhollanda(?!l[iu])\w*|\bnetherlands\b", "Eredivisie"),
    (r"\btff 2\b|\bturkiye 2 lig\w*", "TFF 2. Lig"), (r"\btff 3\b|\bturkiye 3 lig\w*", "TFF 3. Lig"), (r"\bbal lig\w*", "BAL Ligi"),
    (r"\bliga portugal\b|\bprimeira liga\b|\bportugal\b", "Portekiz ligi"), (r"\bjupiler\w*|\bbelgium\b", "Belçika ligi"),
    (r"\bmls\b|\bmajor league soccer\b|\babd lig\w*|\bamerika lig\w*", "MLS"),
    (r"\bsuudi\w*|\bsaudi\w*|\broshn\b", "Suudi Arabistan ligi"), (r"\bscotland\b|\bscottish\b", "İskoçya ligi"),
    *((rf"\b{ulke}(?!l[iu])\w*", ad) for ulke, ad in _TAKIPSIZ_ULKE.items()),
]

AYAK = {"sol ayak": "left", "solak": "left", "left foot": "left", "sag ayak": "right", "right foot": "right"}

KONU = {
    # sorunun neye odaklandığı (cevap şablonu bunu öne çıkarır); metinde kalır
    "kac yas": "age", "yas": "age", "how old": "age", "age": "age",
    "deger": "value", "kac para": "value", "fiyat": "value", "piyasa": "value", "value": "value",
    "sozlesme": "contract", "contract": "contract", "boy": "height", "height": "height", "ayak": "foot",
    "mevki": "position", "pozisyon": "position", "position": "position",
    "dizilis": "formation", "dizlis": "formation", "formation": "formation", "muhtemel": "probable_xi", "ilk 11": "probable_xi",
    "kadro": "probable_xi", "lineup": "probable_xi", "kilit": "key_players", "dikkat ceken": "key_players",
    "key player": "key_players", "dakika": "goal_timing", "periyot": "goal_timing", "minute": "goal_timing",
    "duran top": "goal_types", "set piece": "goal_types", "korner": "goal_types",
    "form": "form", "son mac": "form", "sakat": "unavailable", "cezali": "unavailable", "eksik": "unavailable",
    "hoca": "coach", "teknik direktor": "coach", "coach": "coach", "manager": "coach",
    "sut": "shots", "shot": "shots", "xg": "xg", "gol beklenti": "xg", "expected goal": "xg",
    "akan oyun": "goal_types", "open play": "goal_types",
}

# "ceza sahasında topla buluşma / dokunuş": ikisi birlikte geçmeli ("ceza sahası dışından şut" bu konu değil)
CEZA_SAHASI, TOPLA_BULUSMA = r"\bceza saha\w*|\bpenalty (?:box|area)|\bin the box\b", r"\bbulus\w*|\bdokunus\w*|\btouch\w*"

EV_DEPLASMAN = r"\bev(?:de|inde|imizde|lerinde)?\b|\bdeplasman\w*|\bhome\b|\baway\b"

_SOZCUK_SAYI = {"bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9,
                "on": 10, "yirmi": 20, "otuz": 30, "elli": 50, "yuz": 100}

# Soru ve futbol sözlüğü (kökler): bunlar ve çekimli hâlleri ad olamaz
SOZLUK = set("""
ve ile veya ya da de mi mu ne neler nedir nasil kac hangi kim nere neden icin gibi gore kadar daha en cok az
bu su o ben sen biz siz onlar bana sana bize benim senin bizim onun bunun kendi her hic tum butun diger baska
var yok ol olarak olan oldu olur sence acaba lutfen tamam evet hayir
ver goster soyle yap cikar sirala listele bul getir anlat analiz karsilastir kiyasla ekle sil izle takip bak
oyna oynat at ye kazan kaybet gel git al sat cik dus yorul baski ciz kullan dusun sec tut bilin bil cal kos
oyuncu futbolcu takim kulup rakip mac sezon sene yil hafta gun ay son sonraki gelecek bundan once onceki
gol asist istatistik bilgi hakkinda genel durum performans yas alti ustu buyuk kucuk genc yasli
deger ucuz pahali butce milyon bin euro para sozlesme bonservis serbest boy uzun kisa fiziksel guc guclu hiz
hizli teknik yetenek sakat sakatlik risk gecmis tane dakika dk periyot ilk ikinci ucuncu yari
dizilis dizlis taktik oyun felsefe plan sema duran top korner penalti penaltisiz vurus frikik
tahmin kazanir kaybeder berabere beraberlik galibiyet maglubiyet skor sonuc ihtimal olasilik sans favori puan
benzer benzeyen yer yerine alternatif oner oneri transfer lig avrupa dunya turk yabanci milli
pas sut isi harita pozisyon ortalama iyi kotu zayif arti eksi yon yuzde miktar oran verim verimli dikine
hat hatlar arasi delici cevre tarz rahat basari basarili basarisiz neden klasman ozellik saha alan savunma
hucum orta ceza kanat mevki kadro hoca teknik direktor ic dis ev deplasman forma numara lider sira siralama
liste listem not bit dol
adam adi adin adli isim isimli kisi belli care dolar dollar lira geri asagi yukari sol one kenar kale
sonra simdi herhalde sabah evi evinde don gec eder engel engelle incele kaldir kaydir karar kontra kurulus
lisans marke mars pazar sagla seviye sorun soyler stad stadi tempo takib vaat yuksel futbol dan den
ac back end will passer concede sanirim
karsi karsimiza karsimizda karsimizdaki karsisina karsisinda karsilas karsilasma
merhaba selam gunaydin aksam tesekkur sagol yardim yapabil yardimci
the a an of in on at for to and or is are was be who what which how many much best top player team club
match next last season goal assist stat statistic info about compare vs versus similar like instead cheap
budget million under over age old young injury risk history predict prediction win formation lineup
tactic press pressing set piece corner penalty free agent contract expiring show list find add remove
watchlist from with against their his her play playing me my our we you do does give tell
""".split())
SOZLUK |= {k for anahtar in KONU for k in anahtar.split()}
SOZLUK |= {"reyting", "reytingli", "reytingi", "rating", "rated", "highest", "lowest"}

# Yumuşak sözlük: soru kelimesi ama gerçek soyadı da olabilir ("en yüksek reytingli" ↔ İsmail Yüksek).
# Tek başına (ya da yalnız yumuşak kelimelerden oluşan grupta) ad sayılmaz; başka bir adın yanında adın parçası olur.
YUMUSAK = {"yuksek", "dusuk", "umut", "can", "sari", "saglam", "baskan", "yener", "adil", "derby"}

# Ekler (normalleştirilmiş, ASCII). Önce uzunlar. İsim çekim ekleri + sık fiil ekleri.
# Bir ada yalnız isim çekim eki gelir: "kademe" → Kade + "me" olmasın, "kadenin" → Kade + "nin" kalsın.
_AD_EKLERI = set("""
nin nun in un de da te ta den dan ten tan nde nda ndan nden ye ya yi yu e a i u yla yle la le
si su ler lar leri lari lerin larin deki daki ndeki ndaki teki taki
""".split())
_EKLER = sorted(_AD_EKLERI | set("""
mis mus mistir mustur iyor uyor yor acak ecek acagi ecegi digi dugu tigi tugu dik duk tik tuk
di du ti tu dir dur tir tur ma me mak mek meli mali abilir ebilir abiliriz ebiliriz ir ur ar er
an en yan yen ip up arak erek ince unca im um iz uz niz nuz sin sun lim
""".split()), key=len, reverse=True)

KISA_KOKLER = {"at", "ye", "al", "ol", "et"}
OYUNCU_ETIKETI, KULUP_ETIKETI = "OYUNCUADI", "KULUPADI"
TEK_KELIME_ESIK = 0.90      # tek kelimelik ad adayında daha sıkı: "atmis" → "Atış" (0,89) olmasın
EKLI_ESIK = 0.92            # ek soyulmuş tek kelime daha da sıkı: "kaleyi" → Kealey (0,91) olmasın, "osimenin" → Osimhen (0,92) kalsın
EKLI_EN_KISA = 4            # ek soyulunca 3 harfe inen kök ad değil: "geri" → "ger", "derin" → "der"
LIG_YAZIM_ESIK = 88         # "ispanaya" → ispanya (93); "ispanyol" (80), "fransız" (77) lig değil
GENC_YETENEK_YAS = 21
GENC_YAS = 23               # "genç stoper": yaş açıkça söylenmediyse üst sınır
GENC_YETENEK = (r"\b(?:wonderkid\w*|(?:umut|gelecek) vaat\w*(?: eden\w*)?|genc yetenek\w*|yetenekli genc\w*"
                r"|young talent\w*|promising\w*)")


@dataclass
class Varliklar:
    players: list = field(default_factory=list)          # [{id, name, club, query, assumed}]
    clubs: list = field(default_factory=list)            # [{id, name, query}]
    problems: list = field(default_factory=list)         # [{entity, query, reason, candidates}]
    filters: dict = field(default_factory=dict)          # find_players girdisi
    aspects: list = field(default_factory=list)
    last_n: int | None = None
    minute_from: int | None = None
    masked: str = ""
    kalan: str = ""                                      # ad ve filtre kelimeleri çıkınca kalan metin: anlaşılmayan istek burada
    formation_text: str | None = None                    # "4-2-3-1" (taktik bilgi kartı için)
    tactic_topic: str | None = None                      # taktik motoru kategorisi: duran_top, baski, …
    lineup_request: bool = False                         # "elimdeki kadroyla hangi dizilişle çıkmalıyım"
    coaches: list = field(default_factory=list)          # sorudaki teknik direktörler (oyuncu sanılmasın)
    takipsiz_lig: str | None = None                      # soruda geçen, takip etmediğimiz lig ("Eredivisie")
    duran_top_savunma: bool = False                      # "rakibin kornerini nasıl engelleriz": hücum önerisi verilmez


def _sayi(metin):
    try:
        return float(metin.replace("d", "."))
    except ValueError:
        return _SOZCUK_SAYI.get(metin)


def _sezon_sonu(bugun=None):
    """Bir sonraki 30 Haziran: "bonservissiz" = sözleşmesi bu yaz bitecek oyuncu."""

    bugun = bugun or date.today()
    return date(bugun.year if bugun.month < 7 else bugun.year + 1, 6, 30)


def ondalik_geri(metin):
    """_hazirla'nın korumaya aldığı ondalığı geri çevirir: "2d5" → "2.5"."""

    return re.sub(r"(\d)d(\d)", r"\1.\2", metin)


def _kaldir(metin, bas, son):
    """Bulunan ifadeyi aynı uzunlukta '_' ile örter: kelime konumları ve sayısı değişmez."""

    return metin[:bas] + re.sub(r"\S", "_", metin[bas:son]) + metin[son:]


def _hazirla(metin):
    """Normalleştirir; ondalık ayırıcı 'd' ile korunur ("2,5 milyon" → "2d5 milyon", "1.85" → "1d85")."""

    return normalize(re.sub(r"(\d)[.,](\d)", r"\1d\2", metin or ""))


# Taktik soruları (8.4): konu → taktik motoru kategorisi (kural dosyası adı). Sıra önemli.
TAKTIK_KONU = [
    (r"duran top|korner|frikik|serbest vurus|set piece|corner|free kick", "duran_top"),
    (r"son dakika|son bolum|son 15|mac sonu|late on|closing stages|last minutes", "son_dakikalar"),
    (r"baski|pres\w*|press\w*", "baski"),
    (r"savunma\w*|defans\w*|defen[cs]e|defend\w*", "savunma"),
    (r"hucum\w*|atak\b|attack\w*", "hucum"),
]
DURAN_TOP_SAVUNMA = (r"\b(?:savun\w*|engelle\w*|onle\w*|defend\w*|defen[cs]e|markaj\w*|marking|stop(?:ping)?|prevent\w*)\b"
                     r"|\brakib(?:in|imizin) (?:korner|duran top|frikik|serbest vurus)"
                     r"|\b(?:their|opponent\w*) (?:corner|set piece|free kick)")
KADRO_ISTEGI = r"\b(mevcut kadro\w*|kadrodaki\w*|elimdeki kadro\w*|elimizdeki kadro\w*|kadrom\w*|kadromuz\w*|hangi dizilis\w*|which formation|my squad|our squad)\b"


def _taktik(norm, v):
    # Diziliş: normalleştirme tireyi boşluğa çevirir ("4 2 3 1"); saha oyuncularının toplamı 10 olmalı
    for m in re.finditer(r"\b([2-5]) ([1-6]) ([1-5])(?: ([1-4]))?(?![0-9])", norm):
        rakamlar = [int(g) for g in m.groups() if g]
        if sum(rakamlar) == 10:
            v.formation_text = "-".join(map(str, rakamlar))
            norm = _kaldir(norm, *m.span())
            break
    for desen, konu in TAKTIK_KONU:
        if re.search(rf"\b(?:{desen})", norm):
            v.tactic_topic = konu
            v.duran_top_savunma = konu == "duran_top" and re.search(DURAN_TOP_SAVUNMA, norm) is not None
            break
    # "my squad" gibi ifadeler oyuncu adı sanılmasın: metinden çıkarılır
    for m in re.finditer(KADRO_ISTEGI, norm):
        v.lineup_request = True
        norm = _kaldir(norm, *m.span())
    return norm


def kurallar(norm, v, bugun=None):
    """Düzenli ifadelerle sayısal/sözlüklü varlıklar. Bulunanlar metinden boşlukla silinir."""

    sayi = r"(\d+(?:d\d+)?)"

    # Yaş: "21-25 yaş", "23 yaş altı", "25 yaşından küçük", "30 yaş üstü", "u21", "under 23"
    for m in re.finditer(r"\b(\d{2})\s*(?:ile)?\s+(\d{2})\s*yas\w*", norm):
        v.filters["age_min"], v.filters["age_max"] = int(m.group(1)), int(m.group(2))
        norm = _kaldir(norm, *m.span())
    for m in re.finditer(r"\b(\d{2})\s*yas\w*\s*(ve alti|alti\w*|kucuk|asagi\w*)", norm):
        v.filters["age_max"] = int(m.group(1)) - (0 if m.group(2) == "ve alti" else 1)
        norm = _kaldir(norm, *m.span())
    for m in re.finditer(r"\b(\d{2})\s*yas\w*\s*(ustu\w*|buyuk|yukari\w*)", norm):
        v.filters["age_min"] = int(m.group(1)) + 1
        norm = _kaldir(norm, *m.span())
    for m in re.finditer(r"\b(?:u|under)\s?(\d{2})\b", norm):
        v.filters["age_max"] = int(m.group(1)) - 1
        norm = _kaldir(norm, *m.span())

    # Bütçe: "5 milyon", "2,5 mn", "500 bin", "beş milyon", "10m", "€5m"
    for m in re.finditer(rf"\b{sayi}\s*(milyon|million|mn|m|bin|k)\b(?:\s*euro)?|\b([a-z]+)\s+(milyon|bin)\b", norm):
        deger = _sayi(m.group(1) or m.group(3))
        if deger is None:
            continue
        carpan = 1_000 if (m.group(2) or m.group(4)) in ("bin", "k") else 1_000_000
        v.filters["max_value"] = int(deger * carpan)
        norm = _kaldir(norm, *m.span())

    # Boy: "1.85", "1,90 üstü", "185 cm", "uzun boylu"
    for m in re.finditer(r"\b1d(\d{2})\b(?:\s*(?:m|metre))?|\b(1\d{2})\s*cm\b", norm):
        v.filters["min_height_cm"] = 100 + int(m.group(1)) if m.group(1) else int(m.group(2))
        norm = _kaldir(norm, *m.span())
    for m in re.finditer(r"\bboy\w*\s+(1\d{2})\b|\b(1[5-9]\d|20\d|21\d)\s*(?:cm\s*)?(?:ve\s+)?(?:ustu\w*|uzeri\w*)\b", norm):
        v.filters["min_height_cm"] = int(m.group(1) or m.group(2))
        norm = _kaldir(norm, *m.span())
    if re.search(r"\buzun boylu|\btall\b|fiziksel olarak guclu|fiziksel guc|physically strong", norm):
        v.filters.setdefault("min_height_cm", 185)

    # Genç yetenek ("wonderkid", "umut vaat eden"): yaş açıkça söylenmediyse üst sınır
    for m in re.finditer(GENC_YETENEK, norm):
        v.filters.setdefault("age_max", GENC_YETENEK_YAS)
        norm = _kaldir(norm, *m.span())

    if re.search(r"\bgenc(?!lerbirl)\w*|\byoung\w*", norm):
        v.filters.setdefault("age_max", GENC_YAS)

    # Son N maç, N. dakikadan sonra
    for m in re.finditer(r"\b(?:son|last)\s+(\d{1,2})\s*(?:mac\w*|games?|matches)", norm):
        v.last_n = int(m.group(1))
        norm = _kaldir(norm, *m.span())
    for m in re.finditer(r"\b(\d{1,2})\s*(?:dakika\w*|dk\w*|minute\w*|dakia\w*)\s*(?:sonra\w*|after)?", norm):
        v.minute_from = int(m.group(1))
        norm = _kaldir(norm, *m.span())

    # Bonservissiz / sözleşmesi biten
    if re.search(r"bonservis\w*\s*olmayan|bonservissiz|serbest oyuncu"
                 r"|bonservis\w* (?:kendi )?elinde|kendi bonservis\w*"
                 r"|sozlesmesi (?!ne zaman)(?:[a-z]+ ){0,3}?(?:biten|bitecek|bitiyor|bitmek uzere|dolan|dolacak|doluyor)"
                 r"|free agent|out of contract|expiring contract|contract (?:expir|end)\w*", norm):
        v.filters["contract_until_max"] = _sezon_sonu(bugun)

    for desen, ad in TAKIPSIZ_LIG:
        for m in re.finditer(desen, norm):
            v.takipsiz_lig = v.takipsiz_lig or ad
            norm = _kaldir(norm, *m.span())

    # Sözlüklü ifadeler; bölge ligden önce ("avrupanın 1. ligleri" Türkiye 1. Lig sanılmasın)
    for sozluk, hedef in ((POZISYON, "position"), (BOLGE, "regions"), (LIG, "competitions"), (AYAK, "foot")):
        for anahtar in sorted(sozluk, key=len, reverse=True):
            # "bek" mevkii "beklenti" / "bekliyor" değil; "top 5" yalnız lig anlamında ("rank the top 5 stoper" değil)
            desen = (r"\bbek(?!lent|liy|ley|led|lem|les)\w*" if anahtar == "bek"
                     else rf"\b{re.escape(anahtar)}\b(?= (?:lig|league|te\b|de\b|ta\b|da\b)|\s*$)" if anahtar in ("top 5", "top five")
                     else rf"\b{re.escape(anahtar)}\w*")
            for m in re.finditer(desen, norm):
                deger = sozluk[anahtar]
                if hedef == "position":
                    v.filters.setdefault("position", deger[0])
                    altlar = deger[1] if isinstance(deger[1], tuple) else (deger[1],) if deger[1] else ()
                    for alt in altlar:
                        if alt not in v.filters.setdefault("sub_positions", []):
                            v.filters["sub_positions"].append(alt)
                elif hedef == "foot":
                    v.filters["foot"] = deger
                elif deger not in v.filters.setdefault(hedef, []):
                    v.filters[hedef].append(deger)
                norm = _kaldir(norm, *m.span())

    # Lig adında yazım hatası ("ispanaya liginde"): kısa adlar ("sili") yanlış eşleşmesin diye yalnız 6+ harf
    for m in re.finditer(r"\b[a-z]{6,}\b", norm):
        for anahtar, deger in LIG.items():
            if " " not in anahtar and len(anahtar) >= 6 and fuzz.ratio(m.group(), anahtar) >= LIG_YAZIM_ESIK:
                if deger not in v.filters.setdefault("competitions", []):
                    v.filters["competitions"].append(deger)
                norm = _kaldir(norm, *m.span())
                break

    norm = _taktik(norm, v)

    for anahtar in sorted(KONU, key=len, reverse=True):
        if re.search(rf"\b{re.escape(anahtar)}", norm) and KONU[anahtar] not in v.aspects:
            v.aspects.append(KONU[anahtar])
    if re.search(CEZA_SAHASI, norm) and re.search(TOPLA_BULUSMA, norm):
        v.aspects.append("box_touches")
    if v.filters.get("foot") and "foot" not in v.aspects:
        v.aspects.append("foot")
    if re.search(EV_DEPLASMAN, norm):
        v.aspects.append("home_away")

    return norm


def ek_soy(kelime, en_fazla=3):
    """Olası kökler: ilki kelimenin kendisi, sonra uzundan kısaya.

    Her adımda tek bir "en uzun ek" seçmek yanılır ("takima" → "taki" + "ma"); bu yüzden bütün
    soyma yolları denenir: "takima" → takim (+a), "barselonanin" → barselona (+nin).
    """

    kokler, sinir = {kelime}, {kelime}
    for _ in range(en_fazla):
        yeni = {k[: -len(e)] for k in sinir for e in _EKLER if k.endswith(e) and len(k) - len(e) >= 2}
        sinir = yeni - kokler
        kokler |= yeni
    return [kelime] + sorted(kokler - {kelime}, key=len, reverse=True)


def sozlukte(kelime):
    """Kelime ya da eklerinden arındırılmış bir kökü soru sözlüğünde mi? ("takima", "atmis", "oyuncuyu")"""

    if kelime.isdigit() or len(kelime) < 2 or kelime.startswith("_") or kelime in SOZLUK:
        return True
    # Ekler soyulunca iki harfe inen kökler sadece gerçek fiil köklerinde geçerli:
    # "atmis" → at, ama "yamali" → "ya" (bağlaç) değil
    return any(k in SOZLUK and (len(k) >= 3 or k in KISA_KOKLER) for k in ek_soy(kelime)[1:])


def _kokler(aday):
    kelimeler = aday.split()
    return [" ".join(kelimeler[:-1] + [k]) for k in ek_soy(kelimeler[-1], en_fazla=2)[:4]]


def _kulup(aday):
    tek = " " not in aday
    for kok in _kokler(aday):
        # Ek soyulunca kalan kısa kök kulüp değil ("hamle" → West Ham); bilinen kısaltma olabilir ("psgye")
        if tek and kok != aday and len(kok) < EKLI_EN_KISA and kok not in TAKMA_AD:
            continue
        s = kulup_bul(kok)
        if s.status == "ok" and s.match.score >= 0.92:
            return s.match.score, {"id": s.match.id, "name": s.match.name, "query": aday}
    return None


def _tek_kelime_uyar(kok, aday, ekli=False):
    """Tek kelimelik adda sıkı eşik ve aynı baş harf: yazım hatası baş harfte olmaz.
    "icardi" → ek sanılıp "icard" → Picard (0,91) olmasın; "osimen" yine Osimhen'i bulsun."""

    if ekli and (len(kok) < EKLI_EN_KISA or aday.score < EKLI_ESIK):
        return False
    # Hem ek soyulup hem adın yalnız başı tutmaz: "kayması" → "kayma" → Kayman olmasın
    if ekli and any(k != kok and k.startswith(kok) for k in normalize(aday.name).split()):
        return False
    return aday.score >= TEK_KELIME_ESIK and any(k[0] == kok[0] for k in normalize(aday.name).split())


def _oyuncu(aday, kulup_baglami):
    """(puan, kayıt) ya da (0, belirsizlik) ya da None."""

    tek = len(aday.split()) == 1
    belirsiz = None
    son = aday.split()[-1]
    for kok in _kokler(aday):
        # Adda tek ek soyulur: "barselonanin" → barselona (+nin); "mertensin" → mert (+ensin) olmaz
        kalan = son[len(kok.split()[-1]):]
        if kalan and kalan not in _AD_EKLERI:
            continue
        s = oyuncu_bul(kok, kulup_baglami)
        ekli = bool(kalan)
        if s.status == "ok" and (not tek or _tek_kelime_uyar(kok, s.match, ekli)):
            return s.match.score, {"id": s.match.id, "name": s.match.name, "club": s.match.club,
                                   "query": aday, "assumed": s.assumed}
        if s.status == "ambiguous" and belirsiz is None:
            uyanlar = [a for a in s.candidates if not tek or _tek_kelime_uyar(kok, a, ekli)]
            if uyanlar:
                belirsiz = uyanlar
    if belirsiz is not None:
        return 0.0, {"query": aday, "candidates": [{"id": a.id, "name": a.name, "club": a.club}
                                                   for a in belirsiz]}
    return None


def _yumusak(kelime):
    return any(k in YUMUSAK for k in ek_soy(kelime))


def _alt_gruplar(norm):
    """Sözlük dışı kelime blokları içindeki 1-3 kelimelik alt gruplar: (başlangıç, bitiş, metin)."""

    kelimeler = norm.split()
    tam_ad = tam_ad_konumlari(kelimeler)         # "can uzun", "ben white": sözlük kelimesi de olsa adın parçası

    def soru_kelimesi(n):
        return n not in tam_ad and sozlukte(kelimeler[n])

    gruplar, i = [], 0
    while i < len(kelimeler):
        if soru_kelimesi(i):
            i += 1
            continue
        j = i
        while j < len(kelimeler) and not soru_kelimesi(j):
            j += 1
        for bas in range(i, j):
            for son in range(bas + 1, min(j, bas + 3) + 1):
                if all(_yumusak(k) for k in kelimeler[bas:son]):
                    continue
                gruplar.append((bas, son, " ".join(kelimeler[bas:son])))
        i = j
    return kelimeler, gruplar


def _sec(gruplar):
    """Kulüp ve oyuncu adayları birlikte: çakışmayan en uzun, sonra en yüksek puanlı çözümler.

    Birlikte değerlendirilir ki iki kelimelik oyuncu ("arda guler") tek kelimelik kulübe
    ("Arda" → Arda Kardzhali) yenilmesin. Eşit uzunluk ve puanda kulüp önce gelir.
    Dönen: [(bas, son, tür, kayıt)]; belirsiz oyuncu kaydında "id" yoktur.
    """

    adaylar = []
    for bas, son, metin in gruplar:
        if (k := _kulup(metin)) is not None:
            adaylar.append((son - bas, min(k[0], 1.0), 1, bas, son, "club", k[1]))
        if (o := _oyuncu(metin, None)) is not None:
            # Soyad eki (+0,02) oyuncular arası sıra içindir: tam kulüp adını geçemez ("Napoli" ≠ Gonzalo Nápoli)
            adaylar.append((son - bas, min(o[0], 1.0), 0, bas, son, "player", o[1]))

    secilen, dolu = [], set()
    for _, _, _, bas, son, tur, kayit in sorted(adaylar, key=lambda a: (-a[0], -a[1], -a[2])):
        if dolu.isdisjoint(range(bas, son)):
            secilen.append((bas, son, tur, kayit))
            dolu.update(range(bas, son))
    return sorted(secilen, key=lambda s: s[0])


def cikar(metin, bugun=None):
    v = Varliklar()
    norm = _hazirla(metin)
    kalan = kurallar(norm, v, bugun)
    # Teknik direktörün tam adı oyuncu adayı olmasın ("Okan Buruk" → Arda Okan Kurtulan)
    for ad, bas, son in hoca_bul(kalan):
        if ad not in v.coaches:
            v.coaches.append(ad)
        kalan = _kaldir(kalan, bas, son)
    _, gruplar = _alt_gruplar(kalan)
    secilen = _sec(gruplar)

    v.clubs = [k for _, _, tur, k in secilen if tur == "club"]
    # Belirsiz oyuncu, soruda tek kulüp geçiyorsa onunla yeniden çözülür ("fenerde oynayan irfancan")
    baglam = v.clubs[0]["id"] if len(v.clubs) == 1 else None
    for i, (bas, son, tur, kayit) in enumerate(secilen):
        if tur == "player" and "id" not in kayit and baglam is not None:
            if (o := _oyuncu(kayit["query"], baglam)) is not None and "id" in o[1]:
                secilen[i] = (bas, son, tur, o[1])

    for _, _, tur, kayit in secilen:
        if tur == "player":
            (v.players if "id" in kayit else v.problems).append(
                kayit if "id" in kayit else {"entity": "player", "reason": "ambiguous", **kayit})

    # Maskeleme: özgün normalleştirilmiş metinde (kurallar kelime konumlarını korur), çok
    # kelimeli ad tek etikete iner: "kerem akturkoglunun" → OYUNCUADI
    etiket = {i: (KULUP_ETIKETI if tur == "club" else OYUNCU_ETIKETI, bas)
              for bas, son, tur, k in secilen if tur == "club" or "id" in k for i in range(bas, son)}
    maske = [etiket[i][0] if i in etiket else k for i, k in enumerate(norm.split())
             if i not in etiket or etiket[i][1] == i]
    v.masked = ondalik_geri(" ".join(maske))
    v.kalan = " ".join(k for i, k in enumerate(kalan.split()) if i not in etiket)
    return v
