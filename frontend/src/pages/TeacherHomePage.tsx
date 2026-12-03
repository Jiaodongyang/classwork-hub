import { useEffect, useState } from "react";

import { getGradeDashboard } from "../api/client";
import { useAuth } from "../auth";
import { AnnouncementBoard } from "../components/AnnouncementBoard";
import { AssignmentWorkspace } from "../components/AssignmentWorkspace";
import { DashboardShell, type DashboardTab } from "../components/DashboardShell";
import { GradeStudentList } from "../components/GradeStudentList";
import { PanelState } from "../components/PanelState";
import { PaperLibrary } from "../components/PaperLibrary";
import { ProfileDialog } from "../components/ProfileDialog";
import type { GradeDashboard } from "../types";
import {
  formatDateTime,
  formatGrades,
  messageFor,
} from "../utils/format";

type TeacherTab =
  | "home"
  | "assignments"
  | "papers"
  | "announcements"
  | "students";

const TABS: DashboardTab[] = [
  { id: "home", label: "首页", shortLabel: "首页" },
  { id: "assignments", label: "作业", shortLabel: "作业" },
  { id: "papers", label: "试卷", shortLabel: "试卷" },
  { id: "announcements", label: "公告", shortLabel: "公告" },
  { id: "students", label: "学生", shortLabel: "学生" },
];

export function TeacherHomePage() {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState<TeacherTab>("home");
  const [dashboard, setDashboard] = useState<GradeDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [profileOpen, setProfileOpen] = useState(false);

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
        onTabChange={(tab) => setActiveTab(tab as TeacherTab)}
        onProfile={() => setProfileOpen(true)}
        onLogout={logout}
      >
        {activeTab === "home" && (
          <TeacherOverview
            dashboard={dashboard}
            grades={grades}
            loading={loading}
            error={error}
            onRetry={() => setRefreshKey((current) => current + 1)}
            onOpenAssignments={() => setActiveTab("assignments")}
            onOpenStudents={() => setActiveTab("students")}
          />
        )}
        {activeTab === "assignments" && (
          <AssignmentWorkspace
            role="teacher"
            grades={grades}
            onChanged={() => setRefreshKey((current) => current + 1)}
          />
        )}
        {activeTab === "papers" && (
          <PaperLibrary role="teacher" grades={grades} />
        )}
        {activeTab === "announcements" && (
          <AnnouncementBoard role="teacher" grades={grades} />
        )}
        {activeTab === "students" && <GradeStudentList grades={grades} />}
      </DashboardShell>
      <ProfileDialog
        open={profileOpen}
        onClose={() => setProfileOpen(false)}
      />
    </>
  );
}

function TeacherOverview({
  dashboard,
  grades,
  loading,
  error,
  onRetry,
  onOpenAssignments,
  onOpenStudents,
}: {
  dashboard: GradeDashboard | null;
  grades: GradeDashboard["grades"];
  loading: boolean;
  error: string;
  onRetry: () => void;
  onOpenAssignments: () => void;
  onOpenStudents: () => void;
}) {
  return (
    <section className="workspace-section">
      <article className="welcome-card teacher">
        <div>
          <p className="eyebrow">老师工作台</p>
          <h2>{formatGrades(grades)}，直接发布与批改</h2>
          <p>
            年级就是管理单元，不创建班级、不发邀请码。每个年级人数不多，
            你可以在同一账号中切换发布范围并查看对应学生。
          </p>
        </div>
        <span className="status-pill">管理 {grades.length} 个年级</span>
      </article>

      {error && (
        <PanelState title="首页数据加载失败" detail={error} tone="error" />
      )}
      {loading ? (
        <PanelState title="正在汇总三个年级的数据…" />
      ) : dashboard ? (
        <>
          <div className="metric-grid teacher-metrics">
            <article>
              <span>管理年级</span>
              <strong>{dashboard.grades.length}</strong>
              <p>{formatGrades(dashboard.grades)}</p>
            </article>
            <article>
              <span>学生人数</span>
              <strong>{dashboard.student_count}</strong>
              <p>所管理年级的学生总数</p>
            </article>
            <article>
              <span>待批改</span>
              <strong>{dashboard.pending_grading_count}</strong>
              <p>已提交、等待老师处理</p>
            </article>
            <article>
              <span>7 天内截止</span>
              <strong>{dashboard.due_soon_count}</strong>
              <p>临近截止的年级作业</p>
            </article>
          </div>

          <article className="content-panel">
            <div className="section-heading">
              <div>
                <p className="eyebrow">待办作业</p>
                <h3>尚未截止的发布任务</h3>
              </div>
              <div className="inline-actions">
                <button className="text-button" type="button" onClick={onOpenStudents}>
                  查看学生
                </button>
                <button
                  className="text-button"
                  type="button"
                  onClick={onOpenAssignments}
                >
                  全部作业
                </button>
              </div>
            </div>
            {dashboard.todo_assignments.length === 0 ? (
              <PanelState
                title="当前没有进行中的作业"
                detail="进入“作业”页，选择年级后即可发布。"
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
                      <span className="status-chip">查看</span>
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
                <h3>已发布公告</h3>
              </div>
            </div>
            {dashboard.recent_announcements.length === 0 ? (
              <PanelState title="暂时没有公告" />
            ) : (
              <div className="announcement-list compact-list">
                {dashboard.recent_announcements.map((announcement) => (
                  <div className="announcement-card static-card" key={announcement.id}>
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
                  </div>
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
