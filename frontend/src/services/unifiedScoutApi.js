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

function cleanParam(value) {
  if (value === null || value === undefined) {
    return "";
  }

  return String(value).trim();
}

function buildQuery(params) {
  const searchParams = new URLSearchParams();

  Object.entries(params).forEach(([key, value]) => {
    const cleanValue = cleanParam(value);

    if (cleanValue !== "") {
      searchParams.append(key, cleanValue);
    }
  });

  return searchParams.toString();
}

export async function getScoutHealth() {
  return apiGet("/api/v1/unified/scout/health");
}

export async function getScoutOptions() {
  return apiGet("/api/v1/unified/scout/options");
}

export async function searchScoutPlayers(filters = {}) {
  const query = buildQuery({
    keyword: filters.keyword,
    position: filters.position,
    nationality: filters.nationality,
    team: filters.team,
    preferred_foot: filters.preferredFoot,
    min_age: filters.minAge,
    max_age: filters.maxAge,
    min_market_value: filters.minMarketValue,
    max_market_value: filters.maxMarketValue,
    min_quality: filters.minQuality || 1,
    limit: filters.limit || 100,
  });

  return apiGet(`/api/v1/unified/scout/players/search?${query}`);
}

export async function getYoungTalents(filters = {}) {
  const query = buildQuery({
    max_age: filters.maxAge || 23,
    max_market_value: filters.maxMarketValue || 10000000,
    min_quality: filters.minQuality || 2,
    limit: filters.limit || 50,
  });

  return apiGet(`/api/v1/unified/scout/young-talents?${query}`);
}

export async function getValueOpportunities(filters = {}) {
  const query = buildQuery({
    min_age: filters.minAge || 18,
    max_age: filters.maxAge || 27,
    max_market_value: filters.maxMarketValue || 5000000,
    min_quality: filters.minQuality || 2,
    limit: filters.limit || 50,
  });

  return apiGet(`/api/v1/unified/scout/value-opportunities?${query}`);
}

export async function getPositionShortlist(filters = {}) {
  const query = buildQuery({
    position: filters.position || "Attack",
    max_age: filters.maxAge || 26,
    max_market_value: filters.maxMarketValue,
    min_quality: filters.minQuality || 2,
    limit: filters.limit || 50,
  });

  return apiGet(`/api/v1/unified/scout/position-shortlist?${query}`);
}