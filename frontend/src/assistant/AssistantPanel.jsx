import clsx from "clsx";
import { MapPin, RotateCcw, SendHorizontal, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { useOturum } from "../auth/Oturum";
import Mesaj from "./Mesaj";
import { useAsistan } from "./useAsistan";

const ikonDugme = "grid size-9 place-items-center rounded-sm text-muted hover:bg-panel-2 hover:text-text";
const masaustu = () => window.matchMedia("(min-width: 1024px)").matches;

// Sağdan açılan asistan paneli: geniş ekranda sayfanın yanında (~400px), dar ekranda tam ekran.
// Kapalıyken de bağlı kalır: gönderilmiş bir soru kapatınca kaybolmaz.
export default function AssistantPanel({ acik, onKapat, sayfa, onEtiketKapat, girdiRef, panelRef }) {
  const { t } = useTranslation();
  const { kullanici } = useOturum();
  const { mesajlar, bekliyor, gonder, tekrarDene, yeniSohbet, puanla } = useAsistan({ sayfa });
  const [metin, setMetin] = useState("");
  const listeRef = useRef(null);

  useEffect(() => {
    const liste = listeRef.current;
    if (liste) liste.scrollTop = liste.scrollHeight;
  }, [mesajlar, bekliyor, acik]);

  function sor(soru) {
    if (bekliyor || !soru.trim()) return;      // yazılan metin cevap beklerken kaybolmasın
    gonder(soru);
    setMetin("");
  }

  function baglanti() {
    if (!masaustu()) onKapat();          // telefonda sayfa görünsün; masaüstünde panel açık kalır
  }

  const ornekler = t(`assistant.examples.${sayfa?.type ?? "general"}`, { returnObjects: true });

  return (
    <section
      ref={panelRef}
      role="dialog"
      aria-label={t("assistant.title")}
      className={clsx(
        "fixed inset-0 z-40 flex flex-col bg-panel lg:left-auto lg:w-[400px] lg:border-l lg:border-line",
        !acik && "hidden",
      )}
    >
      <header className="flex items-center justify-between border-b border-line px-4 py-2.5">
        <h2 className="font-display text-lg font-bold tracking-wide">{t("assistant.title")}</h2>
        <div className="flex items-center gap-1">
          <button type="button" onClick={yeniSohbet} aria-label={t("assistant.newChat")} title={t("assistant.newChat")}
                  className={ikonDugme}>
            <RotateCcw className="size-4" aria-hidden />
          </button>
          <button type="button" onClick={onKapat} aria-label={t("assistant.close")} title={t("assistant.close")}
                  className={ikonDugme}>
            <X className="size-4" aria-hidden />
          </button>
        </div>
      </header>

      <div ref={listeRef} aria-live="polite" className="flex-1 space-y-4 overflow-y-auto px-4 py-4">
        {mesajlar.length === 0 && (
          <div className="space-y-3">
            <p className="text-muted">{t("assistant.welcome")}</p>
            <div className="flex flex-col items-start gap-1.5">
              {ornekler.map((o) => (
                <button key={o} type="button" onClick={() => sor(o)}
                        className="rounded-sm border border-line px-2.5 py-1 text-left text-sm text-muted hover:border-accent hover:text-text">
                  {o}
                </button>
              ))}
            </div>
          </div>
        )}

        {mesajlar.map((m) => (
          <Mesaj key={m.id} mesaj={m} onSor={sor} onTekrar={tekrarDene} onBaglanti={baglanti} onPuan={puanla}
                 onSec={(soru, resolve, ad) => gonder(soru, { resolve, gorunen: ad })} />
        ))}

        {bekliyor && <p className="text-sm text-muted">{t("assistant.thinking")}</p>}
      </div>

      {sayfa && (
        <div className="flex items-center gap-1.5 border-t border-line px-3 pt-2 text-sm text-muted">
          <MapPin className="size-3.5 shrink-0 text-accent" aria-hidden />
          <span className="min-w-0 truncate">{t("assistant.context", { label: sayfa.label })}</span>
          <button type="button" onClick={onEtiketKapat} aria-label={t("assistant.removeContext")}
                  title={t("assistant.removeContext")} className="grid size-6 shrink-0 place-items-center rounded-sm hover:bg-panel-2 hover:text-text">
            <X className="size-3.5" aria-hidden />
          </button>
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sor(metin);
        }}
        className={clsx("flex items-center gap-2 px-3 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]",
                        !sayfa && "border-t border-line")}
      >
        <input
          ref={girdiRef}
          value={metin}
          onChange={(e) => setMetin(e.target.value)}
          maxLength={500}
          placeholder={t("assistant.placeholder")}
          aria-label={t("assistant.placeholder")}
          className="min-w-0 flex-1 rounded-sm border border-line bg-bg px-3 py-2 outline-none focus:border-accent"
        />
        <button type="submit" disabled={!metin.trim() || bekliyor} aria-label={t("assistant.send")}
                title={t("assistant.send")} className={clsx(ikonDugme, "disabled:opacity-40")}>
          <SendHorizontal className="size-4" aria-hidden />
        </button>
      </form>
      {kullanici?.role === "koc" && <p className="px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] text-xs text-muted">{t("auth.assistantNotice")}</p>}
    </section>
  );
}
