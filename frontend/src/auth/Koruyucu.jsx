import { useTranslation } from "react-i18next";
import { Navigate, Outlet, useLocation } from "react-router";

import { Loading } from "../components/ui.jsx";
import { yonlendirme } from "../lib/oturumYonlendirme";
import { useOturum } from "./Oturum";

// İlk /me yanıtı gelene dek korunan içerik göstermez, erken yönlendirmez.
// Sunucuya ulaşılamıyorsa (ağ/5xx) bunu söyler; Oturum yeniden dener.
function Bekleme() {
  const { t } = useTranslation();
  const { baglantiYok } = useOturum();

  return (
    <div className="mx-auto max-w-sm px-4 pt-24">
      {baglantiYok && <p role="status" className="mb-4 text-sm text-warn">{t("auth.offline")}</p>}
      <Loading rows={3} />
    </div>
  );
}

const GIRIS_YOLLARI = ["/giris", "/sifre"];

// Oturum kuralına göre kalır ya da yönlendirir (giriş, zorunlu şifre, koç yetkisi)
function Kural({ children }) {
  const { kullanici, yukleniyor } = useOturum();
  const { pathname, search, hash, state } = useLocation();

  if (yukleniyor) return <Bekleme />;

  const hedef = yonlendirme(kullanici, pathname, state?.from);
  if (hedef) {
    // Giriş/şifre sayfasına giderken gelinen adres taşınır: işlem bitince oraya dönülür
    const onceki = state?.from ?? (GIRIS_YOLLARI.includes(pathname) ? undefined : pathname + search + hash);
    const tasinan = GIRIS_YOLLARI.includes(hedef) && onceki ? { from: onceki } : undefined;
    return <Navigate to={hedef} replace state={tasinan} />;
  }

  return children;
}

// Girişsiz kullanıcıyı /giris'e, geçici şifresi olanı /sifre'ye gönderir
export function OturumGerekli({ children }) {
  return <Kural>{children ?? <Outlet />}</Kural>;
}

// Yalnız yönetici: koç /oyuncular'a atılır
export function YoneticiGerekli({ children }) {
  const { kullanici, yukleniyor } = useOturum();

  return (
    <Kural>
      {!yukleniyor && kullanici?.role !== "yonetici" ? <Navigate to="/oyuncular" replace /> : (children ?? <Outlet />)}
    </Kural>
  );
}
