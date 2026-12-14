export interface User {
  id: string;
  email: string;
  display_name: string;
  is_verified: boolean;
}

export interface Thought {
  id: string;
  user_id: string;
  author_name: string;
  is_mine: boolean;
  title: string;
  description: string;
  pos_x: number;
  pos_y: number;
  is_custom_pos: boolean;
  constellation_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface Constellation {
  id: string;
  name: string;
  summary_keywords: string[];
  avg_similarity: number;
  color: string;
}

export interface ConstellationEdge {
  id: string;
  source_thought_id: string;
  target_thought_id: string;
  similarity: number;
  band: "goldilocks" | "too_close";
  weight: number;
}

export interface WhiteboardNote {
  id: string;
  thought_id: string | null;
  constellation_id: string | null;
  user_id: string;
  author_name: string;
  is_mine: boolean;
  content: string;
  pos_x: number;
  pos_y: number;
  color: string;
  created_at: string;
}

export interface BoardData {
  thoughts: Thought[];
  constellations: Constellation[];
  edges: ConstellationEdge[];
  notes: WhiteboardNote[];
  thresholds: {
    min_sim: number;
    max_sim: number;
    sweet_spot: number;
  };
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });

  if (res.status === 204) {
    return undefined as T;
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof data?.detail === "string" ? data.detail : "Request failed";
    throw new ApiError(detail, res.status);
  }
  return data as T;
}

export const authApi = {
  signup: (payload: { email: string; display_name: string; password: string }) =>
    apiFetch<{ message: string; email: string }>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  verifyOtp: (payload: { email: string; code: string }) =>
    apiFetch<User>("/api/auth/verify-otp", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  resendOtp: (payload: { email: string }) =>
    apiFetch<{ message: string }>("/api/auth/resend-otp", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    apiFetch<User>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  logout: () =>
    apiFetch<{ message: string }>("/api/auth/logout", {
      method: "POST",
    }),

  me: () => apiFetch<User>("/api/auth/me"),

  forgotPassword: (payload: { email: string }) =>
    apiFetch<{ message: string }>("/api/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  resetPassword: (payload: { email: string; code: string; new_password: string }) =>
    apiFetch<{ message: string }>("/api/auth/reset-password", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

export const boardApi = {
  getBoard: () => apiFetch<BoardData>("/api/board"),

  createThought: (payload: { title: string; description: string }) =>
    apiFetch<Thought>("/api/thoughts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateThought: (
    id: string,
    payload: { title?: string; description?: string; pos_x?: number; pos_y?: number }
  ) =>
    apiFetch<Thought>(`/api/thoughts/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteThought: (id: string) =>
    apiFetch<void>(`/api/thoughts/${id}`, {
      method: "DELETE",
    }),

  createNote: (payload: {
    content: string;
    thought_id?: string | null;
    constellation_id?: string | null;
    pos_x: number;
    pos_y: number;
    color?: string;
  }) =>
    apiFetch<WhiteboardNote>("/api/notes", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateNote: (
    id: string,
    payload: { content?: string; pos_x?: number; pos_y?: number; color?: string }
  ) =>
    apiFetch<WhiteboardNote>(`/api/notes/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteNote: (id: string) =>
    apiFetch<void>(`/api/notes/${id}`, {
      method: "DELETE",
    }),
};
