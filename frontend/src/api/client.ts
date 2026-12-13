import type {
  AssistantResponse,
  ChatTurn,
  DashboardSummary,
  DiagnosisReport,
  DiseasePrediction,
  LiveWeatherReading,
  RiskPrediction,
  TokenResponse,
  UserProfile,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");
const ACCESS_KEY = "croppulse_access_token";
const REFRESH_KEY = "croppulse_refresh_token";

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_KEY);
}

export function setTokens(access: string, refresh: string): void {
  localStorage.setItem(ACCESS_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

export function resolveApiUrl(path: string): string {
  if (!path) return "";
  if (path.startsWith("http://") || path.startsWith("https://") || path.startsWith("data:")) {
    return path;
  }
  return `${API_BASE}${path.startsWith("/") ? "" : "/"}${path}`;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function isTransientWakeError(err: unknown): boolean {
  if (!(err instanceof ApiError)) return true;
  return err.status === 408 || err.status === 502 || err.status === 503 || err.status === 504;
}

let inFlightWakePing: Promise<boolean> | null = null;

async function parseErrorMessage(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") return data.detail;
    if (typeof data?.detail?.message === "string") return data.detail.message;
    if (typeof data?.error?.message === "string") return data.error.message;
    if (typeof data?.message === "string") return data.message;
  } catch {
    // ignore JSON parse issues
  }
  return `Request failed (status ${res.status}). Please try again.`;
}

async function apiFetch<T>(path: string, init: RequestInit = {}, auth = true): Promise<T> {
  const headers = new Headers(init.headers || {});
  if (auth) {
    const token = getAccessToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }
  if (!(init.body instanceof FormData) && init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), 35000);
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
      signal: init.signal || controller.signal,
    });
  } finally {
    window.clearTimeout(timeoutId);
  }

  if (res.status === 401 && auth) {
    const refresh = localStorage.getItem(REFRESH_KEY);
    if (refresh) {
      const refRes = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
      });
      if (refRes.ok) {
        const refData: TokenResponse = await refRes.json();
        setTokens(refData.access_token, refData.refresh_token);
        headers.set("Authorization", `Bearer ${refData.access_token}`);
        const retry = await fetch(`${API_BASE}${path}`, { ...init, headers });
        if (retry.ok) return retry.json();
      }
    }
    clearTokens();
    window.dispatchEvent(new Event("croppulse:unauthorized"));
  }

  if (!res.ok) {
    throw new ApiError(res.status, await parseErrorMessage(res));
  }

  return res.json();
}

export const apiClient = {
  wakeUpServer(): Promise<boolean> {
    if (inFlightWakePing) return inFlightWakePing;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 25000);
    inFlightWakePing = fetch(`${API_BASE}/api/health`, { signal: controller.signal })
      .then((r) => r.ok)
      .catch(() => false)
      .finally(() => {
        window.clearTimeout(timer);
        inFlightWakePing = null;
      });
    return inFlightWakePing;
  },
  register(payload: {
    email: string;
    password: string;
    name: string;
    phone?: string;
    state?: string;
    district?: string;
  }) {
    return apiFetch<{ message: string }>(
      "/api/v1/auth/register",
      { method: "POST", body: JSON.stringify({ ...payload, role: "farmer" }) },
      false
    );
  },

  login(email: string, password: string) {
    return apiFetch<TokenResponse>(
      "/api/v1/auth/login",
      { method: "POST", body: JSON.stringify({ email, password }) },
      false
    );
  },

  logout() {
    const refresh_token = localStorage.getItem(REFRESH_KEY) || "";
    clearTokens();
    if (!refresh_token) return Promise.resolve({ message: "Logged out" });
    return apiFetch<{ message: string }>(
      "/api/v1/auth/logout",
      { method: "POST", body: JSON.stringify({ refresh_token }) },
      false
    ).catch(() => ({ message: "Logged out" }));
  },

  getProfile() {
    return apiFetch<UserProfile>("/api/v1/auth/me");
  },

  detectDisease(file: File, cropType?: string, notes?: string) {
    const form = new FormData();
    form.append("file", file);
    if (cropType) form.append("crop_type", cropType);
    if (notes) form.append("notes", notes);
    return apiFetch<DiseasePrediction & { success: boolean }>("/api/v1/disease/detect", {
      method: "POST",
      body: form,
    });
  },

  getDiseasePrediction(predictionId: string) {
    return apiFetch<DiseasePrediction>(`/api/v1/disease/${predictionId}`);
  },

  getLiveWeather(params?: { lat?: number; lon?: number; location?: string; auto?: boolean }) {
    const search = new URLSearchParams();
    if (params?.lat !== undefined && params?.lon !== undefined) {
      search.set("lat", String(params.lat));
      search.set("lon", String(params.lon));
    }
    if (params?.location && params.location.trim()) {
      search.set("location", params.location.trim());
    }
    if (params?.auto) {
      search.set("auto", "true");
    }
    const qs = search.toString();
    return apiFetch<LiveWeatherReading>(`/api/v1/risk/weather${qs ? `?${qs}` : ""}`);
  },

  predictRisk(payload: {
    crop_type: string;
    temperature: number;
    humidity: number;
    rainfall: number;
    month: number;
  }) {
    return apiFetch<RiskPrediction>("/api/v1/risk/predict", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  askAssistant(payload: {
    query: string;
    session_id?: string | null;
    crop_type?: string | null;
    diagnosis_id?: string | null;
    disease_context?: Partial<DiseasePrediction> | null;
    risk_context?: Partial<RiskPrediction> | null;
    conversation_history?: ChatTurn[];
  }) {
    return apiFetch<AssistantResponse>("/api/v1/assistant/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getDashboard() {
    return apiFetch<DashboardSummary>("/api/v1/history/dashboard");
  },

  getDiseaseHistory(page = 1, pageSize = 20) {
    return apiFetch<{
      total: number;
      page: number;
      page_size: number;
      total_pages: number;
      disease_predictions: DiseasePrediction[];
    }>(`/api/v1/history?page=${page}&page_size=${pageSize}`);
  },

  getRiskHistory(page = 1, pageSize = 20) {
    return apiFetch<{
      total: number;
      page: number;
      page_size: number;
      total_pages: number;
      risk_assessments: RiskPrediction[];
    }>(`/api/v1/history/risk?page=${page}&page_size=${pageSize}`);
  },

  getDiagnosisReport(predictionId: string) {
    return apiFetch<DiagnosisReport>(`/api/v1/history/report/${predictionId}`);
  },

  clearHistory(scope: "all" | "disease" | "risk" | "chat" = "all") {
    return apiFetch<{
      success: boolean;
      scope: string;
      deleted_disease_count: number;
      deleted_risk_count: number;
      deleted_chat_sessions_count: number;
      deleted_files_count: number;
      purged_expired_tokens_count: number;
    }>(`/api/v1/history?scope=${scope}`, { method: "DELETE" });
  },

  deleteDiseaseHistoryItem(predictionId: string) {
    return apiFetch<{ success: boolean; deleted_prediction_id: string }>(
      `/api/v1/history/disease/${predictionId}`,
      { method: "DELETE" }
    );
  },

  deleteRiskHistoryItem(assessmentId: string) {
    return apiFetch<{ success: boolean; deleted_assessment_id: string }>(
      `/api/v1/history/risk/${assessmentId}`,
      { method: "DELETE" }
    );
  },
};
