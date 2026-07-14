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

async function apiPost(path) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
  });

  let data = null;

  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const message = data?.message || data?.detail || `API POST hatası: ${response.status}`;
    throw new Error(message);
  }

  return data;
}

export async function getAppearancesHealth() {
  return apiGet("/api/v1/unified/transfermarkt/appearances/health");
}

export async function importAppearances(maxRows = 5000) {
  return apiPost(`/api/v1/unified/transfermarkt/appearances/import?max_rows=${maxRows}`);
}

export async function getAppearancesSummary() {
  return apiGet("/api/v1/unified/transfermarkt/appearances/summary");
}

export async function getTopGoalPlayers(limit = 50, season = "") {
  const seasonQuery = season ? `&season=${encodeURIComponent(season)}` : "";
  return apiGet(`/api/v1/unified/transfermarkt/appearances/top-goals?limit=${limit}${seasonQuery}`);
}

export async function getTopAssistPlayers(limit = 50, season = "") {
  const seasonQuery = season ? `&season=${encodeURIComponent(season)}` : "";
  return apiGet(`/api/v1/unified/transfermarkt/appearances/top-assists?limit=${limit}${seasonQuery}`);
}

export async function getTopMinutesPlayers(limit = 50, season = "") {
  const seasonQuery = season ? `&season=${encodeURIComponent(season)}` : "";
  return apiGet(`/api/v1/unified/transfermarkt/appearances/top-minutes?limit=${limit}${seasonQuery}`);
}

export async function getPlayerSeasonStats(playerId, limit = 30) {
  return apiGet(`/api/v1/unified/transfermarkt/appearances/player/${playerId}?limit=${limit}`);
}