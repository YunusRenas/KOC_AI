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

export async function getTeamFitHealth() {
  return apiGet("/api/v1/unified/player-report/team-fit/health");
}

export async function getTeamFitWeightProfiles() {
  return apiGet("/api/v1/unified/player-report/team-fit/weight-profiles");
}

export async function searchTeamsForTeamFit(keyword = "", limit = 20) {
  const params = new URLSearchParams();

  if (keyword && keyword.trim() !== "") {
    params.append("keyword", keyword.trim());
  }

  params.append("limit", String(limit));

  return apiGet(`/api/v1/unified/player-report/team-fit/teams?${params.toString()}`);
}

export async function analyzeTeamFit({
  teamName = "",
  positionNeed = "",
  keyword = "",
  maxMarketValue = "",
  preferredAgeMax = "",
  weightProfileMode = "auto",
  limit = 30,
}) {
  const params = new URLSearchParams();

  if (teamName && teamName.trim() !== "") {
    params.append("team_name", teamName.trim());
  }

  if (positionNeed && positionNeed.trim() !== "") {
    params.append("position_need", positionNeed.trim());
  }

  if (keyword && keyword.trim() !== "") {
    params.append("keyword", keyword.trim());
  }

  if (maxMarketValue !== "" && maxMarketValue !== null && maxMarketValue !== undefined) {
    params.append("max_market_value", String(maxMarketValue));
  }

  if (preferredAgeMax !== "" && preferredAgeMax !== null && preferredAgeMax !== undefined) {
    params.append("preferred_age_max", String(preferredAgeMax));
  }

  if (weightProfileMode && weightProfileMode.trim() !== "") {
    params.append("weight_profile_mode", weightProfileMode.trim());
  }

  params.append("limit", String(limit));

  return apiGet(`/api/v1/unified/player-report/team-fit/analyze?${params.toString()}`);
}