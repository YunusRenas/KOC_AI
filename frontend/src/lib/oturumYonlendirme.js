// Oturum durumuna göre hangi sayfada kalınacağı. Saf modül (React yok): Node ile test edilebilir.
// Dönüş: gidilecek yol ya da null (olduğun yerde kal).

const YONETICI_YOLLARI = ["/veri", "/yonetim"];

const altinda = (yol, taban) => yol === taban || yol.startsWith(`${taban}/`);

export function yonlendirme(kullanici, yol) {
  if (!kullanici) return yol === "/giris" ? null : "/giris";
  if (kullanici.must_change_password) return yol === "/sifre" ? null : "/sifre";
  if (yol === "/giris") return "/oyuncular";
  if (kullanici.role === "koc" && YONETICI_YOLLARI.some((t) => altinda(yol, t))) return "/oyuncular";
  return null;
}
