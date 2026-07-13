const API_BASE_URL = "http://127.0.0.1:8000";

async function apiGet(path) {
  const response = await fetch(`${API_BASE_URL}${path}`);

  let data = null;

  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const message = data?.message || data?.detail || `API GET hatası: ${response.status}`;
    throw new Error(message);
  }

  return data;
}

function encodeQuery(value) {
  return encodeURIComponent(value || "");
}

export async function getUnifiedGlobalHealth() {
  return apiGet("/api/v1/unified/global/health");
}

export async function getUnifiedGlobalSummary() {
  return apiGet("/api/v1/unified/global/summary");
}

export async function searchUnifiedGlobalPlayers(keyword, limit = 50) {
  const safeKeyword = encodeQuery(keyword);
  return apiGet(`/api/v1/unified/global/players/search?keyword=${safeKeyword}&limit=${limit}`);
}

export async function getUnifiedGlobalPlayerProfile(playerId) {
  return apiGet(`/api/v1/unified/global/players/${playerId}`);
}

export async function getTopMarketValuePlayers(limit = 50) {
  return apiGet(`/api/v1/unified/global/players/top-market-values?limit=${limit}`);
}

export async function getUnifiedGlobalSourceCoverage() {
  return apiGet("/api/v1/unified/global/sources/coverage");
}