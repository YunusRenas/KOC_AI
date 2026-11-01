// Taktik motoru başlıkları (kural dosyası adları): tam raporda ve kural kitabında bu sırayla
export const KATEGORILER = ["eslesmeler", "savunma", "hucum", "oyun_yapisi", "duran_top", "baski", "son_dakikalar", "eksikler", "dizilis"];

// Diziliş yuva kodu dile göre (KL / GK); kod_en yoksa Türkçe kod
export const yuvaKodu = (s, dil) => (dil === "en" ? s.kod_en ?? s.kod : s.kod);

// Bilgi kartı konusu: Türkçede "konu", İngilizcede ilk İngilizce anahtar kelime
export const kartKonusu = (k, dil) => (dil === "en" ? k.anahtar?.en?.[0] ?? k.konu : k.konu);
