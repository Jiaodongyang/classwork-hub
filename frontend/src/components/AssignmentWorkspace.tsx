import {
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type FormEvent,
} from "react";

import {
  createGradeAssignment,
  deleteAssignment,
  downloadFile,
  getAssignment,
  getAssignmentStatistics,
  gradeSubmission,
  listGradeAssignments,
  listSubmissions,
  returnSubmission,
  submitAssignment,
  updateAssignment,
} from "../api/client";
import type {
  Assignment,
  AssignmentDetail,
  AssignmentStatistics,
  Grade,
  Submission,
  UserRole,
} from "../types";
import {
  defaultDueInput,
  formatDateTime,
  formatFileSize,
  formatGrades,
  isoFromLocalInput,
  messageFor,
  studentStateLabel,
  submissionLabel,
} from "../utils/format";
import {
  validateAssignmentFiles,
  validateSubmissionImages,
} from "../utils/files";
import { FileSelectionList } from "./FileSelectionList";
import { GradePicker } from "./GradePicker";
import { PanelState } from "./PanelState";

interface AssignmentWorkspaceProps {
  role: UserRole;
  grades: Grade[];
  onChanged?: () => void;
}

export function AssignmentWorkspace({
  role,
  grades,
  onChanged,
}: AssignmentWorkspaceProps) {
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [showCreate, setShowCreate] = useState(false);

  function loadAssignments(): void {
    setLoading(true);
    setError("");
    listGradeAssignments()
      .then(setAssignments)
      .catch((loadError: unknown) => setError(messageFor(loadError)))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    loadAssignments();
  }, []);

  function handleChanged(): void {
    loadAssignments();
    onChanged?.();
  }

  if (selectedId !== null) {
    return (
      <AssignmentDetailPanel
        assignmentId={selectedId}
        role={role}
        onBack={() => setSelectedId(null)}
        onChanged={handleChanged}
      />
    );
  }

  return (
    <section className="workspace-section">
      <div className="section-heading">
        <div>
          <p className="eyebrow">{role === "teacher" ? "作业发布" : "我的作业"}</p>
          <h2>{role === "teacher" ? "按年级布置任务" : `${grades[0] ?? ""}作业清单`}</h2>
        </div>
        {role === "teacher" ? (
          <button
            className="primary-button compact-button"
            type="button"
            onClick={() => setShowCreate((current) => !current)}
          >
            {showCreate ? "收起发布框" : "发布作业"}
          </button>
        ) : (
          <span className="count-label">{assignments.length} 份</span>
        )}
      </div>

      {role === "teacher" && showCreate && (
        <TeacherAssignmentForm
          grades={grades}
          onCreated={() => {
            setShowCreate(false);
            handleChanged();
          }}
        />
      )}

      {role === "student" && (
        <div className="info-strip">
          <span>只显示你所在年级的作业</span>
          <strong>{formatGrades(grades)}</strong>
        </div>
      )}

      {error && <PanelState title="作业加载失败" detail={error} tone="error" />}
      {loading ? (
        <PanelState title="正在读取作业…" />
      ) : assignments.length === 0 ? (
        <PanelState
          title="暂时没有作业"
          detail={
            role === "teacher"
              ? "点击右上角“发布作业”，选择年级并填写截止时间。"
              : "老师发布后，这里会自动出现本年级任务。"
          }
        />
      ) : (
        <div className="card-list">
          {assignments.map((assignment) => (
            <button
              className="assignment-card"
              type="button"
              key={assignment.id}
              onClick={() => setSelectedId(assignment.id)}
            >
              <div className="assignment-card-top">
                <div>
                  <div className="tag-row">
                    {assignment.target_grades.map((grade) => (
                      <span className="grade-tag" key={grade}>
                        {grade}
                      </span>
                    ))}
                    {assignment.is_overdue && (
                      <span className="status-chip overdue">已截止</span>
                    )}
                  </div>
                  <h3>{assignment.title}</h3>
                </div>
                <span className={`status-chip ${assignment.my_submission_status ?? "idle"}`}>
                  {role === "student"
                    ? submissionLabel(assignment.my_submission_status)
                    : "查看"}
                </span>
              </div>
              <p className="clamp-two">
                {assignment.content || "无文字说明，请查看附件。"}
              </p>
              <div className="card-meta">
                <span>截止 {formatDateTime(assignment.due_at)}</span>
                <span>{assignment.teacher_name}</span>
                {assignment.attachments.length > 0 && (
                  <span>{assignment.attachments.length} 个附件</span>
                )}
              </div>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}

function TeacherAssignmentForm({
  grades,
  onCreated,
}: {
  grades: Grade[];
  onCreated: () => void;
}) {
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [dueAt, setDueAt] = useState(defaultDueInput);
  const [targetGrades, setTargetGrades] = useState<Grade[]>([...grades]);
  const [files, setFiles] = useState<File[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const fileInputRef = useRef<HTMLInputElement>(null);

  function handleFileSelection(event: ChangeEvent<HTMLInputElement>): void {
    const selected = Array.from(event.target.files ?? []);
    if (selected.length === 0) {
      return;
    }
    const nextFiles = [...files, ...selected];
    const validationError = validateAssignmentFiles(nextFiles);
    if (validationError) {
      setError(validationError);
      event.target.value = "";
      return;
    }
    setError("");
    setFiles(nextFiles);
    event.target.value = "";
  }

  function removeFile(index: number): void {
    setFiles((current) =>
      current.filter((_, currentIndex) => currentIndex !== index),
    );
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (!targetGrades.length) {
      setError("至少选择一个发布年级");
      return;
    }
    setSubmitting(true);
    try {
      await createGradeAssignment({
        title,
        content,
        dueAt: isoFromLocalInput(dueAt),
        targetGrades,
        files,
      });
      setTitle("");
      setContent("");
      setFiles([]);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      setDueAt(defaultDueInput());
      onCreated();
    } catch (submitError) {
      setError(messageFor(submitError));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="editor-card" onSubmit={handleSubmit}>
      <div className="editor-heading">
        <div>
          <p className="eyebrow">新作业</p>
          <h3>发布到指定年级</h3>
        </div>
        <span className="helper-text">可同时选择多个年级</span>
      </div>

      <div className="grade-select-block">
        <span className="field-label">发布年级</span>
        <GradePicker
          selected={targetGrades}
          available={grades.length ? grades : ["高一", "高二", "高三"]}
          onChange={setTargetGrades}
          compact
        />
      </div>

      <label className="form-field">
        <span>作业标题</span>
        <input
          required
          minLength={2}
          maxLength={120}
          value={title}
          placeholder="例如：函数单调性练习"
          onChange={(event) => setTitle(event.target.value)}
        />
      </label>

      <label className="form-field">
        <span>作业说明</span>
        <textarea
          rows={5}
          maxLength={10000}
          value={content}
          placeholder="填写要求、页码或提交说明"
          onChange={(event) => setContent(event.target.value)}
        />
      </label>

      <div className="form-row">
        <label className="form-field">
          <span>截止时间</span>
          <input
            type="datetime-local"
            required
            value={dueAt}
            onChange={(event) => setDueAt(event.target.value)}
          />
        </label>
        <label className="form-field">
          <span>附件（可选）</span>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            onChange={handleFileSelection}
          />
        </label>
      </div>
      <FileSelectionList files={files} onRemove={removeFile} />
      {error && (
        <p className="notice error" role="alert">
          {error}
        </p>
      )}
      <button className="primary-button" type="submit" disabled={submitting}>
        {submitting ? "正在发布…" : "发布作业"}
      </button>
    </form>
  );
}

function AssignmentDetailPanel({
  assignmentId,
  role,
  onBack,
  onChanged,
}: {
  assignmentId: number;
  role: UserRole;
  onBack: () => void;
  onChanged: () => void;
}) {
  const [detail, setDetail] = useState<AssignmentDetail | null>(null);
  const [statistics, setStatistics] = useState<AssignmentStatistics | null>(null);
  const [submissions, setSubmissions] = useState<Submission[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);

  function loadDetail(): void {
    setLoading(true);
    setError("");
    const detailRequest = getAssignment(assignmentId);
    const teacherRequests =
      role === "teacher"
        ? Promise.all([
            getAssignmentStatistics(assignmentId),
            listSubmissions(assignmentId),
          ])
        : Promise.resolve(null);

    Promise.all([detailRequest, teacherRequests])
      .then(([assignment, teacherData]) => {
        setDetail(assignment);
        if (teacherData) {
          setStatistics(teacherData[0]);
          setSubmissions(teacherData[1]);
        }
      })
      .catch((loadError: unknown) => setError(messageFor(loadError)))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    loadDetail();
  }, [assignmentId, role]);

  function handleChanged(): void {
    loadDetail();
    onChanged();
  }

  async function handleDelete(): Promise<void> {
    if (!window.confirm("确定删除这份作业及其全部提交吗？此操作不可恢复。")) {
      return;
    }
    try {
      await deleteAssignment(assignmentId);
      onChanged();
      onBack();
    } catch (deleteError) {
      setError(messageFor(deleteError));
    }
  }

  if (loading) {
    return (
      <section className="workspace-section">
        <button className="back-button" type="button" onClick={onBack}>
          ← 返回作业列表
        </button>
        <PanelState title="正在读取作业详情…" />
      </section>
    );
  }
  if (!detail) {
    return (
      <section className="workspace-section">
        <button className="back-button" type="button" onClick={onBack}>
          ← 返回作业列表
        </button>
        <PanelState title="无法打开这份作业" detail={error} tone="error" />
      </section>
    );
  }

  return (
    <section className="workspace-section detail-view">
      <div className="detail-toolbar">
        <button className="back-button" type="button" onClick={onBack}>
          ← 返回作业列表
        </button>
        {role === "teacher" && (
          <div className="inline-actions">
            <button
              className="secondary-button"
              type="button"
              onClick={() => setEditing((current) => !current)}
            >
              {editing ? "收起编辑" : "编辑"}
            </button>
            <button className="danger-text-button" type="button" onClick={handleDelete}>
              删除
            </button>
          </div>
        )}
      </div>

      {editing && role === "teacher" && (
        <AssignmentEditForm
          assignment={detail}
          onSaved={() => {
            setEditing(false);
            handleChanged();
          }}
        />
      )}

      <article className="detail-hero">
        <div className="tag-row">
          {detail.target_grades.map((grade) => (
            <span className="grade-tag" key={grade}>
              {grade}
            </span>
          ))}
          {detail.is_overdue && <span className="status-chip overdue">已截止</span>}
        </div>
        <h2>{detail.title}</h2>
        <div className="detail-meta">
          <span>{detail.teacher_name} 发布</span>
          <span>截止 {formatDateTime(detail.due_at)}</span>
          <span>{formatGrades(detail.target_grades)}</span>
        </div>
        <div className="long-text">
          {detail.content || "老师未填写文字说明。"}
        </div>
        {detail.attachments.length > 0 && (
          <div className="attachment-list">
            {detail.attachments.map((file) => (
              <button
                type="button"
                className="attachment-item"
                key={file.download_url}
                onClick={() =>
                  downloadFile(file.download_url, file.file_name).catch((downloadError) =>
                    setError(messageFor(downloadError)),
                  )
                }
              >
                <span>{file.file_name}</span>
                <small>{formatFileSize(file.size)} · 下载</small>
              </button>
            ))}
          </div>
        )}
      </article>

      {error && <PanelState title="操作遇到问题" detail={error} tone="error" />}

      {role === "student" ? (
        <StudentSubmissionPanel
          detail={detail}
          onChanged={handleChanged}
          onError={setError}
        />
      ) : (
        <TeacherAssignmentReview
          statistics={statistics}
          submissions={submissions}
          onChanged={handleChanged}
        />
      )}
    </section>
  );
}

function AssignmentEditForm({
  assignment,
  onSaved,
}: {
  assignment: AssignmentDetail;
  onSaved: () => void;
}) {
  const [title, setTitle] = useState(assignment.title);
  const [content, setContent] = useState(assignment.content);
  const [dueAt, setDueAt] = useState(() => {
    const date = new Date(assignment.due_at);
    const offset = date.getTimezoneOffset() * 60_000;
    return new Date(date.getTime() - offset).toISOString().slice(0, 16);
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await updateAssignment(assignment.id, {
        title,
        content,
        due_at: isoFromLocalInput(dueAt),
      });
      onSaved();
    } catch (saveError) {
      setError(messageFor(saveError));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="editor-card nested" onSubmit={handleSubmit}>
      <label className="form-field">
        <span>作业标题</span>
        <input
          required
          minLength={2}
          maxLength={120}
          value={title}
          onChange={(event) => setTitle(event.target.value)}
        />
      </label>
      <label className="form-field">
        <span>作业说明</span>
        <textarea
          rows={4}
          value={content}
          onChange={(event) => setContent(event.target.value)}
        />
      </label>
      <label className="form-field">
        <span>截止时间</span>
        <input
          type="datetime-local"
          required
          value={dueAt}
          onChange={(event) => setDueAt(event.target.value)}
        />
      </label>
      {error && <p className="notice error">{error}</p>}
      <button className="primary-button compact-button" type="submit" disabled={saving}>
        {saving ? "正在保存…" : "保存修改"}
      </button>
    </form>
  );
}

function StudentSubmissionPanel({
  detail,
  onChanged,
  onError,
}: {
  detail: AssignmentDetail;
  onChanged: () => void;
  onError: (message: string) => void;
}) {
  const submission = detail.my_submission;
  const [content, setContent] = useState(submission?.content ?? "");
  const [images, setImages] = useState<File[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const imageInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setContent(submission?.content ?? "");
  }, [submission?.content]);

  const canSubmit = submission
    ? submission.status === "returned" ||
      (submission.status === "submitted" && !detail.is_overdue)
    : !detail.is_overdue;

  function handleImageSelection(event: ChangeEvent<HTMLInputElement>): void {
    const selected = Array.from(event.target.files ?? []);
    if (selected.length === 0) {
      return;
    }
    const nextImages = [...images, ...selected];
    const validationError = validateSubmissionImages(nextImages);
    if (validationError) {
      onError(validationError);
      event.target.value = "";
      return;
    }
    onError("");
    setImages(nextImages);
    event.target.value = "";
  }

  function removeImage(index: number): void {
    setImages((current) =>
      current.filter((_, currentIndex) => currentIndex !== index),
    );
    if (imageInputRef.current) {
      imageInputRef.current.value = "";
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!content.trim() && images.length === 0) {
      onError("请填写文字内容或上传至少一张图片");
      return;
    }
    setSubmitting(true);
    try {
      await submitAssignment(detail.id, content, images);
      setImages([]);
      if (imageInputRef.current) {
        imageInputRef.current.value = "";
      }
      onChanged();
    } catch (submitError) {
      onError(messageFor(submitError));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <article className="content-panel">
      <div className="section-heading">
        <div>
          <p className="eyebrow">我的提交</p>
          <h3>{submission ? submissionLabel(submission.status) : "等待提交"}</h3>
        </div>
        {submission?.score !== null && submission?.score !== undefined && (
          <strong className="score-large">{submission.score} 分</strong>
        )}
      </div>

      {submission?.status === "returned" && (
        <div className="notice warning">
          <strong>老师要求重新提交：</strong>
          {submission.return_reason}
        </div>
      )}
      {submission?.status === "graded" && (
        <div className="feedback-box">
          <span>老师评语</span>
          <p>{submission.feedback || "老师暂未填写评语。"}</p>
        </div>
      )}
      {submission?.status === "submitted" && (
        <div className="notice success">
          已提交，等待老师批改。截止时间前仍可重新提交。
        </div>
      )}

      {submission && (
        <div className="submitted-copy">
          <span>上次提交内容</span>
          <p>{submission.content || "仅提交了图片。"}</p>
          {submission.images.length > 0 && (
            <div className="attachment-list">
              {submission.images.map((image) => (
                <button
                  className="attachment-item"
                  type="button"
                  key={image.download_url}
                  onClick={() =>
                    downloadFile(image.download_url, image.file_name).catch((downloadError) =>
                      onError(messageFor(downloadError)),
                    )
                  }
                >
                  <span>{image.file_name}</span>
                  <small>下载查看</small>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {canSubmit && (
        <form className="submission-form" onSubmit={handleSubmit}>
          <label className="form-field">
            <span>{submission ? "重新提交内容" : "提交内容"}</span>
            <textarea
              rows={5}
              maxLength={10000}
              value={content}
              placeholder="填写答案、完成情况或补充说明"
              onChange={(event) => setContent(event.target.value)}
            />
          </label>
          <label className="form-field">
            <span>作业图片（最多 9 张，单张不超过 2 MB）</span>
            <input
              ref={imageInputRef}
              type="file"
              accept="image/*"
              multiple
              onChange={handleImageSelection}
            />
          </label>
          <FileSelectionList files={images} onRemove={removeImage} />
          <button className="primary-button" type="submit" disabled={submitting}>
            {submitting
              ? "正在提交…"
              : submission
                ? "重新提交"
                : detail.is_overdue
                  ? "作业已截止"
                  : "提交作业"}
          </button>
        </form>
      )}
    </article>
  );
}

function TeacherAssignmentReview({
  statistics,
  submissions,
  onChanged,
}: {
  statistics: AssignmentStatistics | null;
  submissions: Submission[];
  onChanged: () => void;
}) {
  if (!statistics) {
    return <PanelState title="正在汇总提交情况…" />;
  }

  const missing = statistics.students.filter(
    (student) => student.submission_id === null,
  );

  return (
    <div className="review-stack">
      <article className="content-panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">提交统计</p>
            <h3>完成率 {statistics.completion_rate}%</h3>
          </div>
          <span className="count-label">{statistics.total_students} 名学生</span>
        </div>
        <div className="mini-metrics">
          <div>
            <strong>{statistics.submitted_count}</strong>
            <span>已提交</span>
          </div>
          <div>
            <strong>{statistics.graded_count}</strong>
            <span>已批改</span>
          </div>
          <div>
            <strong>{statistics.returned_count}</strong>
            <span>已打回</span>
          </div>
          <div>
            <strong>{statistics.not_submitted_count}</strong>
            <span>未提交</span>
          </div>
        </div>
      </article>

      <article className="content-panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">提交名单</p>
            <h3>{submissions.length} 份待查看</h3>
          </div>
        </div>
        {submissions.length === 0 ? (
          <PanelState title="还没有学生提交" />
        ) : (
          <div className="review-list">
            {submissions.map((submission) => (
              <TeacherSubmissionReview
                key={submission.id}
                submission={submission}
                onChanged={onChanged}
              />
            ))}
          </div>
        )}
      </article>

      <article className="content-panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">未交名单</p>
            <h3>{missing.length} 人</h3>
          </div>
        </div>
        {missing.length === 0 ? (
          <p className="inline-success">本年级学生均已提交。</p>
        ) : (
          <div className="student-chip-list">
            {missing.map((student) => (
              <span key={student.student_id}>
                {student.student_name}
                <small>{studentStateLabel(student.status)}</small>
              </span>
            ))}
          </div>
        )}
      </article>
    </div>
  );
}

function TeacherSubmissionReview({
  submission,
  onChanged,
}: {
  submission: Submission;
  onChanged: () => void;
}) {
  const [mode, setMode] = useState<"grade" | "return">("grade");
  const [score, setScore] = useState(String(submission.score ?? ""));
  const [feedback, setFeedback] = useState(submission.feedback ?? "");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleGrade(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const parsedScore = Number(score);
    if (!Number.isInteger(parsedScore) || parsedScore < 0 || parsedScore > 100) {
      setError("分数应为 0 到 100 的整数");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await gradeSubmission(submission.id, parsedScore, feedback);
      onChanged();
    } catch (gradeError) {
      setError(messageFor(gradeError));
    } finally {
      setBusy(false);
    }
  }

  async function handleReturn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await returnSubmission(submission.id, reason);
      onChanged();
    } catch (returnError) {
      setError(messageFor(returnError));
    } finally {
      setBusy(false);
    }
  }

  const canReview = submission.status !== "returned";

  return (
    <article className="submission-review-card">
      <div className="submission-author">
        <div>
          <strong>{submission.student_name}</strong>
          <span>{formatDateTime(submission.submitted_at)} 提交</span>
        </div>
        <div className="tag-row">
          <span className={`status-chip ${submission.status}`}>
            {submissionLabel(submission.status)}
          </span>
          {submission.score !== null && (
            <span className="score-chip">{submission.score} 分</span>
          )}
        </div>
      </div>
      <div className="long-text">{submission.content || "学生仅提交了图片。"}</div>
      {submission.images.length > 0 && (
        <div className="attachment-list">
          {submission.images.map((image) => (
            <button
              type="button"
              className="attachment-item"
              key={image.download_url}
              onClick={() =>
                downloadFile(image.download_url, image.file_name).catch((downloadError) =>
                  setError(messageFor(downloadError)),
                )
              }
            >
              <span>{image.file_name}</span>
              <small>下载查看</small>
            </button>
          ))}
        </div>
      )}

      {submission.status === "returned" && (
        <p className="notice warning">已打回：{submission.return_reason}</p>
      )}

      {canReview && (
        <>
          <div className="segmented small">
            <button
              type="button"
              className={mode === "grade" ? "active" : ""}
              onClick={() => setMode("grade")}
            >
              评分
            </button>
            <button
              type="button"
              className={mode === "return" ? "active" : ""}
              onClick={() => setMode("return")}
            >
              打回重交
            </button>
          </div>

          {mode === "grade" ? (
            <form className="review-form" onSubmit={handleGrade}>
              <label className="form-field">
                <span>百分制分数</span>
                <input
                  type="number"
                  min={0}
                  max={100}
                  step={1}
                  required
                  value={score}
                  onChange={(event) => setScore(event.target.value)}
                />
              </label>
              <label className="form-field">
                <span>评语</span>
                <textarea
                  rows={3}
                  maxLength={5000}
                  value={feedback}
                  placeholder="指出做得好的地方和需要修改的地方"
                  onChange={(event) => setFeedback(event.target.value)}
                />
              </label>
              <button className="primary-button compact-button" type="submit" disabled={busy}>
                {busy ? "正在保存…" : "保存评分"}
              </button>
            </form>
          ) : (
            <form className="review-form" onSubmit={handleReturn}>
              <label className="form-field">
                <span>打回原因</span>
                <textarea
                  rows={3}
                  required
                  minLength={2}
                  maxLength={5000}
                  value={reason}
                  placeholder="例如：第 3 题缺少过程，请补充后重新提交"
                  onChange={(event) => setReason(event.target.value)}
                />
              </label>
              <button className="danger-button compact-button" type="submit" disabled={busy}>
                {busy ? "正在打回…" : "确认打回"}
              </button>
            </form>
          )}
        </>
      )}
      {error && <p className="notice error">{error}</p>}
    </article>
  );
}
