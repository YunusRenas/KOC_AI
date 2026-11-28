// Tek API istemcisi. Geliştirmede /api, Vite tarafından FastAPI'ye yönlendirilir;
// başka bir sunucuya bağlanmak için derlemede VITE_API_URL verilebilir.
const BASE = import.meta.env.VITE_API_URL ?? "";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

// Oturum olayları: Oturum.jsx dinler. Giriş isteğinin kendi 401'i (yanlış şifre) olay sayılmaz.
const GIRIS_YOLU = "/api/v2/auth/login";

function oturumOlayi(yol, status, detay) {
  if (status === 401 && yol !== GIRIS_YOLU) window.dispatchEvent(new Event("koc:oturum-dustu"));
  if (status === 403 && detay === "password_change_required") window.dispatchEvent(new Event("koc:sifre-gerekli"));
}

function adres(yol, params) {
  const url = new URL(BASE + yol, window.location.origin);

  for (const [anahtar, deger] of Object.entries(params ?? {})) {
    if (deger !== undefined && deger !== null && deger !== "") {
      url.searchParams.set(anahtar, deger);
    }
  }

  return url;
}

export async function apiGet(yol, params, { signal } = {}) {
  let cevap;

  try {
    cevap = await fetch(adres(yol, params), { signal });
  } catch (hata) {
    if (hata.name === "AbortError") throw hata;
    // Mesaj arayüzde seçili dile göre gösterilir (status 0 = ağ hatası)
    throw new ApiError("network", 0);
  }

  if (!cevap.ok) {
    let detay = `HTTP ${cevap.status}`;

    try {
      const govde = await cevap.json();
      if (typeof govde.detail === "string") detay = govde.detail;
    } catch {
      /* gövde JSON değil */
    }

    oturumOlayi(yol, cevap.status, detay);
    throw new ApiError(detay, cevap.status);
  }

  return cevap.json();
}

async function hataKontrol(cevap, yol) {
  if (cevap.ok) return cevap.json();

  let detay = `HTTP ${cevap.status}`;

  try {
    const govde = await cevap.json();
    if (typeof govde.detail === "string") detay = govde.detail;
  } catch {
    /* gövde JSON değil */
  }

  oturumOlayi(yol, cevap.status, detay);
  throw new ApiError(detay, cevap.status);
}

async function gonder(method, yol, govde, { signal } = {}) {
  let cevap;

  try {
    cevap = await fetch(adres(yol), {
      method,
      headers: govde === undefined ? undefined : { "Content-Type": "application/json" },
      body: govde === undefined ? undefined : JSON.stringify(govde),
      signal,
    });
  } catch (hata) {
    if (hata.name === "AbortError") throw hata;
    throw new ApiError("network", 0);
  }

  return hataKontrol(cevap, yol);
}

export const apiPost = (yol, govde, opts) => gonder("POST", yol, govde, opts);
export const apiPut = (yol, govde, opts) => gonder("PUT", yol, govde, opts);
// DELETE gövdesi isteğe bağlı (kalıcı hesap silmede onay adı gövdede gider)
export const apiDelete = (yol, govde, opts) => gonder("DELETE", yol, govde, opts);

export const api = {
  searchPlayers: (filtre, opts) => apiGet("/api/v2/players/search", filtre, opts),
  player: (id, opts) => apiGet(`/api/v2/players/${id}`, null, opts),
  playerHistory: (id, opts) => apiGet(`/api/v2/players/${id}/history`, null, opts),
  playerMatches: (id, opts) => apiGet(`/api/v2/players/${id}/matches`, null, opts),
  playerProfile12m: (id, opts) => apiGet(`/api/v2/players/${id}/profile-12m`, null, opts),
  playerShots: (id, opts) => apiGet(`/api/v2/players/${id}/shots`, null, opts),
  playerMatchProfile: (id, opts) => apiGet(`/api/v2/players/${id}/match-profile`, null, opts),
  playerPhysicalMatches: (id, opts) => apiGet(`/api/v2/players/${id}/physical-matches`, { n: 5 }, opts),
  competitions: (opts) => apiGet("/api/v2/competitions", null, opts),
  dataHealth: (opts) => apiGet("/api/v2/data/health", null, opts),
  playerSimilar: (id, level, opts) => apiGet(`/api/v2/players/${id}/similar`, { limit: 8, level }, opts),
  recommend: (istek, opts) => apiPost("/api/v2/recommend", istek, opts),
  watchlist: (opts) => apiGet("/api/v2/watchlist", null, opts),
  watchlistIds: (opts) => apiGet("/api/v2/watchlist/ids", null, opts),
  watchlistSave: (id, note) => gonder("PUT", `/api/v2/watchlist/${id}`, { note: note ?? null }),
  watchlistRemove: (id) => gonder("DELETE", `/api/v2/watchlist/${id}`),
  searchClubs: (q, opts) => apiGet("/api/v2/clubs/search", { q, limit: 8 }, opts),
  opponent: (id, last, opts) => apiGet(`/api/v2/opponent/${id}`, { last }, opts),
  opponentPlay: (id, last, opts) => apiGet(`/api/v2/opponent/${id}/play`, { last }, opts),
  opponentPhysical: (id, mine, opts) => apiGet(`/api/v2/opponent/${id}/physical`, mine ? { mine } : null, opts),
  predict: (home, away, opts) => apiGet("/api/v2/match/predict", { home, away }, opts),
  tactics: (id, params, opts) => apiGet(`/api/v2/tactics/${id}`, params, opts),
  tacticsLineup: (own, params, opts) => apiGet(`/api/v2/tactics/lineup/${own}`, params, opts),
  tacticsRules: (opts) => apiGet("/api/v2/tactics/rules", null, opts),
  assistantAsk: (question, context) => apiPost("/api/v2/assistant/ask", { question, context }),
  assistantFeedback: (govde) => apiPost("/api/v2/assistant/feedback", govde),
  assistantStats: (days, opts) => apiGet("/api/v2/assistant/stats", { days }, opts),
  adminUsers: (opts) => apiGet("/api/v2/admin/users", null, opts),
  adminUserCreate: (username, role) => apiPost("/api/v2/admin/users", { username, role }),
  adminUserClose: (id) => apiPost(`/api/v2/admin/users/${id}/close`),
  adminUserOpen: (id) => apiPost(`/api/v2/admin/users/${id}/open`),
  adminUserReset: (id) => apiPost(`/api/v2/admin/users/${id}/reset-password`),
  adminUserDelete: (id, confirmUsername) => apiDelete(`/api/v2/admin/users/${id}`, { confirm_username: confirmUsername }),
  adminSystem: (opts) => apiGet("/api/v2/admin/system", null, opts),
  adminQuestions: (params, opts) => apiGet("/api/v2/admin/questions", params, opts),
  briefing: (opts) => apiGet("/api/v2/briefing", null, opts),
  briefingUnread: (opts) => apiGet("/api/v2/briefing/unread", null, opts),
  briefingRead: (upto) => apiPost("/api/v2/briefing/read", { upto }),
  briefingMyClub: (clubId) => gonder("PUT", "/api/v2/briefing/my-club", { club_id: clubId ?? null }),
};
