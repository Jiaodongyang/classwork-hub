import { useEffect, useState } from "react";

import { getGradeDashboard } from "../api/client";
import { useAuth } from "../auth";
import { AnnouncementBoard } from "../components/AnnouncementBoard";
import { AssignmentWorkspace } from "../components/AssignmentWorkspace";
import { DashboardShell, type DashboardTab } from "../components/DashboardShell";
import { PanelState } from "../components/PanelState";
import { PaperLibrary } from "../components/PaperLibrary";
import { ProfileDialog } from "../components/ProfileDialog";
import type { GradeDashboard } from "../types";
import {
  formatDateTime,
  formatGrades,
  messageFor,
  submissionLabel,
} from "../utils/format";

type StudentTab = "home" | "assignments" | "papers";

const TABS: DashboardTab[] = [
  { id: "home", label: "首页", shortLabel: "首页" },
  { id: "assignments", label: "作业", shortLabel: "作业" },
  { id: "papers", label: "试卷", shortLabel: "试卷" },
];

export function StudentHomePage() {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState<StudentTab>("home");
  const [dashboard, setDashboard] = useState<GradeDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [profileOpen, setProfileOpen] = useState(false);
  const [announcementOpen, setAnnouncementOpen] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    getGradeDashboard()
      .then((data) => {
        if (active) {
          setDashboard(data);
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

  if (!user) {
    return null;
  }

  const grades = user.grades;

  return (
    <>
      <DashboardShell
        user={user}
        activeTab={activeTab}
        tabs={TABS}
        onTabChange={(tab) => setActiveTab(tab as StudentTab)}
        onProfile={() => setProfileOpen(true)}
        onLogout={logout}
      >
        {activeTab === "home" && (
          <StudentOverview
            dashboard={dashboard}
            grades={grades}
            loading={loading}
            error={error}
            onRetry={() => setRefreshKey((current) => current + 1)}
            onOpenAssignments={() => setActiveTab("assignments")}
            onOpenAnnouncements={() => setAnnouncementOpen(true)}
          />
        )}
        {activeTab === "assignments" && (
          <AssignmentWorkspace
            role="student"
            grades={grades}
            onChanged={() => setRefreshKey((current) => current + 1)}
          />
        )}
        {activeTab === "papers" && (
          <PaperLibrary role="student" grades={grades} />
        )}
      </DashboardShell>
      <StudentAnnouncementDrawer
        open={announcementOpen}
        grades={grades}
        onClose={() => setAnnouncementOpen(false)}
      />
      <ProfileDialog
        open={profileOpen}
        onClose={() => setProfileOpen(false)}
      />
    </>
  );
}

function StudentOverview({
  dashboard,
  grades,
  loading,
  error,
  onRetry,
  onOpenAssignments,
  onOpenAnnouncements,
}: {
  dashboard: GradeDashboard | null;
  grades: GradeDashboard["grades"];
  loading: boolean;
  error: string;
  onRetry: () => void;
  onOpenAssignments: () => void;
  onOpenAnnouncements: () => void;
}) {
  return (
    <section className="workspace-section">
      <article className="welcome-card student">
        <div>
          <p className="eyebrow">我的年级空间</p>
          <h2>{formatGrades(grades)}，先完成眼前的任务</h2>
          <p>
            这里只汇总你所在年级的作业、试卷和通知。老师发布新内容后会自动出现。
          </p>
        </div>
        <span className="status-pill">{formatGrades(grades)}</span>
      </article>

      {error && (
        <PanelState title="首页数据加载失败" detail={error} tone="error" />
      )}
      {loading ? (
        <PanelState title="正在整理本年级任务…" />
      ) : dashboard ? (
        <>
          <div className="metric-grid">
            <article>
              <span>待办作业</span>
              <strong>{dashboard.todo_assignments.length}</strong>
              <p>未提交或需要重新提交</p>
            </article>
            <article>
              <span>7 天内截止</span>
              <strong>{dashboard.due_soon_count}</strong>
              <p>注意安排提交时间</p>
            </article>
            <article>
              <span>被打回</span>
              <strong>{dashboard.returned_count}</strong>
              <p>根据老师要求修改</p>
            </article>
          </div>

          <article className="content-panel">
            <div className="section-heading">
              <div>
                <p className="eyebrow">最近待办</p>
                <h3>接下来要交的作业</h3>
              </div>
              <button
                className="text-button"
                type="button"
                onClick={onOpenAssignments}
              >
                查看全部
              </button>
            </div>
            {dashboard.todo_assignments.length === 0 ? (
              <PanelState
                title="当前没有待办"
                detail="已提交的作业可以在“作业”页查看批改结果。"
              />
            ) : (
              <div className="card-list compact-list">
                {dashboard.todo_assignments.map((assignment) => (
                  <button
                    className="assignment-card"
                    type="button"
                    key={assignment.id}
                    onClick={onOpenAssignments}
                  >
                    <div className="assignment-card-top">
                      <div>
                        <div className="tag-row">
                          {assignment.target_grades.map((grade) => (
                            <span className="grade-tag" key={grade}>
                              {grade}
                            </span>
                          ))}
                        </div>
                        <h3>{assignment.title}</h3>
                      </div>
                      <span
                        className={`status-chip ${assignment.my_submission_status ?? "idle"}`}
                      >
                        {submissionLabel(assignment.my_submission_status)}
                      </span>
                    </div>
                    <div className="card-meta">
                      <span>截止 {formatDateTime(assignment.due_at)}</span>
                      <span>{assignment.teacher_name}</span>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </article>

          <article className="content-panel">
            <div className="section-heading">
              <div>
                <p className="eyebrow">最近通知</p>
                <h3>本年级公告</h3>
              </div>
              <button
                className="text-button"
                type="button"
                onClick={onOpenAnnouncements}
              >
                查看全部公告
              </button>
            </div>
            {dashboard.recent_announcements.length === 0 ? (
              <PanelState title="暂时没有公告" />
            ) : (
              <div className="announcement-list compact-list">
                {dashboard.recent_announcements
                  .slice(0, 1)
                  .map((announcement) => (
                    <button
                      className="announcement-card"
                      type="button"
                      key={announcement.id}
                      onClick={onOpenAnnouncements}
                    >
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
                        <small>{formatDateTime(announcement.created_at)}</small>
                      </div>
                    </button>
                  ))}
              </div>
            )}
          </article>
        </>
      ) : (
        <PanelState
          title="暂时无法显示首页"
          detail="请稍后重试。"
          tone="error"
        />
      )}
      {error && (
        <button className="secondary-button" type="button" onClick={onRetry}>
          重新加载
        </button>
      )}
    </section>
  );
}

function StudentAnnouncementDrawer({
  open,
  grades,
  onClose,
}: {
  open: boolean;
  grades: GradeDashboard["grades"];
  onClose: () => void;
}) {
  useEffect(() => {
    if (!open) {
      return;
    }

    function handleKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        onClose();
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose, open]);

  if (!open) {
    return null;
  }

  return (
    <div
      className="dialog-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <section
        className="profile-dialog announcement-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="student-announcements-title"
      >
        <div className="dialog-heading">
          <div>
            <p className="eyebrow">通知中心</p>
            <h2 id="student-announcements-title">全部公告</h2>
          </div>
          <button
            className="dialog-close"
            type="button"
            aria-label="关闭公告"
            onClick={onClose}
          >
            ×
          </button>
        </div>
        <AnnouncementBoard role="student" grades={grades} />
      </section>
    </div>
  );
}
