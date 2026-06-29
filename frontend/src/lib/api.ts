const API_BASE = import.meta.env.PUBLIC_API_URL || "http://localhost:8002";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!res.ok) throw new Error(`API Error: ${res.status} ${res.statusText}`);
  return res.json();
}

export const api = {
  health: {
    status: () => request("/health/status"),
  },
  intake: {
    submit: (data: { url: string; source_type: string; channel: string }) =>
      request("/api/intake/submit", { method: "POST", body: JSON.stringify(data) }),
    status: (id: string) => request(`/api/intake/status/${id}`),
    queue: () => request("/api/intake/queue"),
  },
  digest: {
    start: (note_slug: string, depth: string) =>
      request("/api/digest/start", { method: "POST", body: JSON.stringify({ note_slug, depth }) }),
  },
  search: (query: string, top_k = 10) =>
    request("/api/retrieval/search", { method: "POST", body: JSON.stringify({ query, top_k }) }),
  chat: {
    send: (message: string, session_id?: string) =>
      request("/api/chat/send", { method: "POST", body: JSON.stringify({ message, session_id }) }),
  },
  dashboard: {
    metrics: () => request("/api/dashboard/metrics"),
    ablation: () => request("/api/dashboard/ablation"),
  },
};
