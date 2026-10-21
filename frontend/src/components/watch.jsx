import clsx from "clsx";
import { Star } from "lucide-react";
import { useTranslation } from "react-i18next";

import { useWatchlist } from "../lib/useWatchlist";

export function WatchButton({ id, compact = false, className }) {
  const { t } = useTranslation();
  const w = useWatchlist();
  const izleniyor = w.has(id);
  const etiket = izleniyor ? t("watch.remove") : t("watch.add");

  return (
    <button
      type="button"
      onClick={() => w.toggle(id)}
      aria-pressed={izleniyor}
      aria-label={compact ? etiket : undefined}
      title={etiket}
      className={clsx(
        "inline-flex items-center gap-1.5 rounded-sm border text-sm",
        compact ? "size-8 justify-center" : "px-3 py-1.5",
        izleniyor ? "border-accent text-accent" : "border-line text-muted hover:border-line-strong hover:text-text",
        className,
      )}
    >
      <Star className={clsx("size-4", izleniyor && "fill-current")} aria-hidden />
      {!compact && (izleniyor ? t("watch.watching") : t("watch.add"))}
    </button>
  );
}
