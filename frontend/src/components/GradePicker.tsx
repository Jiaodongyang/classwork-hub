import type { Grade } from "../types";

interface GradePickerProps {
  selected: Grade[];
  available: Grade[];
  onChange: (grades: Grade[]) => void;
  single?: boolean;
  compact?: boolean;
}

export function GradePicker({
  selected,
  available,
  onChange,
  single = false,
  compact = false,
}: GradePickerProps) {
  function toggle(grade: Grade): void {
    if (single) {
      onChange([grade]);
      return;
    }
    onChange(
      selected.includes(grade)
        ? selected.filter((item) => item !== grade)
        : [...selected, grade],
    );
  }

  return (
    <div
      className={`grade-picker${compact ? " compact" : ""}`}
      role={single ? "radiogroup" : "group"}
      aria-label="选择年级"
    >
      {available.map((grade) => {
        const active = selected.includes(grade);
        return (
          <button
            key={grade}
            type="button"
            className={active ? "active" : ""}
            role={single ? "radio" : undefined}
            aria-checked={single ? active : undefined}
            aria-pressed={single ? undefined : active}
            onClick={() => toggle(grade)}
          >
            <span>{grade}</span>
            {!compact && <small>{active ? "已选择" : "点击选择"}</small>}
          </button>
        );
      })}
    </div>
  );
}
