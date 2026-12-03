import {
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type FormEvent,
} from "react";

import {
  deletePaper,
  downloadFile,
  favoritePaper,
  listFavorites,
  listPapers,
  unfavoritePaper,
  updatePaper,
  uploadPaper,
} from "../api/client";
import { GRADES, type Grade, type Paper, type UserRole } from "../types";
import {
  formatDate,
  formatFileSize,
  messageFor,
} from "../utils/format";
import { validatePaperFile } from "../utils/files";
import { FileSelectionList } from "./FileSelectionList";
import { GradePicker } from "./GradePicker";
import { PanelState } from "./PanelState";

interface PaperLibraryProps {
  role: UserRole;
  grades: Grade[];
}

export function PaperLibrary({ role, grades }: PaperLibraryProps) {
  const [papers, setPapers] = useState<Paper[]>([]);
  const [favorites, setFavorites] = useState<Paper[]>([]);
  const [view, setView] = useState<"library" | "favorites">("library");
  const [query, setQuery] = useState("");
  const [subject, setSubject] = useState("");
  const [grade, setGrade] = useState(role === "student" ? grades[0] ?? "" : "");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [showUpload, setShowUpload] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const effectiveGrade = role === "student" ? grades[0] ?? "" : grade;

  useEffect(() => {
    if (
      role === "teacher" &&
      grade &&
      grades.length > 0 &&
      !grades.includes(grade as Grade)
    ) {
      setGrade("");
    }
  }, [grade, grades, role]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    const paperRequest = listPapers({
      q: query,
      subject,
      grade: effectiveGrade,
    });
    const favoriteRequest =
      role === "student" ? listFavorites() : Promise.resolve([]);

    Promise.all([paperRequest, favoriteRequest])
      .then(([paperRows, favoriteRows]) => {
        if (!active) {
          return;
        }
        setPapers(paperRows);
        setFavorites(favoriteRows.map((item) => item.paper));
      })
      .catch((loadError: unknown) => {
        if (active) {
          setError(messageFor(loadError));
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [effectiveGrade, query, refreshKey, role, subject]);

  function refresh(): void {
    setRefreshKey((current) => current + 1);
  }

  async function toggleFavorite(paper: Paper): Promise<void> {
    setError("");
    setNotice("");
    try {
      if (paper.is_favorited) {
        await unfavoritePaper(paper.id);
      } else {
        await favoritePaper(paper.id);
      }
      refresh();
    } catch (favoriteError) {
      setError(messageFor(favoriteError));
    }
  }

  async function handleDelete(paper: Paper): Promise<void> {
    if (!window.confirm(`确定删除“${paper.title}”吗？文件也会一并删除。`)) {
      return;
    }
    try {
      await deletePaper(paper.id);
      refresh();
    } catch (deleteError) {
      setError(messageFor(deleteError));
    }
  }

  async function handleShare(paper: Paper): Promise<void> {
    setError("");
    setNotice("");
    const text = `${paper.grade}${paper.subject} · ${paper.title}`;
    const url = window.location.href;

    try {
      if (typeof navigator.share === "function") {
        await navigator.share({ title: paper.title, text, url });
        setNotice("已打开系统分享");
        return;
      }
      await navigator.clipboard.writeText(`${text}\n${url}`);
      setNotice("试卷信息和页面链接已复制");
    } catch (shareError) {
      if (shareError instanceof DOMException && shareError.name === "AbortError") {
        return;
      }
      setError("分享失败，请检查浏览器剪贴板权限后重试。");
    }
  }

  const visiblePapers = view === "favorites" ? favorites : papers;

  return (
    <section className="workspace-section">
      <div className="section-heading">
        <div>
          <p className="eyebrow">试卷资料</p>
          <h2>{role === "teacher" ? "试卷管理" : "试卷库"}</h2>
        </div>
        {role === "teacher" && (
          <button
            className="primary-button compact-button"
            type="button"
            onClick={() => setShowUpload((current) => !current)}
          >
            {showUpload ? "收起上传框" : "上传试卷"}
          </button>
        )}
      </div>

      {role === "student" && (
        <div className="segmented">
          <button
            type="button"
            className={view === "library" ? "active" : ""}
            onClick={() => setView("library")}
          >
            全部试卷
          </button>
          <button
            type="button"
            className={view === "favorites" ? "active" : ""}
            onClick={() => setView("favorites")}
          >
            我的收藏
          </button>
        </div>
      )}

      {role === "teacher" && showUpload && (
        <PaperUploadForm
          grades={grades}
          onUploaded={() => {
            setShowUpload(false);
            refresh();
          }}
        />
      )}

      {view === "library" && (
        <form
          className="filter-bar"
          onSubmit={(event) => {
            event.preventDefault();
            refresh();
          }}
        >
          <label>
            <span className="sr-only">搜索试卷</span>
            <input
              value={query}
              placeholder="搜索标题、学科或标签"
              onChange={(event) => setQuery(event.target.value)}
            />
          </label>
          <label>
            <span className="sr-only">筛选学科</span>
            <input
              value={subject}
              placeholder="学科"
              onChange={(event) => setSubject(event.target.value)}
            />
          </label>
          {role === "teacher" && (
            <label>
              <span className="sr-only">筛选年级</span>
              <select
                value={grade}
                onChange={(event) => setGrade(event.target.value)}
              >
                <option value="">全部可见试卷</option>
                {(grades.length ? grades : GRADES).map((item) => (
                  <option value={item} key={item}>
                    {item}
                  </option>
                ))}
              </select>
            </label>
          )}
          <button className="secondary-button" type="submit">
            筛选
          </button>
        </form>
      )}

      {notice && (
        <p className="notice success" role="status">
          {notice}
        </p>
      )}
      {error && <PanelState title="试卷操作失败" detail={error} tone="error" />}
      {loading ? (
        <PanelState title="正在读取试卷…" />
      ) : visiblePapers.length === 0 ? (
        <PanelState
          title={view === "favorites" ? "还没有收藏试卷" : "没有找到试卷"}
          detail={
            view === "favorites"
              ? "在试卷卡片上点击收藏，之后可以在这里快速找到。"
              : role === "teacher"
                ? "上传 PDF 或图片试卷，学生即可按年级和学科查找。"
                : "换一个年级、学科或关键词试试。"
          }
        />
      ) : (
        <div className="paper-grid">
          {visiblePapers.map((paper) => (
            <article className="paper-card" key={paper.id}>
              <div className="paper-icon" aria-hidden="true">
                {paper.mime_type.includes("pdf") ? "PDF" : "图"}
              </div>
              <div className="paper-body">
                <div>
                  <div className="tag-row">
                    <span className="grade-tag">{paper.grade}</span>
                    <span className="subject-tag">{paper.subject}</span>
                  </div>
                  <h3>{paper.title}</h3>
                  <p className="paper-meta">
                    {paper.uploader_name} · {formatDate(paper.created_at)} ·{" "}
                    {formatFileSize(paper.file_size)}
                  </p>
                  {paper.tags.length > 0 && (
                    <div className="tag-row muted-tags">
                      {paper.tags.map((tag) => (
                        <span key={tag}>#{tag}</span>
                      ))}
                    </div>
                  )}
                </div>
                <div className="paper-actions">
                  <button
                    className="primary-button compact-button"
                    type="button"
                    onClick={() =>
                      downloadFile(paper.download_url, paper.file_name).catch(
                        (downloadError) => setError(messageFor(downloadError)),
                      )
                    }
                  >
                    下载
                  </button>
                  {role === "student" && (
                    <>
                      <button
                        className={`secondary-button${paper.is_favorited ? " active" : ""}`}
                        type="button"
                        onClick={() => toggleFavorite(paper)}
                      >
                        {paper.is_favorited ? "已收藏" : "收藏"}
                      </button>
                      <button
                        className="secondary-button"
                        type="button"
                        onClick={() => handleShare(paper)}
                      >
                        分享
                      </button>
                    </>
                  )}
                  {role === "teacher" && (
                    <>
                      <button
                        className="text-button"
                        type="button"
                        onClick={() =>
                          setEditingId((current) =>
                            current === paper.id ? null : paper.id,
                          )
                        }
                      >
                        编辑
                      </button>
                      <button
                        className="danger-text-button"
                        type="button"
                        onClick={() => handleDelete(paper)}
                      >
                        删除
                      </button>
                    </>
                  )}
                </div>
                {editingId === paper.id && role === "teacher" && (
                  <PaperEditForm
                    paper={paper}
                    grades={grades}
                    onSaved={() => {
                      setEditingId(null);
                      refresh();
                    }}
                  />
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

function PaperUploadForm({
  grades,
  onUploaded,
}: {
  grades: Grade[];
  onUploaded: () => void;
}) {
  const [title, setTitle] = useState("");
  const [subject, setSubject] = useState("");
  const [grade, setGrade] = useState<Grade>(grades[0] ?? "高一");
  const [tags, setTags] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const fileInputRef = useRef<HTMLInputElement>(null);

  function handleFileSelection(event: ChangeEvent<HTMLInputElement>): void {
    const selected = event.target.files?.[0] ?? null;
    const validationError = validatePaperFile(selected);
    setFile(validationError ? null : selected);
    setError(validationError);
    event.target.value = "";
  }

  function removeFile(): void {
    setFile(null);
    setError("");
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      await uploadPaper({ title, subject, grade, tags, file });
      setTitle("");
      setSubject("");
      setTags("");
      setFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      onUploaded();
    } catch (uploadError) {
      setError(messageFor(uploadError));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="editor-card" onSubmit={handleSubmit}>
      <div className="editor-heading">
        <div>
          <p className="eyebrow">新试卷</p>
          <h3>上传 PDF 或图片</h3>
        </div>
        <span className="helper-text">图片不超过 2 MB，PDF 不超过 20 MB</span>
      </div>
      <div className="form-row">
        <label className="form-field">
          <span>试卷标题</span>
          <input
            required
            minLength={2}
            maxLength={160}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
        </label>
        <label className="form-field">
          <span>学科</span>
          <input
            required
            minLength={2}
            maxLength={40}
            value={subject}
            placeholder="例如：数学"
            onChange={(event) => setSubject(event.target.value)}
          />
        </label>
      </div>
      <div className="grade-select-block">
        <span className="field-label">适用年级</span>
        <GradePicker
          selected={[grade]}
          available={grades.length ? grades : [...GRADES]}
          onChange={(next) => setGrade(next[next.length - 1] ?? "高一")}
          single
          compact
        />
      </div>
      <label className="form-field">
        <span>标签（逗号分隔）</span>
        <input
          value={tags}
          placeholder="例如：期中, 函数, 提高卷"
          onChange={(event) => setTags(event.target.value)}
        />
      </label>
      <label className="form-field">
        <span>选择文件</span>
        <input
          ref={fileInputRef}
          type="file"
          required
          accept=".pdf,image/*"
          onChange={handleFileSelection}
        />
      </label>
      <FileSelectionList files={file ? [file] : []} onRemove={removeFile} />
      {error && <p className="notice error">{error}</p>}
      <button className="primary-button" type="submit" disabled={submitting}>
        {submitting ? "正在上传…" : "上传到试卷库"}
      </button>
    </form>
  );
}

function PaperEditForm({
  paper,
  grades,
  onSaved,
}: {
  paper: Paper;
  grades: Grade[];
  onSaved: () => void;
}) {
  const [title, setTitle] = useState(paper.title);
  const [subject, setSubject] = useState(paper.subject);
  const [grade, setGrade] = useState<Grade>(paper.grade as Grade);
  const [tags, setTags] = useState(paper.tags.join(", "));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const gradeOptions = Array.from(
    new Set<Grade>([
      paper.grade as Grade,
      ...(grades.length ? grades : [...GRADES]),
    ]),
  );

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await updatePaper(paper.id, {
        title,
        subject,
        grade,
        tags: tags
          .split(/[,，]/)
          .map((item) => item.trim())
          .filter(Boolean),
      });
      onSaved();
    } catch (saveError) {
      setError(messageFor(saveError));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="inline-editor" onSubmit={handleSubmit}>
      <label className="form-field">
        <span>标题</span>
        <input
          required
          value={title}
          onChange={(event) => setTitle(event.target.value)}
        />
      </label>
      <div className="form-row">
        <label className="form-field">
          <span>学科</span>
          <input
            required
            value={subject}
            onChange={(event) => setSubject(event.target.value)}
          />
        </label>
        <label className="form-field">
          <span>年级</span>
          <select
            value={grade}
            onChange={(event) => setGrade(event.target.value as Grade)}
          >
            {gradeOptions.map((item) => (
              <option value={item} key={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label className="form-field">
        <span>标签</span>
        <input value={tags} onChange={(event) => setTags(event.target.value)} />
      </label>
      {error && <p className="notice error">{error}</p>}
      <button className="primary-button compact-button" type="submit" disabled={saving}>
        {saving ? "正在保存…" : "保存修改"}
      </button>
    </form>
  );
}
