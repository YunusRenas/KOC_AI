import { lazy, Suspense } from "react";

// Eski arayüz (App.jsx + App.css) yeni ekranlar hazır olana kadar burada yaşar.
// Kendi menüsü ve global CSS'i olduğu için yeni kabuğun dışında, tam sayfa açılır.
const EskiUygulama = lazy(() => import("../App.jsx"));

export default function LegacyPage() {
  return (
    <>
      <a
        href="/oyuncular"
        style={{
          position: "fixed", right: 16, bottom: 16, zIndex: 1000, padding: "8px 14px",
          background: "#0e1726", color: "#e6edf7", border: "1px solid #2ec4b6",
          borderRadius: 4, font: "500 14px Barlow, sans-serif", textDecoration: "none",
        }}
      >
        Yeni arayüze dön
      </a>
      <Suspense fallback={<p style={{ padding: 24 }}>Eski ekranlar yükleniyor…</p>}>
        <EskiUygulama />
      </Suspense>
    </>
  );
}
