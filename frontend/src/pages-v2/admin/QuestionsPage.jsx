import { useQuery } from "@tanstack/react-query";
import { ThumbsDown, ThumbsUp } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../../api/client";
import { Empty, ErrorBox, Loading } from "../../components/ui";
import { useFormat } from "../../i18n";

const DURUMLAR = ["unclear", "not_found", "need_entity", "ambiguous", "out_of_scope", "error"];
const GUNLER = [7, 30, 90];
const SEC = "h-10 rounded-sm border border-line-strong bg-panel px-3 focus:border-accent focus:outline-none";

function Puan({ o }) {
  const { t } = useTranslation();
  if (!o.rating) return <span className="text-muted">—</span>;
  const iyi = o.rating > 0;
  const Ikon = iyi ? ThumbsUp : ThumbsDown;

  return (
    <div>
      <span className={iyi ? "inline-flex items-center gap-1" : "inline-flex items-center gap-1 text-warn"}>
        <Ikon className="size-4" aria-hidden />
        <span className="sr-only">{iyi ? t("admin.thumbsUp") : t("admin.thumbsDown")}</span>
      </span>
      {(o.reason || o.note) && <p className="mt-0.5 max-w-56 break-words text-xs text-muted">{[o.reason, o.note].filter(Boolean).join(" — ")}</p>}
    </div>
  );
}

export default function QuestionsPage() {
  const { t } = useTranslation();
  const f = useFormat();
  const [koc, setKoc] = useState("");
  const [durum, setDurum] = useState("");
  const [gun, setGun] = useState(30);
  const [sadeceOlumsuz, setSadeceOlumsuz] = useState(false);

  // Koç listesi için hesaplar (süzgeç seçenekleri)
  const hesaplar = useQuery({ queryKey: ["admin", "users"], queryFn: ({ signal }) => api.adminUsers({ signal }) });
  const params = { user_id: koc, status: durum, rating: sadeceOlumsuz ? -1 : "", days: gun, limit: 200 };
  const sorular = useQuery({
    queryKey: ["admin", "questions", params],
    queryFn: ({ signal }) => api.adminQuestions(params, { signal }),
  });

  return (
    <div className="mx-auto max-w-6xl">
      <h1 className="mb-6 font-display text-4xl font-bold tracking-wide sm:text-5xl">{t("admin.questionsTitle")}</h1>

      <div className="mb-4 flex flex-wrap items-end gap-3">
        <label className="block text-sm">
          {t("admin.filterCoach")}
          <select value={koc} onChange={(e) => setKoc(e.target.value)} className={`${SEC} mt-1 block`}>
            <option value="">{t("admin.allCoaches")}</option>
            {(hesaplar.data ?? []).map((h) => <option key={h.id} value={h.id}>{h.username}</option>)}
          </select>
        </label>
        <label className="block text-sm">
          {t("admin.filterStatus")}
          <select value={durum} onChange={(e) => setDurum(e.target.value)} className={`${SEC} mt-1 block`}>
            <option value="">{t("admin.allStatuses")}</option>
            {DURUMLAR.map((d) => <option key={d} value={d}>{t(`admin.status_${d}`)}</option>)}
          </select>
        </label>
        <label className="block text-sm">
          {t("admin.filterDays")}
          <select value={gun} onChange={(e) => setGun(Number(e.target.value))} className={`${SEC} mt-1 block`}>
            {GUNLER.map((g) => <option key={g} value={g}>{t("admin.days", { count: g })}</option>)}
          </select>
        </label>
        <label className="flex h-10 items-center gap-2 text-sm">
          <input type="checkbox" checked={sadeceOlumsuz} onChange={(e) => setSadeceOlumsuz(e.target.checked)}
                 className="size-4 accent-[var(--accent)]" />
          {t("admin.onlyThumbsDown")}
        </label>
      </div>

      {sorular.isPending && <Loading rows={5} />}
      {sorular.isError && <ErrorBox error={sorular.error} onRetry={() => sorular.refetch()} />}
      {sorular.data && (sorular.data.length === 0
        ? <Empty>{t("admin.noQuestions")}</Empty>
        : (
          <div className="overflow-x-auto rounded-sm border border-line">
            <table className="w-full min-w-[48rem] text-left text-sm">
              <thead className="border-b border-line bg-panel text-muted">
                <tr>
                  {["colDate", "colCoach", "colQuestion", "colIntent", "colStatus", "colRating"].map((k) => (
                    <th key={k} scope="col" className="px-3 py-2 font-medium">{t(`admin.${k}`)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {sorular.data.map((o) => (
                  <tr key={o.id} className="border-b border-line align-top">
                    <td className="num whitespace-nowrap px-3 py-2.5">{f.tarih(o.created_at)}</td>
                    <td className="px-3 py-2.5">{o.username}</td>
                    <td className="max-w-md break-words px-3 py-2.5">{o.question}</td>
                    <td className="px-3 py-2.5 text-muted">{o.intent ?? "—"}</td>
                    <td className="px-3 py-2.5">{t(`admin.status_${o.status}`, { defaultValue: o.status })}</td>
                    <td className="px-3 py-2.5"><Puan o={o} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
    </div>
  );
}
