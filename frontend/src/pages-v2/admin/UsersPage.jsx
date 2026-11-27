import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, KeyRound, Lock, LockOpen, Trash2, UserPlus, X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../../api/client";
import { useOturum } from "../../auth/Oturum";
import { Empty, ErrorBox, Loading, Panel } from "../../components/ui";
import { useFormat } from "../../i18n";

const GIRDI = "h-10 rounded-sm border border-line-strong bg-panel px-3 focus:border-accent focus:outline-none";
const DUGME = "inline-flex h-8 items-center gap-1.5 whitespace-nowrap rounded-sm border border-line px-2.5 text-sm text-muted hover:border-line-strong hover:text-text disabled:opacity-50";
const HATA_ANAHTARLARI = ["invalid_username", "invalid_role", "username_taken", "user_not_found", "cannot_remove_self",
                          "cannot_remove_last_admin", "confirm_mismatch", "cannot_reset_self"];

// API hata kodunu seçili dildeki mesaja çevirir; bilinmeyen kod genel mesaja düşer
function useHataMetni() {
  const { t } = useTranslation();
  return (h) => {
    if (h?.status === 0) return t("common.networkError");
    return HATA_ANAHTARLARI.includes(h?.message) ? t(`admin.${h.message}`) : t("admin.genericError");
  };
}

// Geçici şifre yalnız bileşen durumunda tutulur; kapatılınca ya da sayfadan çıkılınca silinir
function GeciciSifre({ ad, sifre, onKapat }) {
  const { t } = useTranslation();
  const [durum, setDurum] = useState(null);

  async function kopyala() {
    try {
      await navigator.clipboard.writeText(sifre);
      setDurum("ok");
    } catch {
      setDurum("hata");   // pano yok ya da izin verilmedi: şifre seçilebilir kalır
    }
  }

  return (
    <div role="status" className="mb-4 rounded-sm border border-accent/60 bg-accent-soft px-4 py-3">
      <div className="flex items-start justify-between gap-3">
        <p className="font-medium">{t("admin.tempPasswordTitle", { name: ad })}</p>
        <button type="button" onClick={onKapat} aria-label={t("admin.dismiss")} title={t("admin.dismiss")}
                className="grid size-6 shrink-0 place-items-center rounded-sm text-muted hover:text-text">
          <X className="size-4" aria-hidden />
        </button>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <code className="select-all break-all rounded-sm bg-bg px-3 py-1.5 font-mono text-lg tracking-wider">{sifre}</code>
        <button type="button" onClick={kopyala} className={DUGME}>
          {durum === "ok" ? <Check className="size-4" aria-hidden /> : <Copy className="size-4" aria-hidden />}
          {durum === "ok" ? t("admin.copied") : t("admin.copy")}
        </button>
      </div>
      {durum === "hata" && <p className="mt-2 text-sm text-warn">{t("admin.copyFailed")}</p>}
      <p className="mt-2 text-sm text-muted">{t("admin.tempPasswordHint")}</p>
    </div>
  );
}

function YeniHesap({ onOlustu }) {
  const { t } = useTranslation();
  const hataMetni = useHataMetni();
  const [ad, setAd] = useState("");
  const [rol, setRol] = useState("koc");
  const olustur = useMutation({
    mutationFn: () => api.adminUserCreate(ad.trim(), rol),
    onSuccess: (cevap) => { setAd(""); onOlustu(cevap); },
  });

  return (
    <Panel title={t("admin.newAccount")} className="mb-4">
      <form onSubmit={(e) => { e.preventDefault(); olustur.mutate(); }} className="flex flex-wrap items-end gap-3">
        <label className="block min-w-0 flex-1 basis-40 text-sm">
          {t("admin.colName")}
          <input value={ad} onChange={(e) => setAd(e.target.value)} maxLength={40} required autoComplete="off"
                 className={`${GIRDI} mt-1 w-full`} />
        </label>
        <label className="block text-sm">
          {t("admin.colRole")}
          <select value={rol} onChange={(e) => setRol(e.target.value)} className={`${GIRDI} mt-1 block`}>
            <option value="koc">{t("admin.role_koc")}</option>
            <option value="yonetici">{t("admin.role_yonetici")}</option>
          </select>
        </label>
        <button type="submit" disabled={olustur.isPending || !ad.trim()}
                className="inline-flex h-10 items-center gap-2 rounded-sm bg-accent px-4 font-medium text-accent-ink hover:brightness-110 disabled:opacity-60">
          <UserPlus className="size-4" aria-hidden /> {t("admin.create")}
        </button>
      </form>
      {olustur.isError && <p role="alert" className="mt-3 text-sm text-danger">{hataMetni(olustur.error)}</p>}
    </Panel>
  );
}

