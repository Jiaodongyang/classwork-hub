interface PanelStateProps {
  title: string;
  detail?: string;
  tone?: "empty" | "error";
}

export function PanelState({
  title,
  detail,
  tone = "empty",
}: PanelStateProps) {
  return (
    <div className={`panel-state ${tone}`} role={tone === "error" ? "alert" : undefined}>
      <span className="panel-state-mark">{tone === "error" ? "!" : "·"}</span>
      <strong>{title}</strong>
      {detail && <p>{detail}</p>}
    </div>
  );
}
