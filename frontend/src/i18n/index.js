import i18n from "i18next";
import { useMemo } from "react";
import { initReactI18next, useTranslation } from "react-i18next";

import { apiPut } from "../api/client";
import { olasilikMetni } from "../lib/olasilik";
import { countryName } from "./countries";
import en from "./en";
import tr from "./tr";

export const DILLER = ["tr", "en"];
const SOZLUK = { tr, en };
const YEREL = { tr: "tr-TR", en: "en-GB" };

// Öncelik: adresteki ?dil=en|tr, sonra kayıtlı tercih, sonra Türkçe
function baslangicDili() {
  try {
    const dil = new URLSearchParams(window.location.search).get("dil") || localStorage.getItem("koc-dil");
    if (DILLER.includes(dil)) return dil;
  } catch {
    /* depolama kapalı olabilir */
  }
  return "tr";
}

i18n.use(initReactI18next).init({
  resources: { tr: { translation: tr }, en: { translation: en } },
  lng: baslangicDili(),
  fallbackLng: "tr",
  nsSeparator: false,
  interpolation: { escapeValue: false }, // React zaten kaçışlıyor
});

document.documentElement.lang = i18n.language;

// Dili yalnız arayüze (ve tarayıcıya) uygular; sunucuya yazmaz. Giriş/`me` sonrası hesabın dili böyle gelir.
export function dilUygula(dil) {
  if (!DILLER.includes(dil)) return;
  i18n.changeLanguage(dil);
  document.documentElement.lang = dil;

  try {
    localStorage.setItem("koc-dil", dil);
  } catch {
    /* depolama kapalı olabilir */
  }
}

// Oturum.jsx girişli kullanıcıyı buraya bildirir; giriş sayfasında (kullanıcı yok) sunucuya yazılmaz
let girisliKullanici = false;
export const hesapDiliBagla = (girisli) => { girisliKullanici = Boolean(girisli); };

// Kullanıcının kendi seçimi: arayüze uygula, girişliyse hesabına da yaz
export function dilDegistir(dil) {
  dilUygula(dil);
  if (girisliKullanici) apiPut("/api/v2/auth/me/lang", { lang: dil }).catch(() => {});
}

// ---------------- dile göre biçimlendirme ----------------

function bicimleyici(dil) {
  const yerel = YEREL[dil] ?? YEREL.tr;
  const nf = (basamak) => new Intl.NumberFormat(yerel, { maximumFractionDigits: basamak });
  const uzunTarih = new Intl.DateTimeFormat(yerel, { day: "numeric", month: "short", year: "numeric" });
  const kisaTarih = new Intl.DateTimeFormat(yerel, { day: "numeric", month: "short" });

  return {
    euro(deger) {
      if (deger === null || deger === undefined) return "—";

      if (dil === "en") {
        if (deger >= 1e6) return `€${nf(1).format(deger / 1e6)}m`;
        if (deger >= 1e3) return `€${nf(0).format(deger / 1e3)}k`;
        return `€${nf(0).format(deger)}`;
      }

      if (deger >= 1e6) return `${nf(1).format(deger / 1e6)} mn €`;
      if (deger >= 1e3) return `${nf(0).format(deger / 1e3)} bin €`;
      return `${nf(0).format(deger)} €`;
    },
    tarih: (iso) => (iso ? uzunTarih.format(new Date(iso)) : "—"),
    gunAy: (iso) => (iso ? kisaTarih.format(new Date(iso)) : "—"),
    ondalik: (deger, basamak = 2) => (deger === null || deger === undefined ? "—" : nf(basamak).format(deger)),
    // Türkçede yüzde işareti önde (%46), İngilizcede sonda (46%)
    yuzde: (deger) => (deger === null || deger === undefined ? "—" : dil === "en" ? `${nf(0).format(deger)}%` : `%${nf(0).format(deger)}`),
    olasilik: (p) => olasilikMetni(p, dil),
    sayi: (deger) => (deger === null || deger === undefined ? "—" : nf(0).format(deger)),
    ulke: (ad) => countryName(ad, dil) ?? "—",
    // FotMob dönüş tahmini İngilizce gelir: "Early November 2026" → "Kasım başı 2026"
    donus(metin) {
      const eslesme = /^(Early|Mid|Late)\s+([A-Za-z]+)\s+(\d{4})$/.exec(metin ?? "");
      const ay = eslesme ? INGILIZCE_AYLAR.indexOf(eslesme[2].toLowerCase()) : -1;
      if (dil === "en" || ay < 0) return DONUS_SABIT[dil]?.[metin] ?? metin;
      const ayAdi = new Intl.DateTimeFormat(yerel, { month: "long" }).format(new Date(2000, ay, 1));
      return `${ayAdi} ${DONEM[eslesme[1]]} ${eslesme[3]}`;
    },
  };
}

