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

export async function getDataQualityHealth() {
  return apiGet("/api/v1/unified/data-quality/health");
}

export async function getBirthDateReport() {
  return apiGet("/api/v1/unified/data-quality/birth-date-report");
}

export async function getAgeCoverageReport() {
  return apiGet("/api/v1/unified/data-quality/age-coverage");
}

export async function getFullDataQualityReport() {
  return apiGet("/api/v1/unified/data-quality/full-report");
}

export async function repairBirthDates(sourceCode = "TRANSFERMARKT_KAGGLE", limit = 1000) {
  return apiPost(
    `/api/v1/unified/data-quality/repair-birth-dates?source_code=${encodeURIComponent(
      sourceCode
    )}&limit=${limit}`
  );
}