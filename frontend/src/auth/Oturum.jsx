import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";

import { apiGet, apiPost, apiPut } from "../api/client";
import i18n, { dilUygula, hesapDiliBagla } from "../i18n";
import { yenidenDenemeSuresi } from "../lib/oturumYonlendirme";

const OturumBaglami = createContext(null);

// Oturum durumu tek yerde: kullanici (null = girişsiz), yukleniyor (ilk /me yanıtı gelene dek),
// baglantiYok (son /me ağ ya da sunucu hatasıyla döndü; yeniden deneniyor)
export function OturumSaglayici({ children }) {
  const onbellek = useQueryClient();
  const [kullanici, setKullanici] = useState(null);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [baglantiYok, setBaglantiYok] = useState(false);
  const deneme = useRef(0);
  const zamanlayici = useRef(null);
  const yenileRef = useRef(null);

  // Kullanıcıyı ayarla: hesabın dilini arayüze uygular (sunucuya geri yazmaz)
  const kullaniciAyarla = useCallback((yeni) => {
    setKullanici(yeni);
    hesapDiliBagla(yeni);
    if (yeni?.lang) dilUygula(yeni.lang);
  }, []);

  // Yalnız 401 oturumu düşürür. Ağ/5xx hatasında mevcut kullanıcı (ya da ilk yüklemede bekleme)
  // korunur ve artan aralıklarla yeniden denenir.
  const yenile = useCallback(async () => {
    clearTimeout(zamanlayici.current);
    try {
      const { user } = await apiGet("/api/v2/auth/me");
      deneme.current = 0;
      setBaglantiYok(false);
      kullaniciAyarla(user);
      setYukleniyor(false);
    } catch (h) {
      if (h?.status === 401) {
        deneme.current = 0;
        setBaglantiYok(false);
        kullaniciAyarla(null);
        setYukleniyor(false);
        return;
      }
      setBaglantiYok(true);
      zamanlayici.current = setTimeout(() => yenileRef.current?.(), yenidenDenemeSuresi(deneme.current));
      deneme.current += 1;
    }
  }, [kullaniciAyarla]);

  useEffect(() => {
    yenileRef.current = yenile;
  }, [yenile]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    yenile();
    return () => clearTimeout(zamanlayici.current);
  }, [yenile]);

  // 401: oturum düştü → girişsiz say (koruyucu girişe yönlendirir). 403 password_change_required:
  // eski bir sekme takılı kalmasın diye hesabı yeniden okuyup /sifre'ye gideriz.
  useEffect(() => {
    const dustu = () => {
      clearTimeout(zamanlayici.current);
      kullaniciAyarla(null);
      onbellek.clear();
    };
    window.addEventListener("koc:oturum-dustu", dustu);
    window.addEventListener("koc:sifre-gerekli", yenile);
    return () => {
      window.removeEventListener("koc:oturum-dustu", dustu);
      window.removeEventListener("koc:sifre-gerekli", yenile);
    };
  }, [kullaniciAyarla, yenile, onbellek]);

  const girisYap = useCallback(async (ad, sifre) => {
    const { user } = await apiPost("/api/v2/auth/login", { username: ad, password: sifre });
    onbellek.clear();
    setBaglantiYok(false);
    if (user.must_change_password) {
      // İlk giriş: girişte seçilen arayüz dili hesaba yazılır (hesabın varsayılanı arayüzü ezmez)
      const dil = i18n.language === "en" ? "en" : "tr";
      apiPut("/api/v2/auth/me/lang", { lang: dil }).catch(() => {});
      kullaniciAyarla({ ...user, lang: dil });
      return user;
    }
    kullaniciAyarla(user);
    return user;
  }, [kullaniciAyarla, onbellek]);

  const cikisYap = useCallback(async () => {
    try {
      await apiPost("/api/v2/auth/logout");
    } catch {
      /* sunucu yanıt vermese de bu tarayıcıda oturum kapanır */
    }
    kullaniciAyarla(null);
    onbellek.clear();
  }, [kullaniciAyarla, onbellek]);

  const deger = useMemo(
    () => ({ kullanici, yukleniyor, baglantiYok, girisYap, cikisYap, yenile }),
    [kullanici, yukleniyor, baglantiYok, girisYap, cikisYap, yenile],
  );

  return <OturumBaglami.Provider value={deger}>{children}</OturumBaglami.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useOturum() {
  const deger = useContext(OturumBaglami);
  if (!deger) throw new Error("useOturum, OturumSaglayici içinde kullanılmalı");
  return deger;
}
