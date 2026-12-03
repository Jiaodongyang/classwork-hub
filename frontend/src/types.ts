export const GRADES = ["高一", "高二", "高三"] as const;

export type Grade = (typeof GRADES)[number];
export type UserRole = "teacher" | "student";
export type SubmissionStatus = "submitted" | "graded" | "returned";
export type StudentAssignmentState =
  | "not_submitted"
  | "submitted"
  | "graded"
  | "returned"
  | "overdue";

export interface User {
  id: number;
  phone: string;
  name: string;
  role: UserRole;
  grades: Grade[];
  created_at: string;
  updated_at: string;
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
  grades: Grade[];
}

export interface UpdateProfilePayload {
  name?: string;
  grades?: Grade[];
}

export interface Attachment {
  file_name: string;
  mime_type: string;
  size: number;
  download_url: string;
}

export interface Assignment {
  id: number;
  class_id: number;
  class_name: string;
  target_grades: Grade[];
  teacher_id: number;
  teacher_name: string;
  title: string;
  content: string;
  attachments: Attachment[];
  due_at: string;
  is_overdue: boolean;
  created_at: string;
  updated_at: string;
  my_submission_status: SubmissionStatus | null;
}

export interface Submission {
  id: number;
  assignment_id: number;
  student_id: number;
  student_name: string;
  content: string;
  images: Attachment[];
  status: SubmissionStatus;
  score: number | null;
  feedback: string | null;
  return_reason: string | null;
  submitted_at: string;
  graded_at: string | null;
  updated_at: string;
}

export interface AssignmentDetail extends Assignment {
  my_submission: Submission | null;
}

export interface StudentSubmissionState {
  student_id: number;
  student_name: string;
  phone: string;
  status: StudentAssignmentState;
  submission_id: number | null;
  score: number | null;
  submitted_at: string | null;
}

export interface AssignmentStatistics {
  assignment_id: number;
  title: string;
  due_at: string;
  is_overdue: boolean;
  total_students: number;
  submitted_count: number;
  graded_count: number;
  returned_count: number;
  not_submitted_count: number;
  overdue_count: number;
  completion_rate: number;
  students: StudentSubmissionState[];
}

export interface Paper {
  id: number;
  title: string;
  subject: string;
  grade: string;
  tags: string[];
  file_name: string;
  mime_type: string;
  file_size: number;
  uploader_id: number;
  uploader_name: string;
  download_url: string;
  is_favorited: boolean;
  created_at: string;
}

export interface Favorite {
  paper: Paper;
  created_at: string;
}

export interface Announcement {
  id: number;
  class_id: number;
  class_name: string;
  target_grades: Grade[];
  teacher_id: number;
  teacher_name: string;
  title: string;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface GradeStudent {
  id: number;
  name: string;
  phone: string;
  grades: Grade[];
  created_at: string;
}

export interface GradeDashboard {
  role: UserRole;
  grades: Grade[];
  student_count: number;
  pending_grading_count: number;
  due_soon_count: number;
  returned_count: number;
  recent_announcements: Announcement[];
  todo_assignments: Assignment[];
}

export interface AssignmentFormValues {
  title: string;
  content: string;
  dueAt: string;
  targetGrades: Grade[];
  files: File[];
}

export interface PaperFormValues {
  title: string;
  subject: string;
  grade: Grade;
  tags: string;
  file: File | null;
}

export interface AnnouncementFormValues {
  title: string;
  content: string;
  targetGrades: Grade[];
}
