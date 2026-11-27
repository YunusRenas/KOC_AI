import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";

import { apiPost } from "../api/client";
import { useOturum } from "../auth/Oturum";
import { dilDegistir } from "../i18n";
import { donusYolu } from "../lib/oturumYonlendirme";

const GIRDI = "mt-1 h-11 w-full rounded-sm border border-line-strong bg-panel px-3 focus:border-accent focus:outline-none";
const HATALAR = ["wrong_password", "too_short", "same_password"];

export default function PasswordPage() {
  const { t, i18n } = useTranslation();
  const { kullanici, yenile, cikisYap } = useOturum();
  const gezin = useNavigate();
  const { state } = useLocation();
  const [mevcut, setMevcut] = useState("");
  const [yeni, setYeni] = useState("");
  const [hata, setHata] = useState(null);
  const [bekliyor, setBekliyor] = useState(false);
  const zorunlu = kullanici?.must_change_password;

  async function gonder(e) {
    e.preventDefault();
    setBekliyor(true);
    setHata(null);

    try {
      await apiPost("/api/v2/auth/password", { current: mevcut, new: yeni });
      await yenile();                    // must_change_password kalkar
      gezin(donusYolu(kullanici, state?.from), { replace: true });   // girişten önce açılmak istenen sayfa
    } catch (h) {
      setHata(h.status === 0 ? t("common.networkError") : HATALAR.includes(h.message) ? t(`auth.${h.message}`) : t("auth.passwordFailed"));
      setBekliyor(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center px-4">
      <h1 className="font-display text-2xl font-bold tracking-wide">{t("auth.changePassword")}</h1>
      {zorunlu && <p className="mb-2 mt-1 text-muted">{t("auth.mustChange")}</p>}

      <form onSubmit={gonder} className="mt-4 space-y-4">
        <label className="block text-sm">
          {t("auth.currentPassword")}
          <input type="password" value={mevcut} onChange={(e) => setMevcut(e.target.value)} autoComplete="current-password" autoFocus required className={GIRDI} />
        </label>
        <label className="block text-sm">
          {t("auth.newPassword")}
          <input type="password" value={yeni} onChange={(e) => setYeni(e.target.value)} autoComplete="new-password" required className={GIRDI} />
        </label>

        {hata && <p role="alert" className="rounded-sm border border-danger/50 bg-danger/10 px-3 py-2 text-sm">{hata}</p>}

        <div className="flex items-center gap-3">
          <button type="submit" disabled={bekliyor} className="h-11 flex-1 rounded-sm bg-accent font-medium text-accent-ink hover:brightness-110 disabled:opacity-60">
            {t("auth.save")}
          </button>
          {zorunlu ? (
            <button type="button" onClick={cikisYap} className="text-sm text-muted hover:text-text">{t("auth.logout")}</button>
          ) : (
            <button type="button" onClick={() => gezin(-1)} className="text-sm text-muted hover:text-text">{t("auth.cancel")}</button>
          )}
        </div>
      </form>

      {kullanici?.role === "koc" && <p className="mt-6 text-sm text-muted">{t("auth.assistantNotice")}</p>}

      {/* İlk girişte de dil seçilebilir: seçim hesaba yazılır */}
      <button type="button" onClick={() => dilDegistir(i18n.language === "tr" ? "en" : "tr")}
              aria-label={t("nav.language")} className="mt-6 self-start text-sm text-muted hover:text-text">
        {t("nav.languageShort")}
      </button>
    </main>
  );
}
