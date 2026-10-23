import { useTranslation } from "react-i18next";
import { Link } from "react-router";

const oneriDugme =
  "rounded-sm border border-line px-2.5 py-1 text-left text-sm text-muted hover:border-accent hover:text-text";

// Asistan cevabı (assistant.cevap.cevapla çıktısı): metin, maddeler, sayfa bağlantısı, öneriler, seçenekler
function Cevap({ mesaj, onSor, onSec, onBaglanti }) {
  const { t } = useTranslation();
  const { cevap } = mesaj;

  return (
    <div className="space-y-2">
      {cevap.text && <p className="whitespace-pre-line">{cevap.text}</p>}

      {cevap.items?.length > 0 && (
        <ul className="space-y-1.5 border-l-2 border-line pl-3 text-sm">
          {cevap.items.map((m, i) => (
            <li key={i}>
              {m.link
                ? <Link to={m.link} onClick={onBaglanti} className="font-semibold hover:text-accent">{m.label}</Link>
                : <span className="font-semibold">{m.label}</span>}
              {m.detail && <span className="text-muted"> — {m.detail}</span>}
            </li>
          ))}
        </ul>
      )}

      {cevap.choices?.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {cevap.choices.map((c) => (
            <button key={c.id} type="button" className={oneriDugme}
                    onClick={() => onSec(mesaj.soru, { [c.query]: c.id }, c.label)}>
              {c.label}
            </button>
          ))}
        </div>
      )}

      {cevap.link && (
        <Link to={cevap.link} onClick={onBaglanti} className="inline-block text-sm font-semibold text-accent hover:underline">
          {t("assistant.openPage")}
        </Link>
      )}

      {cevap.suggestions?.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {cevap.suggestions.map((s) => (
            <button key={s} type="button" className={oneriDugme} onClick={() => onSor(s)}>{s}</button>
          ))}
        </div>
      )}
    </div>
  );
}

export default function Mesaj({ mesaj, onSor, onSec, onTekrar, onBaglanti }) {
  const { t } = useTranslation();

  if (mesaj.rol === "kullanici") {
    return (
      <div className="ml-8 rounded-sm bg-accent-soft px-3 py-2">
        <span className="sr-only">{t("assistant.you")}: </span>
        {mesaj.metin}
      </div>
    );
  }

  if (mesaj.rol === "hata") {
    return (
      <div className="flex flex-wrap items-center gap-2 text-sm text-warn">
        {t("assistant.networkError")}
        <button type="button" onClick={onTekrar} className="font-semibold underline hover:text-text">
          {t("assistant.retry")}
        </button>
      </div>
    );
  }

  return (
    <div className="mr-4">
      <span className="sr-only">{t("assistant.title")}: </span>
      <Cevap mesaj={mesaj} onSor={onSor} onSec={onSec} onBaglanti={onBaglanti} />
    </div>
  );
}
