import { useEffect, useState, type FormEvent } from "react";

import { joinClass, listClasses } from "../api/client";
import { useAuth } from "../auth";
import type { ClassSummary } from "../types";

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "short",
    day: "numeric",
  }).format(new Date(value));
}

function messageFor(error: unknown): string {
  return error instanceof Error ? error.message : "操作失败，请稍后重试";
}

export function StudentHomePage() {
  const { user, logout } = useAuth();
  const [classes, setClasses] = useState<ClassSummary[]>([]);
  const [inviteCode, setInviteCode] = useState("");
  const [loadingClasses, setLoadingClasses] = useState(true);
  const [classesError, setClassesError] = useState<string | null>(null);
  const [joining, setJoining] = useState(false);
  const [joinError, setJoinError] = useState<string | null>(null);
  const [joinedClass, setJoinedClass] = useState<ClassSummary | null>(null);

  useEffect(() => {
    let active = true;

    listClasses()
      .then((result) => {
        if (active) {
          setClasses(result);
          setClassesError(null);
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setClassesError(messageFor(error));
        }
      })
      .finally(() => {
        if (active) {
          setLoadingClasses(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  async function handleJoin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setJoining(true);
    setJoinError(null);
    setJoinedClass(null);

    try {
      const classroom = await joinClass({ invite_code: inviteCode });
      setClasses((current) => [
        classroom,
        ...current.filter((item) => item.id !== classroom.id),
      ]);
      setJoinedClass(classroom);
      setInviteCode("");
    } catch (error) {
      setJoinError(messageFor(error));
    } finally {
      setJoining(false);
    }
  }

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
          <p className="eyebrow">班级功能已接通</p>
          <h2>输入邀请码加入班级</h2>
          <p>
            这里是等待设计草图期间使用的简单功能版。你可以查看已经加入的班级，
            一个账号可以同时加入多个班级。
          </p>
        </div>
        <span className="status-pill">学生</span>
      </section>

      <section className="class-panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">加入班级</p>
            <h2>输入 6 位邀请码</h2>
          </div>
        </div>
        <form className="class-form" onSubmit={handleJoin}>
          <label className="form-field">
            <span>邀请码</span>
            <input
              className="invite-input"
              required
              minLength={6}
              maxLength={6}
              autoCapitalize="characters"
              autoComplete="off"
              spellCheck={false}
              value={inviteCode}
              placeholder="例如：A7K9M2"
              onChange={(event) =>
                setInviteCode(
                  event.target.value
                    .replace(/[^a-z0-9]/gi, "")
                    .slice(0, 6)
                    .toUpperCase(),
                )
              }
            />
          </label>
          {joinError && (
            <p className="notice error" role="alert">
              {joinError}
            </p>
          )}
          <button
            className="primary-button"
            type="submit"
            disabled={joining || inviteCode.length !== 6}
          >
            {joining ? "正在加入…" : "加入班级"}
          </button>
        </form>
        {joinedClass && (
          <div className="notice success" role="status">
            已加入“{joinedClass.name}”，任课老师是 {joinedClass.teacher_name}。
          </div>
        )}
      </section>

      <section className="class-panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">我的班级</p>
            <h2>共 {classes.length} 个</h2>
          </div>
          <span>按加入时间排序</span>
        </div>

        {classesError && (
          <p className="notice error" role="alert">
            {classesError}
          </p>
        )}
        {loadingClasses ? (
          <p className="inline-loading">正在读取班级…</p>
        ) : classes.length === 0 ? (
          <div className="empty-state">
            <p>还没有加入班级</p>
            <small>向老师获取 6 位邀请码后，在上方输入即可加入。</small>
          </div>
        ) : (
          <div className="class-list">
            {classes.map((classroom) => (
              <article className="class-card" key={classroom.id}>
                <div className="class-card-heading">
                  <div>
                    <span className="class-tag">
                      {classroom.subject} · {classroom.grade}
                    </span>
                    <h3>{classroom.name}</h3>
                  </div>
                  <strong>{classroom.member_count} 人</strong>
                </div>
                <p className="class-meta">
                  任课老师：{classroom.teacher_name}
                  {classroom.joined_at
                    ? ` · ${formatDate(classroom.joined_at)} 加入`
                    : ""}
                </p>
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
