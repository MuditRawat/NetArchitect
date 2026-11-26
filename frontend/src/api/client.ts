export interface HealthResponse {
  status: string;
  service: string;
  version: string;
}

export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') ||
  'http://localhost:8000';

export async function fetchHealth(baseUrl: string = API_BASE_URL): Promise<HealthResponse> {
  const response = await fetch(`${baseUrl}/api/health`, {
    headers: {
      Accept: 'application/json',
    },
  });

  if (!response.ok) {
    throw new Error(`API health check returned HTTP ${response.status}`);
  }

  return response.json();
}
