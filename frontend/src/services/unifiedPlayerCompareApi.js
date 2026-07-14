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

export async function getCompareHealth() {
  return apiGet("/api/v1/unified/compare/health");
}

export async function searchCompareCandidates(keyword = "", limit = 50) {
  const safeKeyword = encodeQuery(keyword);

  if (safeKeyword) {
    return apiGet(`/api/v1/unified/compare/candidates?keyword=${safeKeyword}&limit=${limit}`);
  }

  return apiGet(`/api/v1/unified/compare/candidates?limit=${limit}`);
}

export async function getComparePlayerProfile(playerId) {
  return apiGet(`/api/v1/unified/compare/profile/${playerId}`);
}

export async function comparePlayers(player1Id, player2Id) {
  return apiGet(
    `/api/v1/unified/compare/compare?player_1_id=${player1Id}&player_2_id=${player2Id}`
  );
}