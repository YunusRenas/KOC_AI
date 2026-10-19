import clsx from "clsx";
import { AlertTriangle, RotateCw } from "lucide-react";
import { useTranslation } from "react-i18next";

import { useDomain } from "../i18n";

// Veri seviyesi rozeti: A tam, B orta, C temel. Renk + harf + açıklama (renge bağımlı değil).
export function DataLevel({ level, className }) {
  const { t } = useTranslation();
  const d = useDomain();

  if (!level) return null;

  const renk = {
    A: "border-accent text-accent",
    B: "border-level-b text-level-b",
    C: "border-warn text-warn",
  }[level];

  return (
    <span
      title={d.dataLevel[level]}
      aria-label={t("domain.dataLevelAria", { level, text: d.dataLevel[level] })}
      className={clsx(
        "inline-grid size-5 place-items-center rounded-[3px] border font-display text-xs font-bold leading-none",
        renk,
        className,
      )}
    >
      {level}
    </span>
  );
}

export function Panel({ title, action, children, className }) {
  return (
    <section className={clsx("border-t border-line pt-4", className)}>
      {(title || action) && (
        <header className="mb-3 flex items-baseline justify-between gap-4">
          {title && <h2 className="font-display text-lg font-semibold tracking-wide">{title}</h2>}
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

export function Empty({ children, className }) {
  return (
    <p className={clsx("rounded-sm border border-dashed border-line px-4 py-6 text-sm text-muted", className)}>
      {children}
    </p>
  );
}

export function ErrorBox({ error, onRetry }) {
  const { t } = useTranslation();
  const mesaj = error?.status === 0 ? t("common.networkError") : error?.message;

  return (
    <div role="alert" className="flex items-start gap-3 rounded-sm border border-danger/50 bg-danger/10 px-4 py-3 text-sm">
      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-danger" aria-hidden />
      <div className="flex-1">
        <p className="font-medium">{t("common.loadError")}</p>
        <p className="text-muted">{mesaj}</p>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-sm border border-line px-2.5 py-1 hover:border-line-strong"
        >
          <RotateCw className="size-3.5" aria-hidden /> {t("common.retry")}
        </button>
      )}
    </div>
  );
}

export function Loading({ rows = 4 }) {
  const { t } = useTranslation();

  return (
    <div className="space-y-2" aria-busy="true" aria-label={t("common.loading")}>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="h-9 animate-pulse rounded-sm bg-panel" />
      ))}
    </div>
  );
}
