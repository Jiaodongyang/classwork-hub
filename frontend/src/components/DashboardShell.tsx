import type { ReactNode } from "react";

import type { User } from "../types";

export interface DashboardTab {
  id: string;
  label: string;
  shortLabel?: string;
}

interface DashboardShellProps {
  user: User;
  activeTab: string;
  tabs: DashboardTab[];
  onTabChange: (tab: string) => void;
  onProfile: () => void;
  onLogout: () => void;
  children: ReactNode;
}

export function DashboardShell({
  user,
  activeTab,
  tabs,
  onTabChange,
  onProfile,
  onLogout,
  children,
}: DashboardShellProps) {
  const roleLabel = user.role === "teacher" ? "老师工作台" : "学生空间";
  const gradeLabel =
    user.role === "teacher" ? `管理 ${user.grades.join("、")}` : user.grades[0];

  return (
    <main className="dashboard-shell">
      <header className="topbar">
        <div className="identity">
          <div className="avatar" aria-hidden="true">
            {user.name.slice(0, 1)}
          </div>
          <div>
            <p className="eyebrow">{roleLabel}</p>
            <h1>{user.name}</h1>
            <span className="identity-grade">{gradeLabel}</span>
          </div>
        </div>
        <div className="topbar-actions">
          <button
            className="icon-button"
            type="button"
            aria-label="打开个人资料"
            onClick={onProfile}
          >
            我的
          </button>
          <button className="icon-button muted" type="button" onClick={onLogout}>
            退出
          </button>
        </div>
      </header>

      <nav className="desktop-tabs" aria-label="主要功能">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={activeTab === tab.id ? "active" : ""}
            onClick={() => onTabChange(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      <div className="page-content">{children}</div>

      <nav className="bottom-tabs" aria-label="移动端主要功能">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={activeTab === tab.id ? "active" : ""}
            onClick={() => onTabChange(tab.id)}
          >
            <span>{tab.shortLabel ?? tab.label.slice(0, 2)}</span>
            <small>{tab.label}</small>
          </button>
        ))}
      </nav>
    </main>
  );
}