// Kullanıcı adı aynen yazılana dek düğme kapalı
// Hata olursa da liste tazelenir (hesap araya girip silinmiş/değişmiş olabilir)
function SilmeOnayi({ hesap, onKapat, onSilindi, onHata }) {
  const { t } = useTranslation();
  const hataMetni = useHataMetni();
  const [yazilan, setYazilan] = useState("");
  const sil = useMutation({
    mutationFn: () => api.adminUserDelete(hesap.id, yazilan),
    onSuccess: onSilindi,
    onError: onHata,
  });

  return (
    <form role="alertdialog" aria-label={t("admin.deleteTitle", { name: hesap.username })}
          onSubmit={(e) => { e.preventDefault(); if (yazilan === hesap.username) sil.mutate(); }}
          className="mb-4 rounded-sm border border-danger/50 bg-danger/10 px-4 py-3">
      <p className="font-medium">{t("admin.deleteTitle", { name: hesap.username })}</p>
      <p className="mt-1 text-sm text-muted">{t("admin.deleteHint")}</p>
      <div className="mt-3 flex flex-wrap items-end gap-3">
        <label className="block min-w-0 flex-1 basis-40 text-sm">
          {t("admin.deleteConfirmLabel")}
          <input value={yazilan} onChange={(e) => setYazilan(e.target.value)} autoFocus autoComplete="off"
                 className={`${GIRDI} mt-1 w-full`} />
        </label>
        <button type="submit" disabled={yazilan !== hesap.username || sil.isPending}
                className="inline-flex h-10 items-center gap-2 rounded-sm bg-danger px-4 font-medium text-white hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40">
          <Trash2 className="size-4" aria-hidden /> {t("admin.deleteConfirm")}
        </button>
        <button type="button" onClick={onKapat} className="h-10 px-2 text-sm text-muted hover:text-text">{t("admin.cancel")}</button>
      </div>
      {sil.isError && <p role="alert" className="mt-3 text-sm text-danger">{hataMetni(sil.error)}</p>}
    </form>
  );
}

function Satir({ h, ben, onEylem, onSilIste, bekliyor }) {
  const { t } = useTranslation();
  const f = useFormat();
  const kendi = h.id === ben?.id;

  return (
    <tr className="border-b border-line align-middle">
      <td className="px-3 py-2.5 font-medium">
        {h.username}
        {kendi && <span className="ml-2 text-xs text-muted">({t("admin.you")})</span>}
        {h.must_change_password && <span className="mt-0.5 block text-xs text-warn">{t("admin.mustChange")}</span>}
      </td>
      <td className="px-3 py-2.5">{t(`admin.role_${h.role}`)}</td>
      <td className="px-3 py-2.5">
        <span className={h.is_active ? "text-text" : "text-danger"}>{h.is_active ? t("admin.active") : t("admin.closed")}</span>
      </td>
      <td className="num whitespace-nowrap px-3 py-2.5">{h.last_login_at ? f.tarih(h.last_login_at) : <span className="text-muted">{t("admin.never")}</span>}</td>
      <td className="px-3 py-2.5">
        <div role="group" aria-label={t("admin.actionsFor", { name: h.username })} className="flex gap-2">
          {!kendi && (h.is_active
            ? <button type="button" disabled={bekliyor} onClick={() => onEylem("close", h)} className={DUGME}><Lock className="size-3.5" aria-hidden />{t("admin.close")}</button>
            : <button type="button" disabled={bekliyor} onClick={() => onEylem("open", h)} className={DUGME}><LockOpen className="size-3.5" aria-hidden />{t("admin.open")}</button>)}
          {/* Kendi şifresini buradan sıfırlayan yönetici kilitlenir: kendi şifresi /sifre'den değişir */}
          {!kendi && (
            <button type="button" disabled={bekliyor} onClick={() => onEylem("reset", h)} className={DUGME}><KeyRound className="size-3.5" aria-hidden />{t("admin.resetPassword")}</button>
          )}
          {!kendi && (
            <button type="button" onClick={() => onSilIste(h)} className={`${DUGME} hover:border-danger hover:text-danger`}>
              <Trash2 className="size-3.5" aria-hidden />{t("admin.deletePermanently")}
            </button>
          )}
        </div>
      </td>
    </tr>
  );
}

