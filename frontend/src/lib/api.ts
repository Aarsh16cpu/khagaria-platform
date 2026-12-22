const TOKEN_KEY = "khagaria_demo_token";

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // Ignore storage errors in restricted browsing modes.
  }
}

export interface ApiErrorBody {
  code?: string;
  detail?: string;
}

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, detail: string) {
    super(detail);
    this.status = status;
    this.code = code;
  }
}

export interface FeaturesResponse {
  modules: string[];
  public: {
    show_officer_names: boolean;
  };
}

export interface DemoOfficer {
  id: number;
  name: string;
  designation: string;
  role: "authority" | "dept_head" | "field_staff" | "coordinator";
  office_name: string;
  department_name: string | null;
}

export interface CurrentUser {
  id: number;
  name: string;
  designation: string;
  office_id: number;
  office_name: string;
  department_id: number | null;
  department_name: string | null;
  role: "authority" | "dept_head" | "field_staff" | "coordinator";
}

export interface DemoLoginResponse {
  access_token: string;
  token_type: string;
  expires_at: number;
  user: CurrentUser;
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const isFormData = init?.body instanceof FormData;
  const headers: Record<string, string> = {};
  if (!isFormData) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(path, {
    ...init,
    headers: {
      ...headers,
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as ApiErrorBody;
    throw new ApiError(
      response.status,
      body.code || `HTTP_${response.status}`,
      body.detail || response.statusText || `Request failed (${response.status})`
    );
  }
  return response.json() as Promise<T>;
}

export function fetchFeatures(): Promise<FeaturesResponse> {
  return apiFetch<FeaturesResponse>("/api/v1/features");
}

export function fetchDemoOfficers(): Promise<DemoOfficer[]> {
  return apiFetch<DemoOfficer[]>("/api/v1/auth/demo-officers");
}

export function demoLogin(officerId: number): Promise<DemoLoginResponse> {
  return apiFetch<DemoLoginResponse>("/api/v1/auth/demo-login", {
    method: "POST",
    body: JSON.stringify({ officer_id: officerId }),
  });
}

export function fetchMe(): Promise<CurrentUser> {
  return apiFetch<CurrentUser>("/api/v1/auth/me");
}
