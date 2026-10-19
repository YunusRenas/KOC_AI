import clsx from "clsx";
import { AlertTriangle, RotateCw } from "lucide-react";

import { VERI_SEVIYESI } from "../lib/format";

// Veri seviyesi rozeti: A tam, B orta, C temel. Renk + harf + açıklama (renge bağımlı değil).
export function DataLevel({ level, className }) {
  if (!level) return null;

  const renk = {
    A: "border-accent text-accent",
    B: "border-level-b text-level-b",
    C: "border-warn text-warn",
  }[level];

  return (
    <span
      title={VERI_SEVIYESI[level]}
      aria-label={`Veri seviyesi ${level}: ${VERI_SEVIYESI[level]}`}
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
  return (
    <div role="alert" className="flex items-start gap-3 rounded-sm border border-danger/50 bg-danger/10 px-4 py-3 text-sm">
      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-danger" aria-hidden />
      <div className="flex-1">
        <p className="font-medium">Veri yüklenemedi</p>
        <p className="text-muted">{error?.message}</p>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-sm border border-line px-2.5 py-1 hover:border-line-strong"
        >
          <RotateCw className="size-3.5" aria-hidden /> Tekrar dene
        </button>
      )}
    </div>
  );
}

export function Loading({ rows = 4 }) {
  return (
    <div className="space-y-2" aria-busy="true" aria-label="Yükleniyor">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="h-9 animate-pulse rounded-sm bg-panel" />
      ))}
    </div>
  );
}
