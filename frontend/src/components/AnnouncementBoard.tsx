import { useEffect, useState, type FormEvent } from "react";

import {
  createGradeAnnouncement,
  deleteAnnouncement,
  listGradeAnnouncements,
  updateAnnouncement,
} from "../api/client";
import type { Announcement, Grade, UserRole } from "../types";
import { formatDateTime, formatGrades, messageFor } from "../utils/format";
import { GradePicker } from "./GradePicker";
import { PanelState } from "./PanelState";

interface AnnouncementBoardProps {
  role: UserRole;
  grades: Grade[];
}

export function AnnouncementBoard({ role, grades }: AnnouncementBoardProps) {
  const [announcements, setAnnouncements] = useState<Announcement[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    listGradeAnnouncements()
      .then((rows) => {
        if (active) {
          setAnnouncements(rows);
        }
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
  }, [refreshKey]);

  function refresh(): void {
    setRefreshKey((current) => current + 1);
  }

  async function handleDelete(announcement: Announcement): Promise<void> {
    if (!window.confirm(`确定删除公告“${announcement.title}”吗？`)) {
      return;
    }
    try {
      await deleteAnnouncement(announcement.id);
      if (selectedId === announcement.id) {
        setSelectedId(null);
      }
      refresh();
    } catch (deleteError) {
      setError(messageFor(deleteError));
    }
  }

  const selected = announcements.find((item) => item.id === selectedId) ?? null;

  if (selected) {
    return (
      <section className="workspace-section detail-view">
        <div className="detail-toolbar">
          <button
            className="back-button"
            type="button"
            onClick={() => {
              setSelectedId(null);
              setEditingId(null);
            }}
          >
            ← 返回公告列表
          </button>
          {role === "teacher" && (
            <div className="inline-actions">
              <button
                className="secondary-button"
                type="button"
                onClick={() =>
                  setEditingId((current) =>
                    current === selected.id ? null : selected.id,
                  )
                }
              >
                {editingId === selected.id ? "收起编辑" : "编辑"}
              </button>
              <button
                className="danger-text-button"
                type="button"
                onClick={() => handleDelete(selected)}
              >
                删除
              </button>
            </div>
          )}
        </div>

        {editingId === selected.id && (
          <AnnouncementEditForm
            announcement={selected}
            onSaved={() => {
              setEditingId(null);
              refresh();
            }}
          />
        )}

        <article className="detail-hero announcement-detail">
          <div className="tag-row">
            {selected.target_grades.map((grade) => (
              <span className="grade-tag" key={grade}>
                {grade}
              </span>
            ))}
          </div>
          <h2>{selected.title}</h2>
          <div className="detail-meta">
            <span>{selected.teacher_name}</span>
            <span>{formatDateTime(selected.created_at)} 发布</span>
            <span>{formatGrades(selected.target_grades)}</span>
          </div>
          <div className="long-text">{selected.content}</div>
        </article>
      </section>
    );
  }

  return (
    <section className="workspace-section">
      <div className="section-heading">
        <div>
          <p className="eyebrow">通知中心</p>
          <h2>{role === "teacher" ? "公告管理" : `${grades[0] ?? ""}公告`}</h2>
        </div>
        {role === "teacher" && (
          <button
            className="primary-button compact-button"
            type="button"
            onClick={() => setShowCreate((current) => !current)}
          >
            {showCreate ? "收起发布框" : "发布公告"}
          </button>
        )}
      </div>

      {role === "teacher" && showCreate && (
        <AnnouncementCreateForm
          grades={grades}
          onCreated={() => {
            setShowCreate(false);
            refresh();
          }}
        />
      )}

      {error && <PanelState title="公告加载失败" detail={error} tone="error" />}
      {loading ? (
        <PanelState title="正在读取公告…" />
      ) : announcements.length === 0 ? (
        <PanelState
          title="暂时没有公告"
          detail={
            role === "teacher"
              ? "可以发布考试安排、放假通知或学习提醒。"
              : "老师发布通知后会显示在这里。"
          }
        />
      ) : (
        <div className="announcement-list">
          {announcements.map((announcement) => (
            <button
              type="button"
              className="announcement-card"
              key={announcement.id}
              onClick={() => setSelectedId(announcement.id)}
            >
              <div className="announcement-date">
                <strong>
                  {new Intl.DateTimeFormat("zh-CN", {
                    day: "2-digit",
                  }).format(new Date(announcement.created_at))}
                </strong>
                <span>
                  {new Intl.DateTimeFormat("zh-CN", {
                    month: "short",
                  }).format(new Date(announcement.created_at))}
                </span>
              </div>
              <div>
                <div className="tag-row">
                  {announcement.target_grades.map((grade) => (
                    <span className="grade-tag subtle" key={grade}>
                      {grade}
                    </span>
                  ))}
                </div>
                <h3>{announcement.title}</h3>
                <p className="clamp-two">{announcement.content}</p>
                <small>
                  {announcement.teacher_name} ·{" "}
                  {formatDateTime(announcement.created_at)}
                </small>
              </div>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}

function AnnouncementCreateForm({
  grades,
  onCreated,
}: {
  grades: Grade[];
  onCreated: () => void;
}) {
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [targetGrades, setTargetGrades] = useState<Grade[]>([...grades]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!targetGrades.length) {
      setError("至少选择一个接收年级");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      await createGradeAnnouncement({ title, content, targetGrades });
      setTitle("");
      setContent("");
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
          <p className="eyebrow">新公告</p>
          <h3>发送给指定年级</h3>
        </div>
        <span className="helper-text">学生只能看到自己年级的公告</span>
      </div>
      <div className="grade-select-block">
        <span className="field-label">接收年级</span>
        <GradePicker
          selected={targetGrades}
          available={grades.length ? grades : ["高一", "高二", "高三"]}
          onChange={setTargetGrades}
          compact
        />
      </div>
      <label className="form-field">
        <span>公告标题</span>
        <input
          required
          minLength={2}
          maxLength={120}
          value={title}
          placeholder="例如：本周六线上答疑安排"
          onChange={(event) => setTitle(event.target.value)}
        />
      </label>
      <label className="form-field">
        <span>公告内容</span>
        <textarea
          rows={5}
          required
          minLength={2}
          maxLength={10000}
          value={content}
          placeholder="填写时间、地点、准备事项等"
          onChange={(event) => setContent(event.target.value)}
        />
      </label>
      {error && <p className="notice error">{error}</p>}
      <button className="primary-button" type="submit" disabled={submitting}>
        {submitting ? "正在发布…" : "发布公告"}
      </button>
    </form>
  );
}

function AnnouncementEditForm({
  announcement,
  onSaved,
}: {
  announcement: Announcement;
  onSaved: () => void;
}) {
  const [title, setTitle] = useState(announcement.title);
  const [content, setContent] = useState(announcement.content);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await updateAnnouncement(announcement.id, { title, content });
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
        <span>公告标题</span>
        <input
          required
          value={title}
          onChange={(event) => setTitle(event.target.value)}
        />
      </label>
      <label className="form-field">
        <span>公告内容</span>
        <textarea
          rows={5}
          required
          value={content}
          onChange={(event) => setContent(event.target.value)}
        />
      </label>
      {error && <p className="notice error">{error}</p>}
      <button className="primary-button compact-button" type="submit" disabled={saving}>
        {saving ? "正在保存…" : "保存修改"}
      </button>
    </form>
  );
}
