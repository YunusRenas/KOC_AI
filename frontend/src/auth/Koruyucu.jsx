import { Navigate, Outlet, useLocation } from "react-router";

import { Loading } from "../components/ui.jsx";
import { yonlendirme } from "../lib/oturumYonlendirme";
import { useOturum } from "./Oturum";

// İlk /me yanıtı gelene dek korunan içerik göstermez, erken yönlendirmez
function Bekleme() {
  return <div className="mx-auto max-w-sm px-4 pt-24"><Loading rows={3} /></div>;
}

// Oturum kuralına göre kalır ya da yönlendirir (giriş, zorunlu şifre, koç yetkisi)
function Kural({ children }) {
  const { kullanici, yukleniyor } = useOturum();
  const { pathname } = useLocation();

  if (yukleniyor) return <Bekleme />;

  const hedef = yonlendirme(kullanici, pathname);
  if (hedef) return <Navigate to={hedef} replace />;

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
