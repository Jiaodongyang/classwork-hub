export type UserRole = "teacher" | "student";

export interface User {
  id: number;
  phone: string;
  name: string;
  role: UserRole;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export interface LoginPayload {
  phone: string;
  password: string;
}

export interface RegisterPayload extends LoginPayload {
  name: string;
  role: UserRole;
}

export interface ClassSummary {
  id: number;
  name: string;
  subject: string;
  grade: string;
  invite_code: string;
  teacher_id: number;
  teacher_name: string;
  member_count: number;
  created_at: string;
  joined_at: string | null;
}

export interface ClassMember {
  user_id: number;
  name: string;
  phone: string;
  joined_at: string;
}

export interface CreateClassPayload {
  name: string;
  subject: string;
  grade: string;
}

export interface JoinClassPayload {
  invite_code: string;
}
