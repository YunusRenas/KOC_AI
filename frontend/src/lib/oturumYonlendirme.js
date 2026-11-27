// Oturum durumuna göre hangi sayfada kalınacağı. Saf modül (React yok): Node ile test edilebilir.
// Dönüş: gidilecek yol ya da null (olduğun yerde kal).

const YONETICI_YOLLARI = ["/veri", "/yonetim"];
const GIRIS_YOLLARI = ["/giris", "/sifre"];
const VARSAYILAN = "/oyuncular";

const altinda = (yol, taban) => yol === taban || yol.startsWith(`${taban}/`);

// Girişten sonra dönülecek yer: korumanın taşıdığı adres (yol + sorgu + çapa). Giriş/şifre
// sayfalarına, site dışına ya da koçun giremeyeceği yönetici sayfasına dönülmez.
export function donusYolu(kullanici, onceki) {
  if (typeof onceki !== "string" || !onceki.startsWith("/") || onceki.startsWith("//")) return VARSAYILAN;
  const yol = onceki.split(/[?#]/)[0];
  if (GIRIS_YOLLARI.some((t) => altinda(yol, t))) return VARSAYILAN;
  if (kullanici?.role !== "yonetici" && YONETICI_YOLLARI.some((t) => altinda(yol, t))) return VARSAYILAN;
  return onceki;
}

// onceki: giriş sayfasına yönlendirilmeden önceki adres (router state.from)
export function yonlendirme(kullanici, yol, onceki) {
  if (!kullanici) return yol === "/giris" ? null : "/giris";
  if (kullanici.must_change_password) return yol === "/sifre" ? null : "/sifre";
  if (yol === "/giris") return donusYolu(kullanici, onceki);
  if (kullanici.role === "koc" && YONETICI_YOLLARI.some((t) => altinda(yol, t))) return VARSAYILAN;
  return null;
}

// /me ağ ya da sunucu hatasıyla dönmezse yeniden deneme beklemesi (ms): 2 sn, 5 sn, 10 sn, sonra 30 sn'de bir
const BEKLEMELER = [2000, 5000, 10000, 30000];
export const yenidenDenemeSuresi = (deneme) => BEKLEMELER[Math.min(Math.max(deneme, 0), BEKLEMELER.length - 1)];
