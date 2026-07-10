const API_BASE_URL = "http://127.0.0.1:8000";

async function apiGet(path) {
  const response = await fetch(`${API_BASE_URL}${path}`);

  if (!response.ok) {
    throw new Error(`API GET hatası: ${response.status} - ${path}`);
  }

  return response.json();
}

async function apiPost(path) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
  });

  if (!response.ok) {
    throw new Error(`API POST hatası: ${response.status} - ${path}`);
  }

  return response.json();
}

export async function getSportmonksCacheSummary() {
  return apiGet("/sportmonks/cache/summary");
}

export async function getSportmonksLeagues(limit = 50) {
  return apiGet(`/sportmonks/cache/leagues?limit=${limit}`);
}

export async function getSportmonksTeams(limit = 50) {
  return apiGet(`/sportmonks/cache/teams?limit=${limit}`);
}

export async function searchSportmonksTeams(keyword, limit = 20) {
  const safeKeyword = encodeURIComponent(keyword);
  return apiGet(`/sportmonks/cache/teams/search?keyword=${safeKeyword}&limit=${limit}`);
}

export async function getSportmonksSyncLogs(limit = 20) {
  return apiGet(`/sportmonks/cache/sync-logs?limit=${limit}`);
}

export async function syncSportmonksCache() {
  return apiPost("/sportmonks/cache/sync");
}

export async function getSportmonksPlayerSummary() {
  return apiGet("/sportmonks/cache/players/summary");
}

export async function getSportmonksPlayers(limit = 50) {
  return apiGet(`/sportmonks/cache/players?limit=${limit}`);
}

export async function searchSportmonksPlayers(keyword, limit = 30) {
  const safeKeyword = encodeURIComponent(keyword);
  return apiGet(`/sportmonks/cache/players/search?keyword=${safeKeyword}&limit=${limit}`);
}

export async function getSportmonksPlayerDetail(externalPlayerId) {
  return apiGet(`/sportmonks/cache/players/${externalPlayerId}`);
}

export async function getSportmonksSquads(limit = 50) {
  return apiGet(`/sportmonks/cache/squads?limit=${limit}`);
}

export async function getSportmonksTeamSquad(externalTeamId, limit = 100) {
  return apiGet(`/sportmonks/cache/squads/team/${externalTeamId}?limit=${limit}`);
}

export async function syncSportmonksPlayersAndSquads(teamLimit = 3) {
  return apiPost(`/sportmonks/cache/players/sync?team_limit=${teamLimit}`);
}