import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { useTranslation } from "react-i18next";

import { api } from "../../api/client";
import { Empty, ErrorBox, Loading, Panel } from "../../components/ui";
import { useFormat } from "../../i18n";

const SAAT = 3600 * 1000;
const GUN = 24 * SAAT;

// Uyarı: iş başarısız/kısmi bitti ya da belirtilen süreden eski
function uyariMi(kart, sinirMs) {
  if (!kart) return true;
  if (kart.durum === "failed" || kart.durum === "partial") return true;
  return !kart.at || Date.now() - new Date(kart.at).getTime() > sinirMs;
}

function bayt(n) {
  if (!n) return "0 GB";
  return `${(n / 1024 ** 3).toFixed(1)} GB`;
}

function Kart({ baslik, uyari, children }) {
  return (
    <div className={clsx("rounded-sm border bg-panel p-4", uyari ? "border-warn" : "border-line")}>
      <h2 className="mb-2 text-sm text-muted">{baslik}</h2>
      {children}
    </div>
  );
}

function IsKarti({ baslik, kart, sinirMs, ek }) {
  const { t, i18n } = useTranslation();
  const uyari = uyariMi(kart, sinirMs);
  const zaman = kart?.at ? new Date(kart.at).toLocaleString(i18n.language === "en" ? "en-GB" : "tr-TR", { dateStyle: "medium", timeStyle: "short" }) : null;

  return (
    <Kart baslik={baslik} uyari={uyari}>
      {kart ? (
        <>
          <p className={clsx("text-lg font-semibold", uyari && "text-warn")}>{zaman ?? t("common.none")}</p>
          <p className="text-sm">{t(`admin.sysStatus_${kart.durum}`, { defaultValue: kart.durum })}</p>
          {ek}
        </>
      ) : (
        <p className="text-lg font-semibold text-warn">{t("admin.sysNever")}</p>
      )}
    </Kart>
  );
}

export default function SystemPage() {
  const { t } = useTranslation();
  const f = useFormat();
  const q = useQuery({ queryKey: ["admin", "system"], queryFn: ({ signal }) => api.adminSystem({ signal }), refetchInterval: 60_000 });
  const d = q.data;

  return (
    <div className="mx-auto max-w-6xl">
      <h1 className="mb-6 font-display text-4xl font-bold tracking-wide sm:text-5xl">{t("admin.systemTitle")}</h1>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={q.refetch} />}
      {d && (
        <>
          <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <IsKarti baslik={t("admin.sysDelivery")} kart={d.gonderim} sinirMs={8 * GUN}
              ek={d.gonderim && (
                <dl className="mt-2 space-y-0.5 break-all text-xs text-muted">
                  <div>{t("admin.sysScanDate")}: {d.gonderim.tarama_tarihi ?? t("common.none")}</div>
                  <div>{t("admin.sysCommit")}: {d.gonderim.kod_commit ?? t("common.none")}</div>
                </dl>
              )} />
            <IsKarti baslik={t("admin.sysLight")} kart={d.hafif} sinirMs={GUN} />
            <IsKarti baslik={t("admin.sysBackup")} kart={d.yedek} sinirMs={Infinity} />
            <Kart baslik={t("admin.sysDisk")} uyari={d.disk.yuzde >= 90}>
              <p className="text-lg font-semibold">{f.yuzde(d.disk.yuzde)}</p>
              <p className="text-sm text-muted">{t("admin.sysDiskDetail", { free: bayt(d.disk.bos), total: bayt(d.disk.toplam) })}</p>
            </Kart>
            <Kart baslik={t("admin.sysAccounts")}>
              <p className="text-lg font-semibold">{f.sayi(d.aktif_hesap)}</p>
            </Kart>
            <Kart baslik={t("admin.sysErrors24")} uyari={d.hatalar_24s > 0}>
              <p className={clsx("text-lg font-semibold", d.hatalar_24s > 0 && "text-warn")}>{f.sayi(d.hatalar_24s)}</p>
            </Kart>
          </div>

          <Panel title={t("admin.sysRecentErrors")}>
            {d.son_hatalar.length === 0 ? (
              <Empty>{t("admin.sysNoErrors")}</Empty>
            ) : (
              <ul className="space-y-1">
                {d.son_hatalar.map((satir, i) => (
                  <li key={i} className="break-words rounded-sm bg-panel px-3 py-2 font-mono text-xs">{satir}</li>
                ))}
              </ul>
            )}
          </Panel>
        </>
      )}
    </div>
  );
}
