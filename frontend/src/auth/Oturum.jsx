import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { apiGet, apiPost } from "../api/client";
import { dilUygula, hesapDiliBagla } from "../i18n";

const OturumBaglami = createContext(null);

// Oturum durumu tek yerde: kullanici (null = girişsiz), yukleniyor (ilk /me yanıtı gelene dek)
export function OturumSaglayici({ children }) {
  const onbellek = useQueryClient();
  const [kullanici, setKullanici] = useState(null);
  const [yukleniyor, setYukleniyor] = useState(true);

  // Kullanıcıyı ayarla: hesabın dilini arayüze uygular (sunucuya geri yazmaz)
  const kullaniciAyarla = useCallback((yeni) => {
    setKullanici(yeni);
    hesapDiliBagla(yeni);
    if (yeni?.lang) dilUygula(yeni.lang);
  }, []);

  const yenile = useCallback(async () => {
    try {
      const { user } = await apiGet("/api/v2/auth/me");
      kullaniciAyarla(user);
    } catch {
      kullaniciAyarla(null);
    } finally {
      setYukleniyor(false);
    }
  }, [kullaniciAyarla]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    yenile();
  }, [yenile]);

  // 401: oturum düştü → girişsiz say (koruyucu girişe yönlendirir). 403 password_change_required:
  // eski bir sekme takılı kalmasın diye hesabı yeniden okuyup /sifre'ye gideriz.
  useEffect(() => {
    const dustu = () => {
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
    () => ({ kullanici, yukleniyor, girisYap, cikisYap, yenile }),
    [kullanici, yukleniyor, girisYap, cikisYap, yenile],
  );

  return <OturumBaglami.Provider value={deger}>{children}</OturumBaglami.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useOturum() {
  const deger = useContext(OturumBaglami);
  if (!deger) throw new Error("useOturum, OturumSaglayici içinde kullanılmalı");
  return deger;
}
