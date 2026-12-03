import { useState, type FormEvent } from "react";

import { useAuth } from "../auth";
import { GradePicker } from "../components/GradePicker";
import { GRADES, type Grade, type UserRole } from "../types";

type AuthMode = "login" | "register";

function readableError(error: unknown): string {
  return error instanceof Error ? error.message : "操作失败，请稍后重试";
}

export function AuthPage() {
  const { login, register, sessionExpired, acknowledgeExpiredSession } =
    useAuth();
  const [mode, setMode] = useState<AuthMode>("login");
  const [role, setRole] = useState<UserRole>("student");
  const [studentGrade, setStudentGrade] = useState<Grade | null>(null);
  const [teacherGrades, setTeacherGrades] = useState<Grade[]>([...GRADES]);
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

  function changeRole(nextRole: UserRole): void {
    setRole(nextRole);
    setError("");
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
    if (mode === "register" && role === "student" && !studentGrade) {
      setError("请先选择你的年级");
      return;
    }
    if (mode === "register" && role === "teacher" && !teacherGrades.length) {
      setError("老师至少选择一个管理年级");
      return;
    }

    setSubmitting(true);
    try {
      if (mode === "login") {
        await login({ phone, password });
      } else {
        await register({
          phone,
          name,
          password,
          role,
          grades:
            role === "student"
              ? [studentGrade as Grade]
              : teacherGrades,
        });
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
        <div className="brand-mark">课</div>
        <p className="eyebrow">Classwork Hub</p>
        <h1>作业和反馈，别再散落。</h1>
        <p className="brand-copy">
          面向小班教学的手机端作业空间。学生按年级进入，老师直接向高一、
          高二、高三发布作业、试卷和公告。
        </p>
        <div className="brand-points">
          <span>年级直达</span>
          <span>无需邀请码</span>
          <span>手机优先</span>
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
            {mode === "login" ? "欢迎回来" : "一次填写，账号即保存"}
          </p>
          <h2>{mode === "login" ? "进入你的年级空间" : "选择身份和年级"}</h2>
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
                    onChange={() => changeRole("student")}
                  />
                  <span>我是学生</span>
                  <small>选择一个年级，查看本年级任务</small>
                </label>
                <label className={role === "teacher" ? "selected" : ""}>
                  <input
                    type="radio"
                    name="role"
                    value="teacher"
                    checked={role === "teacher"}
                    onChange={() => changeRole("teacher")}
                  />
                  <span>我是老师</span>
                  <small>默认管理高一、高二、高三</small>
                </label>
              </fieldset>

              {role === "student" ? (
                <div className="grade-select-block">
                  <span className="field-label">你的年级</span>
                  <GradePicker
                    selected={studentGrade ? [studentGrade] : []}
                    available={[...GRADES]}
                    onChange={(grades) => {
                      setStudentGrade(grades[grades.length - 1] ?? null);
                      setError("");
                    }}
                    single
                  />
                  <small>注册后进入对应年级，内容自动匹配。</small>
                </div>
              ) : (
                <div className="grade-select-block">
                  <span className="field-label">管理年级</span>
                  <GradePicker
                    selected={teacherGrades}
                    available={[...GRADES]}
                    onChange={setTeacherGrades}
                  />
                  <small>可以同时管理三个年级，之后可在个人资料中调整。</small>
                </div>
              )}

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
                : role === "student"
                  ? `进入${studentGrade ?? "所选年级"}`
                  : "保存账号并进入工作台"}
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
