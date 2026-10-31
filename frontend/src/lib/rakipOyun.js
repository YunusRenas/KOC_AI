// Rakip oyun yapısı (8.7b): API'nin döndürdüğü anahtarlar ve panel metin anahtarları (opponent.play.*)

export const NOT_YONLERI = ["forward", "back", "left", "right"];

export const SINYALLER = ["dribbled_past", "dispossessed", "aerial_lost", "ground_lost"];

export const GRUPLAR = ["GK", "DEF", "MID", "ATT"];

export const PANEL_ANAHTARLARI = [
  "title", "shapeTitle", "zonesTitle", "playmakersTitle", "weakLinksTitle",
  "basedOn", "touchNote", "noStats", "noTouches", "noXi", "noPlaymakers", "noWeakLinks",
  "lanes.left", "lanes.center", "lanes.right", "thirds.own", "thirds.middle", "thirds.final",
  "lanesLabel", "thirdsLabel", "colPlayer", "colMinutes", "colChances", "colFinalThird", "colXa",
  "colPassPct", "colPassShare", "weakNote", "seasonMinutes", "shapeAria", "zonesAria", "legendPaper", "legendReal",
];
