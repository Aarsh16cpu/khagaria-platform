export interface FeaturesResponse {
  modules: string[];
  public: {
    show_officer_names: boolean;
  };
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({
      code: `HTTP_${response.status}`,
      detail: response.statusText,
    }));
    throw new Error(body.detail || `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export function fetchFeatures(): Promise<FeaturesResponse> {
  return apiFetch<FeaturesResponse>("/api/v1/features");
}
