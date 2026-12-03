import { useAuth } from "../auth";

export function TeacherHomePage() {
  const { user, logout } = useAuth();

  return (
    <main className="dashboard-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">老师工作台</p>
          <h1>{user?.name}，今天好</h1>
        </div>
        <button className="text-button" type="button" onClick={logout}>
          退出登录
        </button>
      </header>

      <section className="welcome-card teacher">
        <div>
          <p className="eyebrow">阶段 1 已接通</p>
          <h2>身份与登录状态正常</h2>
          <p>
            班级、作业和批改功能将在后续阶段接入。当前页面已经完成老师与学生的
            首页分流。
          </p>
        </div>
        <span className="status-pill">老师</span>
      </section>

      <section className="metric-grid" aria-label="后续功能概览">
        <article>
          <span>下一步</span>
          <strong>创建班级</strong>
          <p>生成 6 位邀请码</p>
        </article>
        <article>
          <span>下一步</span>
          <strong>发布作业</strong>
          <p>设置内容与截止时间</p>
        </article>
        <article>
          <span>下一步</span>
          <strong>批改反馈</strong>
          <p>评分、评语和打回</p>
        </article>
      </section>

      <section className="empty-panel">
        <div className="empty-icon">班</div>
        <h2>班级列表将在阶段 2 出现</h2>
        <p>当前版本不提供虚假的班级或作业数据。</p>
      </section>
    </main>
  );
}