export default function UsersPage() {
  const { t } = useTranslation();
  const hataMetni = useHataMetni();
  const qc = useQueryClient();
  const { kullanici } = useOturum();
  const liste = useQuery({ queryKey: ["admin", "users"], queryFn: ({ signal }) => api.adminUsers({ signal }) });
  const [sifre, setSifre] = useState(null);      // { ad, deger }: yalnız bellekte
  const [silinecek, setSilinecek] = useState(null);

  const yenile = () => qc.invalidateQueries({ queryKey: ["admin", "users"] });
  const eylem = useMutation({
    mutationFn: ({ tur, h }) => (tur === "close" ? api.adminUserClose(h.id) : tur === "open" ? api.adminUserOpen(h.id) : api.adminUserReset(h.id)),
    onSuccess: (cevap, { tur, h }) => {
      if (tur === "reset") setSifre({ ad: h.username, deger: cevap.temp_password });
      yenile();
    },
  });

  return (
    <div className="mx-auto max-w-5xl">
      <h1 className="mb-6 font-display text-4xl font-bold tracking-wide sm:text-5xl">{t("admin.usersTitle")}</h1>

      {sifre && <GeciciSifre ad={sifre.ad} sifre={sifre.deger} onKapat={() => setSifre(null)} />}
      <YeniHesap onOlustu={(c) => { setSifre({ ad: c.user.username, deger: c.temp_password }); yenile(); }} />
      {silinecek && (
        <SilmeOnayi key={silinecek.id} hesap={silinecek} onKapat={() => setSilinecek(null)}
                    onSilindi={() => { setSilinecek(null); yenile(); }} onHata={yenile} />
      )}
      {eylem.isError && <p role="alert" className="mb-3 text-sm text-danger">{hataMetni(eylem.error)}</p>}

      {liste.isPending && <Loading rows={4} />}
      {liste.isError && <ErrorBox error={liste.error} onRetry={() => liste.refetch()} />}
      {liste.data && (liste.data.length === 0
        ? <Empty>{t("admin.empty")}</Empty>
        : (
          <div className="overflow-x-auto rounded-sm border border-line">
            <table className="w-full min-w-[40rem] text-left text-sm">
              <thead className="border-b border-line bg-panel text-muted">
                <tr>
                  {["colName", "colRole", "colStatus", "colLastLogin", "colActions"].map((k) => (
                    <th key={k} scope="col" className="px-3 py-2 font-medium">{t(`admin.${k}`)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {liste.data.map((h) => (
                  <Satir key={h.id} h={h} ben={kullanici} bekliyor={eylem.isPending}
                         onEylem={(tur, hesap) => { setSifre(null); eylem.mutate({ tur, h: hesap }); }}
                         onSilIste={(hesap) => { setSifre(null); setSilinecek(hesap); }} />
                ))}
              </tbody>
            </table>
          </div>
        ))}
    </div>
  );
}
