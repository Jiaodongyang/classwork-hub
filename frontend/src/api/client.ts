import type {
  AuthResponse,
  ClassMember,
  ClassSummary,
  CreateClassPayload,
  JoinClassPayload,
  LoginPayload,
  RegisterPayload,
  User,
} from "../types";

const TOKEN_KEY = "classwork-hub-token";
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "/api").replace(/\/$/, "");

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getStoredToken(): string | null {
  return window.localStorage.getItem(TOKEN_KEY);
}

export function storeToken(token: string): void {
  window.localStorage.setItem(TOKEN_KEY, token);
}

export function clearStoredToken(): void {
  window.localStorage.removeItem(TOKEN_KEY);
}

function errorMessage(detail: unknown): string {
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === "object" && item !== null && "msg" in item) {
          return String(item.msg);
        }
        return String(item);
      })
      .join("；");
  }
  return "请求失败，请稍后重试";
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  authenticated = true,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (authenticated) {
    const token = getStoredToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    });
  } catch {
    throw new ApiError("无法连接服务器，请确认后端已经启动", 0);
  }

  const body = (await response.json().catch(() => null)) as
    | { detail?: unknown }
    | null;
  if (!response.ok) {
    throw new ApiError(errorMessage(body?.detail), response.status);
  }
  return body as T;
}

export async function register(payload: RegisterPayload): Promise<AuthResponse> {
  return request<AuthResponse>(
    "/auth/register",
    { method: "POST", body: JSON.stringify(payload) },
    false,
  );
}

export async function login(payload: LoginPayload): Promise<AuthResponse> {
  return request<AuthResponse>(
    "/auth/login",
    { method: "POST", body: JSON.stringify(payload) },
    false,
  );
}

export async function getCurrentUser(): Promise<User> {
  return request<User>("/auth/me");
}

export async function createClass(
  payload: CreateClassPayload,
): Promise<ClassSummary> {
  return request<ClassSummary>("/classes", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listClasses(): Promise<ClassSummary[]> {
  return request<ClassSummary[]>("/classes");
}

export async function getClass(classId: number): Promise<ClassSummary> {
  return request<ClassSummary>(`/classes/${classId}`);
}

export async function joinClass(
  payload: JoinClassPayload,
): Promise<ClassSummary> {
  return request<ClassSummary>("/classes/join", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listClassMembers(
  classId: number,
): Promise<ClassMember[]> {
  return request<ClassMember[]>(`/classes/${classId}/members`);
}
