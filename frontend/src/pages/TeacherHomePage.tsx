import { useEffect, useState, type FormEvent } from "react";

import {
  createClass,
  listClassMembers,
  listClasses,
} from "../api/client";
import { useAuth } from "../auth";
import type {
  ClassMember,
  ClassSummary,
  CreateClassPayload,
} from "../types";

const EMPTY_FORM: CreateClassPayload = {
  name: "",
  subject: "",
  grade: "",
};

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

export function TeacherHomePage() {
  const { user, logout } = useAuth();
  const [classes, setClasses] = useState<ClassSummary[]>([]);
  const [form, setForm] = useState<CreateClassPayload>(EMPTY_FORM);
  const [loadingClasses, setLoadingClasses] = useState(true);
  const [classesError, setClassesError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [createdClass, setCreatedClass] = useState<ClassSummary | null>(null);
  const [copiedClassId, setCopiedClassId] = useState<number | null>(null);
  const [expandedClassId, setExpandedClassId] = useState<number | null>(null);
  const [membersByClass, setMembersByClass] = useState<
    Record<number, ClassMember[]>
  >({});
  const [loadingMembersId, setLoadingMembersId] = useState<number | null>(null);
  const [membersError, setMembersError] = useState<string | null>(null);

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

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreating(true);
    setCreateError(null);
    setCreatedClass(null);

    try {
      const classroom = await createClass(form);
      setClasses((current) => [classroom, ...current]);
      setCreatedClass(classroom);
      setForm(EMPTY_FORM);
    } catch (error) {
      setCreateError(messageFor(error));
    } finally {
      setCreating(false);
    }
  }

  async function copyInviteCode(classroom: ClassSummary) {
    try {
      await navigator.clipboard.writeText(classroom.invite_code);
      setCopiedClassId(classroom.id);
      window.setTimeout(() => {
        setCopiedClassId((current) =>
          current === classroom.id ? null : current,
        );
      }, 1800);
    } catch {
      setClassesError("复制失败，请长按邀请码手动复制");
    }
  }

  async function toggleMembers(classroom: ClassSummary) {
    if (expandedClassId === classroom.id) {
      setExpandedClassId(null);
      return;
    }

    setExpandedClassId(classroom.id);
    setMembersError(null);
    if (membersByClass[classroom.id]) {
      return;
    }

    setLoadingMembersId(classroom.id);
    try {
      const members = await listClassMembers(classroom.id);
      setMembersByClass((current) => ({
        ...current,
        [classroom.id]: members,
      }));
    } catch (error) {
      setMembersError(messageFor(error));
    } finally {
      setLoadingMembersId(null);
    }
  }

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
          <p className="eyebrow">班级功能已接通</p>
          <h2>创建班级，分享邀请码</h2>
          <p>
            这里是等待设计草图期间使用的简单功能版。建班、邀请码和成员名单已经可以
            实际使用，后续会按草图统一调整页面。
          </p>
        </div>
        <span className="status-pill">老师</span>
      </section>

      <section className="class-panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">新班级</p>
            <h2>填写基本信息</h2>
          </div>
        </div>
        <form className="class-form" onSubmit={handleCreate}>
          <label className="form-field">
            <span>班级名称</span>
            <input
              required
              minLength={2}
              maxLength={80}
              value={form.name}
              placeholder="例如：初二数学 A 班"
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  name: event.target.value,
                }))
              }
            />
          </label>
          <div className="form-row">
            <label className="form-field">
              <span>学科</span>
              <input
                required
                minLength={2}
                maxLength={40}
                value={form.subject}
                placeholder="例如：数学"
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    subject: event.target.value,
                  }))
                }
              />
            </label>
            <label className="form-field">
              <span>年级</span>
              <input
                required
                minLength={2}
                maxLength={40}
                value={form.grade}
                placeholder="例如：八年级"
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    grade: event.target.value,
                  }))
                }
              />
            </label>
          </div>
          {createError && (
            <p className="notice error" role="alert">
              {createError}
            </p>
          )}
          <button className="primary-button" type="submit" disabled={creating}>
            {creating ? "正在创建…" : "创建班级并生成邀请码"}
          </button>
        </form>
        {createdClass && (
          <div className="notice success" role="status">
            “{createdClass.name}”创建成功，邀请码为{" "}
            <strong>{createdClass.invite_code}</strong>
          </div>
        )}
      </section>

      <section className="class-panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">我的班级</p>
            <h2>共 {classes.length} 个</h2>
          </div>
          <span>学生凭邀请码加入</span>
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
            <p>还没有创建班级</p>
            <small>填写上方信息后，系统会生成唯一的 6 位邀请码。</small>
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
                  创建于 {formatDate(classroom.created_at)}
                </p>
                <div className="invite-box">
                  <div>
                    <span>班级邀请码</span>
                    <strong>{classroom.invite_code}</strong>
                  </div>
                  <button
                    className="secondary-button"
                    type="button"
                    onClick={() => copyInviteCode(classroom)}
                  >
                    {copiedClassId === classroom.id ? "已复制" : "复制"}
                  </button>
                </div>
                <button
                  className="secondary-button member-toggle"
                  type="button"
                  aria-expanded={expandedClassId === classroom.id}
                  onClick={() => toggleMembers(classroom)}
                >
                  {expandedClassId === classroom.id ? "收起成员" : "查看成员"}
                </button>
                {expandedClassId === classroom.id && (
                  <div className="member-list">
                    {loadingMembersId === classroom.id ? (
                      <p className="inline-loading">正在读取成员…</p>
                    ) : membersError ? (
                      <p className="notice error" role="alert">
                        {membersError}
                      </p>
                    ) : (membersByClass[classroom.id]?.length ?? 0) === 0 ? (
                      <p className="empty-members">暂无学生加入</p>
                    ) : (
                      membersByClass[classroom.id]?.map((member) => (
                        <div className="member-item" key={member.user_id}>
                          <div>
                            <strong>{member.name}</strong>
                            <span>{member.phone}</span>
                          </div>
                          <small>{formatDate(member.joined_at)} 加入</small>
                        </div>
                      ))
                    )}
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
