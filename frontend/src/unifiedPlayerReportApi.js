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

export async function getPlayerReportHealth() {
  return apiGet("/api/v1/unified/player-report/health");
}

export async function searchPlayersForReport(keyword = "", limit = 50) {
  const safeKeyword = encodeQuery(keyword);

  if (safeKeyword) {
    return apiGet(`/api/v1/unified/player-report/search?keyword=${safeKeyword}&limit=${limit}`);
  }

  return apiGet(`/api/v1/unified/player-report/search?limit=${limit}`);
}

export async function getPlayerScoutReport(playerId) {
  return apiGet(`/api/v1/unified/player-report/${playerId}`);
}