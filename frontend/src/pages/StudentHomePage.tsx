import { useAuth } from "../auth";

export function StudentHomePage() {
  const { user, logout } = useAuth();

  return (
    <main className="dashboard-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">学生空间</p>
          <h1>{user?.name}，今天好</h1>
        </div>
        <button className="text-button" type="button" onClick={logout}>
          退出登录
        </button>
      </header>

      <section className="welcome-card student">
        <div>
          <p className="eyebrow">阶段 1 已接通</p>
          <h2>账号已经准备就绪</h2>
          <p>
            加入班级、提交作业和查看反馈将在后续阶段接入。现在刷新页面也会保持
            当前登录身份。
          </p>
        </div>
        <span className="status-pill">学生</span>
      </section>

      <section className="todo-panel">
        <div className="section-heading">
          <h2>近期待办</h2>
          <span>0 项</span>
        </div>
        <div className="empty-state">
          <p>还没有加入班级</p>
          <small>拿到老师的 6 位邀请码后，即可在下一阶段加入。</small>
        </div>
      </section>

      <section className="quick-grid" aria-label="后续功能概览">
        <article>
          <strong>加入班级</strong>
          <span>输入 6 位邀请码</span>
        </article>
        <article>
          <strong>提交作业</strong>
          <span>文字与最多 9 张图片</span>
        </article>
        <article>
          <strong>试卷库</strong>
          <span>筛选、收藏与下载</span>
        </article>
      </section>
    </main>
  );
}
