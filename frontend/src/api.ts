// Every call to the backend goes through this file.

const TOKEN_KEY = "studypilot-token";

// sessionStorage is emptied when the tab closes. Any script on our page could read it, which is
// one reason model output is only ever shown as plain text.
export const getToken = () => sessionStorage.getItem(TOKEN_KEY);
export const setToken = (token: string) => sessionStorage.setItem(TOKEN_KEY, token);
export const clearToken = () => sessionStorage.removeItem(TOKEN_KEY);

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

// Set by App, so that an expired login leads back to the login page from anywhere.
let onLoggedOut = () => {};
export const whenLoggedOut = (callback: () => void) => {
  onLoggedOut = callback;
};

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const isFile = body instanceof FormData;
  // For a file the browser sets the content type itself, because it must include a boundary.
  if (body && !isFile) headers["Content-Type"] = "application/json";

  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers,
      body: isFile ? body : body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, "Can't reach the server. Check your connection.");
  }

  if (!response.ok) {
    if (response.status === 401 && token) {
      clearToken();
      onLoggedOut();
    }
    // A proxy in front of the API may answer with a page instead of our JSON.
    const problem = await response.json().catch(() => null);
    throw new ApiError(response.status, problem?.error?.message ?? "Something went wrong.");
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export interface StudyDocument {
  id: number;
  title: string;
  status: "pending" | "processing" | "ready" | "failed";
  error: string | null;
  page_count: number | null;
}

export interface Citation {
  document_title: string;
  page: number;
  snippet: string;
}

export interface AgentReply {
  run_id: number;
  conversation_id: string;
  answer: string;
  citations: Citation[];
  stop_reason: string;
  usage: { steps: number; prompt_tokens: number; completion_tokens: number };
}

export interface AskReply {
  answer: string;
  citations: Citation[];
}

export interface RunStep {
  step_index: number;
  tool_name: string | null;
  tool_input: Record<string, unknown> | null;
  error: string | null;
  latency_ms: number;
}

export interface Topic {
  topic: string;
  mastery: number;
  attempts: number;
}

export interface AccessToken {
  id: number;
  name: string;
  created_at: string;
  last_used_at: string | null;
}

interface Login {
  access_token: string;
}

export const api = {
  login: (email: string, password: string) =>
    request<Login>("POST", "/auth/login", { email, password }),
  register: (email: string, password: string) =>
    request<Login>("POST", "/auth/register", { email, password }),

  documents: () => request<StudyDocument[]>("GET", "/documents"),
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ id: number }>("POST", "/documents", form);
  },
  deleteDocument: (id: number) => request<void>("DELETE", `/documents/${id}`),

  ask: (question: string) => request<AskReply>("POST", "/ask", { question }),
  sendMessage: (message: string, conversationId: string | null) =>
    request<AgentReply>("POST", "/agent", { message, conversation_id: conversationId }),
  run: (id: number) => request<{ steps: RunStep[] }>("GET", `/agent/runs/${id}`),

  progress: () => request<Topic[]>("GET", "/progress"),

  tokens: () => request<AccessToken[]>("GET", "/tokens"),
  createToken: (name: string) => request<{ token: string }>("POST", "/tokens", { name }),
  revokeToken: (id: number) => request<void>("DELETE", `/tokens/${id}`),
};

export const messageOf = (error: unknown) =>
  error instanceof Error ? error.message : "Something went wrong.";
