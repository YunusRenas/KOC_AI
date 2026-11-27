import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useOturum } from "../auth/Oturum";
import { dilDegistir } from "../i18n";

const GIRDI = "mt-1 h-11 w-full rounded-sm border border-line-strong bg-panel px-3 focus:border-accent focus:outline-none";
const HATALAR = ["invalid_credentials", "too_many_attempts"];

export default function LoginPage() {
  const { t, i18n } = useTranslation();
  const { girisYap } = useOturum();
  const [ad, setAd] = useState("");
  const [sifre, setSifre] = useState("");
  const [hata, setHata] = useState(null);
  const [bekliyor, setBekliyor] = useState(false);

  async function gonder(e) {
    e.preventDefault();
    setBekliyor(true);
    setHata(null);

    try {
      await girisYap(ad.trim(), sifre);   // başarıda koruyucu sayfayı değiştirir
    } catch (h) {
      setHata(h.status === 0 ? t("common.networkError") : HATALAR.includes(h.message) ? t(`auth.${h.message}`) : t("auth.loginFailed"));
      setBekliyor(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center px-4">
      <h1 className="font-display text-3xl font-bold tracking-wide">KOÇ AI</h1>
      <p className="mb-6 mt-1 text-muted">{t("auth.loginTitle")}</p>

      <form onSubmit={gonder} className="space-y-4">
        <label className="block text-sm">
          {t("auth.username")}
          <input value={ad} onChange={(e) => setAd(e.target.value)} autoComplete="username" autoFocus required className={GIRDI} />
        </label>
        <label className="block text-sm">
          {t("auth.password")}
          <input type="password" value={sifre} onChange={(e) => setSifre(e.target.value)} autoComplete="current-password" required className={GIRDI} />
        </label>

        {hata && <p role="alert" className="rounded-sm border border-danger/50 bg-danger/10 px-3 py-2 text-sm">{hata}</p>}

        <button type="submit" disabled={bekliyor} className="h-11 w-full rounded-sm bg-accent font-medium text-accent-ink hover:brightness-110 disabled:opacity-60">
          {t("auth.login")}
        </button>
      </form>

      <p className="mt-6 text-sm text-muted">{t("auth.assistantNotice")}</p>

      <button type="button" onClick={() => dilDegistir(i18n.language === "tr" ? "en" : "tr")}
              aria-label={t("nav.language")} className="mt-6 self-start text-sm text-muted hover:text-text">
        {t("nav.languageShort")}
      </button>
    </main>
  );
}
