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

export async function searchPlayersForReport(keyword = "", limit = 50, filterMode = "all") {
  const params = new URLSearchParams();

  if (keyword && keyword.trim() !== "") {
    params.append("keyword", keyword.trim());
  }

  params.append("limit", String(limit));
  params.append("filter_mode", filterMode || "all");

  return apiGet(`/api/v1/unified/player-report/search?${params.toString()}`);
}

export async function getPlayerScoutReport(playerId) {
  return apiGet(`/api/v1/unified/player-report/${playerId}`);
}