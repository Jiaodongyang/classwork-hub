import { useEffect, useState, type FormEvent } from "react";

import { useAuth } from "../auth";
import { GRADES, type Grade } from "../types";
import { GradePicker } from "./GradePicker";

interface ProfileDialogProps {
  open: boolean;
  onClose: () => void;
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "long",
    day: "numeric",
  }).format(new Date(value));
}

function messageFor(error: unknown): string {
  return error instanceof Error ? error.message : "保存失败，请稍后重试";
}

export function ProfileDialog({ open, onClose }: ProfileDialogProps) {
  const { user, updateProfile } = useAuth();
  const [name, setName] = useState("");
  const [grades, setGrades] = useState<Grade[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!open) {
      return;
    }
    setName(user?.name ?? "");
    setGrades([...(user?.grades ?? [])]);
    setError("");
    setSaved(false);

    function handleKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        onClose();
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose, open, user?.grades, user?.name]);

  if (!open || !user) {
    return null;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const currentUser = user;
    if (!currentUser) {
      return;
    }
    setError("");
    setSaved(false);
    if (!grades.length) {
      setError(
        currentUser.role === "student"
          ? "请选择你的年级"
          : "老师至少选择一个管理年级",
      );
      return;
    }
    setSaving(true);
    try {
      await updateProfile({ name, grades });
      setSaved(true);
    } catch (submitError) {
      setError(messageFor(submitError));
    } finally {
      setSaving(false);
    }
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
        className="profile-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="profile-dialog-title"
      >
        <div className="dialog-heading">
          <div>
            <p className="eyebrow">账号资料</p>
            <h2 id="profile-dialog-title">我的信息</h2>
          </div>
          <button
            className="dialog-close"
            type="button"
            aria-label="关闭"
            onClick={onClose}
          >
            ×
          </button>
        </div>

        <dl className="profile-facts">
          <div>
            <dt>手机号</dt>
            <dd>{user.phone}</dd>
          </div>
          <div>
            <dt>身份</dt>
            <dd>{user.role === "teacher" ? "老师" : "学生"}</dd>
          </div>
          <div>
            <dt>注册时间</dt>
            <dd>{formatDate(user.created_at)}</dd>
          </div>
        </dl>

        <form className="profile-form" onSubmit={handleSubmit}>
          <label className="form-field">
            <span>显示姓名</span>
            <input
              required
              minLength={2}
              maxLength={30}
              value={name}
              onChange={(event) => {
                setName(event.target.value);
                setSaved(false);
              }}
              autoComplete="name"
            />
          </label>

          <div className="grade-select-block">
            <span className="field-label">
              {user.role === "teacher" ? "管理年级" : "所在年级"}
            </span>
            <GradePicker
              selected={grades}
              available={[...GRADES]}
              onChange={(nextGrades) => {
                setGrades(nextGrades);
                setSaved(false);
              }}
              single={user.role === "student"}
            />
          </div>

          {error && (
            <p className="notice error" role="alert">
              {error}
            </p>
          )}
          {saved && (
            <p className="notice success" role="status">
              姓名和年级已保存，退出后重新登录仍会保留。
            </p>
          )}
          <button className="primary-button" type="submit" disabled={saving}>
            {saving ? "正在保存…" : "保存资料"}
          </button>
        </form>

        <p className="profile-hint">
          手机号和身份首版不能自行修改。微信一键注册需要公众号或开放平台
          AppID、回调域名及手机号绑定能力，配置完成后再接入。
        </p>
      </section>
    </div>
  );
}
