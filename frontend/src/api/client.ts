import type {
  Announcement,
  AnnouncementFormValues,
  Assignment,
  AssignmentDetail,
  AssignmentFormValues,
  AssignmentStatistics,
  AuthResponse,
  Favorite,
  Grade,
  GradeDashboard,
  GradeStudent,
  LoginPayload,
  Paper,
  PaperFormValues,
  RegisterPayload,
  Submission,
  UpdateProfilePayload,
  User,
} from "../types";

const TOKEN_KEY = "classwork-hub-token";
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "/api").replace(
  /\/$/,
  "",
);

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

function requestUrl(path: string): string {
  return path.startsWith("/api/") ? path : `${API_BASE_URL}${path}`;
}

async function parseError(response: Response): Promise<ApiError> {
  const body = (await response.json().catch(() => null)) as
    | { detail?: unknown }
    | null;
  if (response.status === 401) {
    window.dispatchEvent(new Event("classwork-session-expired"));
  }
  return new ApiError(errorMessage(body?.detail), response.status);
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  authenticated = true,
): Promise<T> {
  const headers = new Headers(options.headers);
  const isFormData =
    typeof FormData !== "undefined" && options.body instanceof FormData;
  if (options.body && !isFormData && !headers.has("Content-Type")) {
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
    response = await fetch(requestUrl(path), { ...options, headers });
  } catch {
    throw new ApiError("无法连接服务器，请确认后端已经启动", 0);
  }
  if (!response.ok) {
    throw await parseError(response);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json().catch(() => null)) as T;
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

export async function updateCurrentUser(
  payload: UpdateProfilePayload,
): Promise<User> {
  return request<User>("/auth/me", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function getGradeDashboard(): Promise<GradeDashboard> {
  return request<GradeDashboard>("/grade-dashboard");
}

export async function listGradeAssignments(): Promise<Assignment[]> {
  return request<Assignment[]>("/grade-assignments");
}

export async function getAssignment(id: number): Promise<AssignmentDetail> {
  return request<AssignmentDetail>(`/assignments/${id}`);
}

export async function createGradeAssignment(
  values: AssignmentFormValues,
): Promise<Assignment> {
  const form = new FormData();
  form.set("title", values.title);
  form.set("content", values.content);
  form.set("due_at", values.dueAt);
  form.set("target_grades", values.targetGrades.join("、"));
  values.files.forEach((file) => form.append("files", file));
  return request<Assignment>("/grade-assignments", {
    method: "POST",
    body: form,
  });
}

export async function updateAssignment(
  id: number,
  payload: { title?: string; content?: string; due_at?: string },
): Promise<Assignment> {
  return request<Assignment>(`/assignments/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteAssignment(id: number): Promise<void> {
  return request<void>(`/assignments/${id}`, { method: "DELETE" });
}

export async function submitAssignment(
  id: number,
  content: string,
  images: File[],
): Promise<Submission> {
  const form = new FormData();
  form.set("content", content);
  images.forEach((file) => form.append("images", file));
  return request<Submission>(`/assignments/${id}/submissions`, {
    method: "POST",
    body: form,
  });
}

export async function listSubmissions(id: number): Promise<Submission[]> {
  return request<Submission[]>(`/assignments/${id}/submissions`);
}

export async function getAssignmentStatistics(
  id: number,
): Promise<AssignmentStatistics> {
  return request<AssignmentStatistics>(`/assignments/${id}/statistics`);
}

export async function gradeSubmission(
  id: number,
  score: number,
  feedback: string,
): Promise<Submission> {
  return request<Submission>(`/submissions/${id}/grade`, {
    method: "POST",
    body: JSON.stringify({ score, feedback: feedback || null }),
  });
}

export async function returnSubmission(
  id: number,
  reason: string,
): Promise<Submission> {
  return request<Submission>(`/submissions/${id}/return`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function listPapers(filters: {
  q?: string;
  subject?: string;
  grade?: string;
  tag?: string;
} = {}): Promise<Paper[]> {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value?.trim()) {
      params.set(key, value.trim());
    }
  });
  const query = params.size ? `?${params.toString()}` : "";
  return request<Paper[]>(`/papers${query}`);
}

export async function uploadPaper(values: PaperFormValues): Promise<Paper> {
  if (!values.file) {
    throw new ApiError("请选择要上传的试卷文件", 422);
  }
  const form = new FormData();
  form.set("title", values.title);
  form.set("subject", values.subject);
  form.set("grade", values.grade);
  form.set("tags", values.tags);
  form.set("file", values.file);
  return request<Paper>("/papers", { method: "POST", body: form });
}

export async function updatePaper(
  id: number,
  payload: { title?: string; subject?: string; grade?: Grade; tags?: string[] },
): Promise<Paper> {
  return request<Paper>(`/papers/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deletePaper(id: number): Promise<void> {
  return request<void>(`/papers/${id}`, { method: "DELETE" });
}

export async function favoritePaper(id: number): Promise<Paper> {
  return request<Paper>(`/papers/${id}/favorite`, { method: "POST" });
}

export async function unfavoritePaper(id: number): Promise<void> {
  return request<void>(`/papers/${id}/favorite`, { method: "DELETE" });
}

export async function listFavorites(): Promise<Favorite[]> {
  return request<Favorite[]>("/favorites");
}

export async function listGradeAnnouncements(): Promise<Announcement[]> {
  return request<Announcement[]>("/grade-announcements?limit=100");
}

export async function createGradeAnnouncement(
  values: AnnouncementFormValues,
): Promise<Announcement> {
  return request<Announcement>("/grade-announcements", {
    method: "POST",
    body: JSON.stringify({
      title: values.title,
      content: values.content,
      target_grades: values.targetGrades,
    }),
  });
}

export async function updateAnnouncement(
  id: number,
  payload: { title?: string; content?: string },
): Promise<Announcement> {
  return request<Announcement>(`/announcements/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteAnnouncement(id: number): Promise<void> {
  return request<void>(`/announcements/${id}`, { method: "DELETE" });
}

export async function listGradeStudents(): Promise<GradeStudent[]> {
  return request<GradeStudent[]>("/grade-students");
}

export async function downloadFile(
  path: string,
  fallbackName: string,
): Promise<void> {
  const headers = new Headers();
  const token = getStoredToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  let response: Response;
  try {
    response = await fetch(requestUrl(path), { headers });
  } catch {
    throw new ApiError("无法连接服务器，下载失败", 0);
  }
  if (!response.ok) {
    throw await parseError(response);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = fallbackName;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
