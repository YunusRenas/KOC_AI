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

export async function getDataExpansionHealth() {
  return apiGet("/api/v1/unified/data-expansion/health");
}

export async function getDataExpansionSummary() {
  return apiGet("/api/v1/unified/data-expansion/summary");
}

export async function runDataExpansionProfile(profile = "pilot") {
  return apiPost(
    `/api/v1/unified/data-expansion/run?profile=${encodeURIComponent(profile)}`
  );
}

export async function runCustomDataExpansion(coreLimit = 10000, appearancesLimit = 50000) {
  return apiPost(
    `/api/v1/unified/data-expansion/run-custom?core_limit=${coreLimit}&appearances_limit=${appearancesLimit}`
  );
}