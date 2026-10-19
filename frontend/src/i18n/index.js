import i18n from "i18next";
import { useMemo } from "react";
import { initReactI18next, useTranslation } from "react-i18next";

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

export function dilDegistir(dil) {
  i18n.changeLanguage(dil);
  document.documentElement.lang = dil;

  try {
    localStorage.setItem("koc-dil", dil);
  } catch {
    /* depolama kapalı olabilir */
  }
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
    sayi: (deger) => (deger === null || deger === undefined ? "—" : nf(0).format(deger)),
    ulke: (ad) => countryName(ad, dil) ?? "—",
  };
}

// Sayfalarda: const f = useFormat(); f.euro(1200000)
export function useFormat() {
  const { i18n: aktif } = useTranslation();
  return useMemo(() => bicimleyici(aktif.language), [aktif.language]);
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
  }), [d]);
}

export default i18n;
