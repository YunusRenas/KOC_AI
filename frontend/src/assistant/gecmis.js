// Tarayıcıda saklanan asistan geçmişini doğrular. Elle düzenlenmiş ya da eski biçimdeki bir kayıt
// paneli (ve onunla birlikte bütün uygulamayı) çizerken düşürmesin: çizilemeyecek mesaj atılır.
// Saf modül (React yok): Node ile test edilebilir.

export const EN_FAZLA = 50;

// Aynı tarayıcıyı paylaşan kullanıcılar birbirinin sohbetini görmesin: anahtar kullanıcıya özel
export const gecmisAnahtari = (kullaniciId) => `koc-asistan-${kullaniciId}`;

const nesne = (x) => x !== null && typeof x === "object" && !Array.isArray(x);
const metin = (x) => typeof x === "string";

// Cevaptaki her alanı Mesaj.jsx'in çizebileceği biçime indirger; bozuk alan düşer
function cevapTemizle(c) {
  const sonuc = {};
  if (metin(c.text)) sonuc.text = c.text;
  if (metin(c.link)) sonuc.link = c.link;
  if (Array.isArray(c.items)) {
    sonuc.items = c.items.filter((m) => nesne(m) && metin(m.label))
      .map((m) => ({ label: m.label, ...(metin(m.detail) && { detail: m.detail }), ...(metin(m.link) && { link: m.link }) }));
  }
  if (Array.isArray(c.suggestions)) sonuc.suggestions = c.suggestions.filter(metin);
  if (Array.isArray(c.choices)) {
    sonuc.choices = c.choices.filter((s) => nesne(s) && metin(s.query) && metin(s.label) && s.id != null);
  }
  return sonuc;
}

function mesajTemizle(m) {
  if (!nesne(m) || !(metin(m.id) || typeof m.id === "number")) return null;

  if (m.rol === "kullanici") return metin(m.metin) ? { id: m.id, rol: m.rol, metin: m.metin } : null;

  if (m.rol === "hata") {
    return metin(m.soru) ? { id: m.id, rol: m.rol, soru: m.soru, ...(nesne(m.resolve) && { resolve: m.resolve }) } : null;
  }

  if (m.rol === "asistan" && nesne(m.cevap)) {
    return {
      id: m.id, rol: m.rol, cevap: cevapTemizle(m.cevap),
      logId: typeof m.logId === "number" ? m.logId : null,
      ...(metin(m.soru) && { soru: m.soru }),
      ...((m.puan === 1 || m.puan === -1) && { puan: m.puan }),
    };
  }

  return null;
}

// metin: localStorage'daki ham değer → { mesajlar, baglam }; okunamazsa boş geçmiş
export function gecmisiCoz(ham) {
  try {
    const d = JSON.parse(ham);
    if (nesne(d) && Array.isArray(d.mesajlar)) {
      return {
        mesajlar: d.mesajlar.map(mesajTemizle).filter(Boolean).slice(-EN_FAZLA),
        baglam: nesne(d.baglam) ? d.baglam : {},
      };
    }
  } catch {
    /* bozuk JSON */
  }
  return { mesajlar: [], baglam: {} };
}
