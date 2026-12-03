import type {
  Grade,
  StudentAssignmentState,
  SubmissionStatus,
} from "../types";

export function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat("zh-CN", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

export function formatDate(value: string): string {
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "long",
    day: "numeric",
  }).format(new Date(value));
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024 * 1024) {
    return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  }
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function formatGrades(grades: Grade[]): string {
  return grades.length ? grades.join("、") : "未设置年级";
}

export function messageFor(error: unknown): string {
  return error instanceof Error ? error.message : "操作失败，请稍后重试";
}

export function submissionLabel(status: SubmissionStatus | null): string {
  if (status === "submitted") {
    return "待批改";
  }
  if (status === "graded") {
    return "已批改";
  }
  if (status === "returned") {
    return "已打回";
  }
  return "未提交";
}

export function studentStateLabel(status: StudentAssignmentState): string {
  const labels: Record<StudentAssignmentState, string> = {
    not_submitted: "未提交",
    submitted: "待批改",
    graded: "已批改",
    returned: "已打回",
    overdue: "已逾期",
  };
  return labels[status];
}

export function validationStatusLabel(status: string): string {
  return submissionLabel(status as SubmissionStatus);
}

export function isoFromLocalInput(value: string): string {
  return new Date(value).toISOString();
}

export function defaultDueInput(): string {
  const date = new Date();
  date.setDate(date.getDate() + 3);
  date.setHours(22, 0, 0, 0);
  const offset = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}
