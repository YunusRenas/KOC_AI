// Transfermarkt / FotMob ülke adı (İngilizce) → ISO 3166 kodu.
// Görünen ad tarayıcının Intl.DisplayNames'inden seçili dilde alınır; tek tablo her dile yeter.
const ISO = {
  Afghanistan: "AF", Albania: "AL", Algeria: "DZ", Andorra: "AD", Angola: "AO",
  "Antigua and Barbuda": "AG", Argentina: "AR", Armenia: "AM", Aruba: "AW", Australia: "AU",
  Austria: "AT", Azerbaijan: "AZ", Bahrain: "BH", Bangladesh: "BD", Barbados: "BB",
  Belarus: "BY", Belgium: "BE", Belize: "BZ", Benin: "BJ", Bermuda: "BM", Bhutan: "BT",
  Bolivia: "BO", Bonaire: "BQ", "Bosnia and Herzegovina": "BA", "Bosnia-Herzegovina": "BA",
  Botswana: "BW", Brazil: "BR", "Brunei Darussalam": "BN", Bulgaria: "BG", "Burkina Faso": "BF",
  Burundi: "BI", Cambodia: "KH", Cameroon: "CM", Canada: "CA", "Cape Verde": "CV",
  "Central African Republic": "CF", "Central African Rep.": "CF", Chad: "TD", Chile: "CL", China: "CN", "Chinese Taipei": "TW",
  Colombia: "CO", Comoros: "KM", Congo: "CG", "Costa Rica": "CR", "Cote d'Ivoire": "CI",
  "Ivory Coast": "CI", Croatia: "HR", Cuba: "CU", Curacao: "CW", Cyprus: "CY",
  "Czech Republic": "CZ", Czechia: "CZ", Denmark: "DK", "Dominican Republic": "DO",
  "DR Congo": "CD", Ecuador: "EC", Egypt: "EG", "El Salvador": "SV", "Equatorial Guinea": "GQ",
  Eritrea: "ER", Estonia: "EE", Ethiopia: "ET", "Faroe Islands": "FO", Fiji: "FJ", Finland: "FI",
  France: "FR", "French Guiana": "GF", Gabon: "GA", Georgia: "GE", Germany: "DE", Ghana: "GH",
  Gibraltar: "GI", Greece: "GR", Grenada: "GD", Guadeloupe: "GP", Guatemala: "GT", Guinea: "GN",
  "Guinea-Bissau": "GW", Guyana: "GY", Haiti: "HT", Honduras: "HN", Hongkong: "HK",
  "Hong Kong": "HK", Hungary: "HU", Iceland: "IS", India: "IN", Indonesia: "ID", Iran: "IR",
  Iraq: "IQ", Ireland: "IE", Israel: "IL", Italy: "IT", Jamaica: "JM", Japan: "JP", Jordan: "JO",
  Kazakhstan: "KZ", Kenya: "KE", "Korea, North": "KP", "Korea, South": "KR", "South Korea": "KR",
  Kosovo: "XK", Kyrgyzstan: "KG", Laos: "LA", Latvia: "LV", Lebanon: "LB", Liberia: "LR",
  Libya: "LY", Liechtenstein: "LI", Lithuania: "LT", Luxembourg: "LU", Macao: "MO",
  Madagascar: "MG", Malawi: "MW", Malaysia: "MY", Maldives: "MV", Mali: "ML", Malta: "MT",
  Martinique: "MQ", Mauritania: "MR", Mauritius: "MU", Mexico: "MX", Moldova: "MD", Monaco: "MC",
  Mongolia: "MN", Montenegro: "ME", Montserrat: "MS", Morocco: "MA", Mozambique: "MZ",
  Myanmar: "MM", Namibia: "NA", Netherlands: "NL", "New Caledonia": "NC", Neukaledonien: "NC",
  "New Zealand": "NZ", Nicaragua: "NI", Niger: "NE", Nigeria: "NG", "North Macedonia": "MK",
  Norway: "NO", Oman: "OM", Pakistan: "PK", Palestine: "PS", Panama: "PA",
  "Papua New Guinea": "PG", Paraguay: "PY", Peru: "PE", Philippines: "PH", Poland: "PL",
  Portugal: "PT", "Puerto Rico": "PR", Qatar: "QA", "Réunion": "RE", Romania: "RO", Russia: "RU",
  Rwanda: "RW", "Saint-Martin": "MF", "San Marino": "SM", "Sao Tome and Principe": "ST",
  "Saudi Arabia": "SA", Senegal: "SN", Serbia: "RS", Seychelles: "SC", "Sierra Leone": "SL",
  Singapore: "SG", "Sint Maarten": "SX", Slovakia: "SK", Slovenia: "SI", Somalia: "SO",
  "South Africa": "ZA", "Southern Sudan": "SS", "South Sudan": "SS", Spain: "ES",
  "Sri Lanka": "LK", "St. Kitts & Nevis": "KN", "St. Lucia": "LC", "St. Vincent & Grenadinen": "VC",
  Sudan: "SD", Suriname: "SR", Sweden: "SE", Switzerland: "CH", Syria: "SY", Tahiti: "PF",
  Tajikistan: "TJ", Tanzania: "TZ", Thailand: "TH", "The Gambia": "GM", Gambia: "GM",
  "Timor-Leste": "TL", Togo: "TG", "Trinidad and Tobago": "TT", Tunisia: "TN", Turkey: "TR",
  "Türkiye": "TR", Turkiye: "TR", Turkmenistan: "TM", Uganda: "UG", Ukraine: "UA", "United Arab Emirates": "AE",
  "United States": "US", USA: "US", Uruguay: "UY", Uzbekistan: "UZ", Vanuatu: "VU",
  Venezuela: "VE", Vietnam: "VN", Yemen: "YE", Zambia: "ZM", Zimbabwe: "ZW",
};

// Intl.DisplayNames'in bilmediği futbol ülkeleri (Birleşik Krallık'ın dört federasyonu)
const OZEL = {
  England: { tr: "İngiltere", en: "England" },
  Scotland: { tr: "İskoçya", en: "Scotland" },
  Wales: { tr: "Galler", en: "Wales" },
  "Northern Ireland": { tr: "Kuzey İrlanda", en: "Northern Ireland" },
};

// Tarayıcı adının futbolda alışılmış adla uyuşmadığı ülkeler (ISO koduna göre)
const KOD_OZEL = {
  CI: { tr: "Fildişi Sahili", en: "Ivory Coast" },
  CD: { tr: "Demokratik Kongo", en: "DR Congo" },
  CG: { tr: "Kongo", en: "Congo" },
};

const onbellek = {};

function gorunenAdlar(dil) {
  if (!onbellek[dil]) {
    try {
      onbellek[dil] = new Intl.DisplayNames([dil], { type: "region" });
    } catch {
      onbellek[dil] = null;
    }
  }

  return onbellek[dil];
}

export function countryName(ad, dil) {
  if (!ad) return null;
  if (OZEL[ad]) return OZEL[ad][dil] ?? OZEL[ad].en;

  const kod = ISO[ad];

  if (!kod) return ad; // bilinmeyen ad olduğu gibi gösterilir
  if (KOD_OZEL[kod]) return KOD_OZEL[kod][dil] ?? KOD_OZEL[kod].en;

  try {
    return gorunenAdlar(dil)?.of(kod) ?? ad;
  } catch {
    return ad;
  }
}

export const _ISO_TABLOSU = ISO; // test için
