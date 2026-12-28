import type {
  AccountsResponse,
  DatasetOut,
  ListingDetail,
  ListingStatus,
  ModelCards,
  Overview,
  Paged,
  ReviewsResponse,
  User,
} from "./types";

const TOKEN_KEY = "trustlens_token";
const USER_KEY = "trustlens_user";

export class ApiError extends Error {
  status: number;
  errors: string[];

  constructor(message: string, status: number, errors: string[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.errors = errors;
  }
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function storeSession(token: string, user: User): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function readStoredUser(): User | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

function errorFromBody(status: number, body: unknown): ApiError {
  const fallback = status >= 500 ? "Something went wrong on the server." : "The request could not be completed.";
  if (!body || typeof body !== "object") return new ApiError(fallback, status);
  const detail = (body as { detail?: unknown }).detail;
  if (typeof detail === "string") return new ApiError(detail, status);
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => (typeof item === "object" && item && "msg" in item ? String((item as { msg: unknown }).msg) : String(item)));
    return new ApiError(messages[0] ?? fallback, status, messages);
  }
  if (detail && typeof detail === "object") {
    const obj = detail as { message?: string; errors?: string[] };
    return new ApiError(obj.message ?? fallback, status, obj.errors ?? []);
  }
  return new ApiError(fallback, status);
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers ?? {});
  const token = getStoredToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  let response: Response;
  try {
    response = await fetch(path, { ...options, headers });
  } catch {
    throw new ApiError("Cannot reach the TrustLens API. Check that the server is running on port 8000.", 0);
  }
  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    if (response.status === 401 && !path.endsWith("/login")) {
      window.dispatchEvent(new Event("trustlens:unauthorized"));
    }
    throw errorFromBody(response.status, body);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function query(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  });
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string; token_type: string; user: User }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<User>("/api/auth/me"),
  listDatasets: () => request<DatasetOut[]>("/api/datasets"),
  uploadDataset: (form: FormData) => request<DatasetOut>("/api/datasets", { method: "POST", body: form }),
  overview: (datasetId: number) => request<Overview>(`/api/datasets/${datasetId}/overview`),
  listings: (
    datasetId: number,
    params: { risk?: string; status?: string; search?: string; sort?: string; page?: number; page_size?: number },
  ) => request<Paged<import("./types").ListingItem>>(`/api/datasets/${datasetId}/listings${query(params)}`),
  listing: (listingId: number) => request<ListingDetail>(`/api/listings/${listingId}`),
  updateStatus: (listingId: number, status: ListingStatus, note?: string) =>
    request<ListingDetail>(`/api/listings/${listingId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status, note: note?.trim() ? note.trim() : null }),
    }),
  reviews: (datasetId: number, flaggedOnly: boolean, limit = 200, offset = 0) =>
    request<ReviewsResponse>(`/api/datasets/${datasetId}/reviews${query({ flagged_only: flaggedOnly, limit, offset })}`),
  accounts: (datasetId: number) => request<AccountsResponse>(`/api/datasets/${datasetId}/accounts`),
  modelCards: () => request<ModelCards>("/api/models"),
  download: async (path: string, filename: string) => {
    const headers = new Headers();
    const token = getStoredToken();
    if (token) headers.set("Authorization", `Bearer ${token}`);
    let response: Response;
    try {
      response = await fetch(path, { headers });
    } catch {
      throw new ApiError("Cannot reach the TrustLens API. Check that the server is running.", 0);
    }
    if (!response.ok) {
      let body: unknown = null;
      try {
        body = await response.json();
      } catch {
        body = null;
      }
      if (response.status === 401) window.dispatchEvent(new Event("trustlens:unauthorized"));
      throw errorFromBody(response.status, body);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1500);
  },
};
