import { useState, type FormEvent } from "react";

import { useAuth } from "../auth";
import type { UserRole } from "../types";

type AuthMode = "login" | "register";

function readableError(error: unknown): string {
  return error instanceof Error ? error.message : "操作失败，请稍后重试";
}

export function AuthPage() {
  const { login, register, sessionExpired, acknowledgeExpiredSession } =
    useAuth();
  const [mode, setMode] = useState<AuthMode>("login");
  const [role, setRole] = useState<UserRole>("student");
  const [phone, setPhone] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function changeMode(nextMode: AuthMode): void {
    setMode(nextMode);
    setError("");
    acknowledgeExpiredSession();
  }

  function fillDemo(selectedRole: UserRole): void {
    setMode("login");
    setRole(selectedRole);
    setPhone(
      selectedRole === "teacher" ? "13800138000" : "13800138001",
    );
    setPassword("Demo1234");
    setError("");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (mode === "register" && password !== confirmPassword) {
      setError("两次输入的密码不一致");
      return;
    }
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login({ phone, password });
      } else {
        await register({ phone, name, password, role });
      }
    } catch (submitError) {
      setError(readableError(submitError));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="auth-shell">
      <section className="brand-panel" aria-label="产品介绍">
        <div className="brand-mark">班</div>
        <p className="eyebrow">Classwork Hub</p>
        <h1>班级作业，清楚一点。</h1>
        <p className="brand-copy">
          面向中小型补习班的手机端作业管理工具。发布、提交、批改和反馈，
          都在一个链接里完成。
        </p>
        <div className="brand-points">
          <span>手机优先</span>
          <span>中文界面</span>
          <span>数据留在自有服务器</span>
        </div>
      </section>

      <section className="auth-card">
        <div className="mode-tabs" role="tablist" aria-label="登录或注册">
          <button
            type="button"
            className={mode === "login" ? "active" : ""}
            onClick={() => changeMode("login")}
          >
            登录
          </button>
          <button
            type="button"
            className={mode === "register" ? "active" : ""}
            onClick={() => changeMode("register")}
          >
            注册
          </button>
        </div>

        <div className="card-heading">
          <p className="eyebrow">
            {mode === "login" ? "欢迎回来" : "建立你的账号"}
          </p>
          <h2>{mode === "login" ? "进入班课" : "选择身份并注册"}</h2>
        </div>

        {sessionExpired && (
          <div className="notice warning" role="status">
            登录状态已失效，请重新登录。
          </div>
        )}

        <form onSubmit={handleSubmit} className="auth-form">
          {mode === "register" && (
            <>
              <fieldset className="role-picker">
                <legend>我的身份</legend>
                <label className={role === "student" ? "selected" : ""}>
                  <input
                    type="radio"
                    name="role"
                    value="student"
                    checked={role === "student"}
                    onChange={() => setRole("student")}
                  />
                  <span>我是学生</span>
                  <small>加入班级、提交作业</small>
                </label>
                <label className={role === "teacher" ? "selected" : ""}>
                  <input
                    type="radio"
                    name="role"
                    value="teacher"
                    checked={role === "teacher"}
                    onChange={() => setRole("teacher")}
                  />
                  <span>我是老师</span>
                  <small>管理班级、批改反馈</small>
                </label>
              </fieldset>

              <label>
                姓名
                <input
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  placeholder="请输入真实姓名"
                  autoComplete="name"
                  minLength={2}
                  maxLength={30}
                  required
                />
              </label>
            </>
          )}

          <label>
            手机号
            <input
              value={phone}
              onChange={(event) => setPhone(event.target.value)}
              placeholder="11 位手机号"
              autoComplete="tel"
              inputMode="tel"
              pattern="1[3-9][0-9]{9}"
              maxLength={11}
              required
            />
          </label>

          <label>
            密码
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="至少 8 位，包含字母和数字"
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              minLength={8}
              maxLength={72}
              required
            />
          </label>

          {mode === "register" && (
            <label>
              确认密码
              <input
                type="password"
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
                placeholder="再输入一次密码"
                autoComplete="new-password"
                minLength={8}
                maxLength={72}
                required
              />
            </label>
          )}

          {error && (
            <div className="notice error" role="alert">
              {error}
            </div>
          )}

          <button className="primary-button" type="submit" disabled={submitting}>
            {submitting
              ? "正在处理…"
              : mode === "login"
                ? "登录"
                : "注册并进入"}
          </button>
        </form>

        {mode === "login" && (
          <div className="demo-accounts">
            <span>本地演示账号</span>
            <button type="button" onClick={() => fillDemo("student")}>
              填入学生账号
            </button>
            <button type="button" onClick={() => fillDemo("teacher")}>
              填入老师账号
            </button>
          </div>
        )}
      </section>
    </main>
  );
}
