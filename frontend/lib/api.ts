export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

export type Citation = {
  source_type: string;
  source_id: string;
  title: string;
  snippet: string;
};

export type ChatHistoryItem = {
  id: string;
  message: string;
  answer: string;
  citations: Citation[];
  created_at: string;
};

export type ChatResponse = {
  answer: string;
  citations: Citation[];
  requires_approval: boolean;
};

export async function apiRequest<T>(
  path: string,
  token: string,
  init: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      ...init.headers,
    },
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as
      | { detail?: string }
      | null;
    throw new Error(body?.detail ?? `Request failed (${response.status}).`);
  }
  return (await response.json()) as T;
}