const INGILIZCE_AYLAR = ["january", "february", "march", "april", "may", "june", "july", "august",
                         "september", "october", "november", "december"];
const DONEM = { Early: "başı", Mid: "ortası", Late: "sonu" };
const DONUS_SABIT = { tr: { Doubtful: "Maça çıkması şüpheli", Unknown: "Belli değil" } };

// Sayfalarda: const f = useFormat(); f.euro(1200000)
export function useFormat() {
  const { i18n: aktif } = useTranslation();
  return useMemo(() => bicimleyici(aktif.language), [aktif.language]);
}

// "Beklenen asist (xA)" → "beklenen asist (xA)": kısaltmalar bozulmasın diye sadece ilk harf
function ilkHarfKucuk(metin) {
  return metin.charAt(0).toLocaleLowerCase() + metin.slice(1);
}

// Futbol terimleri (pozisyon, istatistik, turnuva...): anahtarlarında '.' ve ':' geçtiği
// için i18next yerine doğrudan sözlük nesnesinden okunur.
export function useDomain() {
  const { i18n: aktif } = useTranslation();
  const d = (SOZLUK[aktif.language] ?? tr).domain;

  return useMemo(() => ({
    ...d,
    positionName: (o) => d.subPosition[o.sub_position] ?? d.position[o.position] ?? "—",
    competitionName: (ref, yedek) => d.competition[ref] ?? yedek ?? ref?.replace(/^(tm|fotmob):/, "") ?? "—",
    statName: (anahtar) => d.stat[anahtar] ?? anahtar,
    footName: (ayak) => d.foot[ayak?.toLowerCase()] ?? "—",
    // Rol adı otomatik rol tanımından: taban ad + öne çıkan iki istatistik
    roleName: (grup, rol) => {
      if (!rol) return null;
      if (grup === "Goalkeeper" || rol.goalkeeper) return d.roleBase.Goalkeeper;
      const taban = d.roleBase[`${grup}|${rol.side}`] ?? grup;
      const ozellik = (rol.traits ?? []).map((k) => ilkHarfKucuk(d.stat[k] ?? k)).join(", ");
      return ozellik ? `${taban} (${ozellik})` : taban;
    },
    // Sınıflandırılmış sakatlık → okunur ad; sınıflandırılamadıysa Transfermarkt metni
    injuryName: (i) => {
      if (i.category === "illness") return d.illness;
      if (!i.body_part || (i.body_part === "general" && i.category === "unknown")) {
        return i.injury_raw === "unknown injury" ? d.injuryUnknown : i.injury_raw;
      }
      const bolge = i.body_part === "general" ? null : d.bodyPart[i.body_part];
      // "Aşil tendonu (tendon)" gibi tekrarlardan kaçın
      const tekrar = i.body_part === "achilles" && i.category === "tendon";
      const tur = i.category && i.category !== "unknown" && !tekrar ? d.injuryCategory[i.category] : null;
      if (bolge && tur) return `${bolge} (${tur})`;
      return bolge ?? (tur ? tur.charAt(0).toLocaleUpperCase() + tur.slice(1) : i.injury_raw);
    },
  }), [d]);
}

export default i18n;
