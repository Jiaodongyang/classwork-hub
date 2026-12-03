import { useEffect, useState } from "react";

import { listGradeStudents } from "../api/client";
import { GRADES, type Grade, type GradeStudent } from "../types";
import { formatDate, messageFor } from "../utils/format";
import { PanelState } from "./PanelState";

interface GradeStudentListProps {
  grades: Grade[];
}

export function GradeStudentList({ grades }: GradeStudentListProps) {
  const [students, setStudents] = useState<GradeStudent[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    listGradeStudents()
      .then((rows) => {
        if (active) {
          setStudents(rows);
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

  const normalizedQuery = query.trim().toLocaleLowerCase("zh-CN");
  const filtered = normalizedQuery
    ? students.filter(
        (student) =>
          student.name.toLocaleLowerCase("zh-CN").includes(normalizedQuery) ||
          student.phone.includes(normalizedQuery),
      )
    : students;

  return (
    <section className="workspace-section">
      <div className="section-heading">
        <div>
          <p className="eyebrow">学生名册</p>
          <h2>我管理的年级学生</h2>
        </div>
        <button
          className="secondary-button"
          type="button"
          onClick={() => setRefreshKey((current) => current + 1)}
          disabled={loading}
        >
          刷新名单
        </button>
      </div>

      <div className="info-strip">
        <span>当前共 {students.length} 名学生</span>
        <strong>{grades.join("、")}</strong>
      </div>

      <label className="search-field">
        <span className="sr-only">搜索学生</span>
        <input
          value={query}
          placeholder="按姓名或手机号搜索"
          onChange={(event) => setQuery(event.target.value)}
        />
      </label>

      {error && <PanelState title="学生名单加载失败" detail={error} tone="error" />}
      {loading ? (
        <PanelState title="正在读取学生名单…" />
      ) : filtered.length === 0 ? (
        <PanelState
          title={query ? "没有匹配的学生" : "对应年级还没有学生"}
          detail={query ? "请换一个姓名或手机号试试。" : "学生注册时选择年级后会自动出现在这里。"}
        />
      ) : (
        <div className="grade-student-groups">
          {GRADES.filter((item) => grades.includes(item)).map((gradeName) => {
            const gradeStudents = filtered.filter((student) =>
              student.grades.includes(gradeName),
            );
            if (!gradeStudents.length) {
              return null;
            }
            return (
              <article className="grade-student-group" key={gradeName}>
                <div className="grade-group-heading">
                  <h3>{gradeName}</h3>
                  <span>{gradeStudents.length} 人</span>
                </div>
                <div className="grade-student-list">
                  {gradeStudents.map((student) => (
                    <div className="grade-student-row" key={student.id}>
                      <div className="student-avatar" aria-hidden="true">
                        {student.name.slice(0, 1)}
                      </div>
                      <div>
                        <strong>{student.name}</strong>
                        <span>{student.phone}</span>
                      </div>
                      <small>{formatDate(student.created_at)} 注册</small>
                    </div>
                  ))}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
