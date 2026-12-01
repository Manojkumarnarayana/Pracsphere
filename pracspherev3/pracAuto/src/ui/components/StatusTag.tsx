// StatusTag for the extension UI (DESIGN.md 3.2): label + tone from the raw status code. The extension carries the
// tokens only (no antd), so this is a small local chip on var(--pr-<tone>-bg|fg). gap1 P0-05.
export type Tone = "green" | "blue" | "orange" | "red" | "slate";

const TONES: Record<string, Tone> = {
  completed: "green",
  pending: "blue",
  claimed: "blue",
  running: "blue",
  paused: "orange",
  manual_action_required: "orange",
  not_implemented: "orange",
  failed: "red",
  cancelled: "slate"
};

const LABELS: Record<string, string> = {
  manual_action_required: "Needs you",
  not_implemented: "Not implemented"
};

export function statusTone(status?: string): Tone {
  return TONES[String(status || "").toLowerCase()] || "slate";
}

export function statusLabel(status?: string): string {
  const s = String(status || "").toLowerCase();
  if (LABELS[s]) return LABELS[s];
  return s ? s.charAt(0).toUpperCase() + s.slice(1).replace(/_/g, " ") : "Unknown";
}

export function StatusTag({ status }: { status?: string }) {
  return (
    <span className={`status-tag status-tag-${statusTone(status)}`} data-status={status || "unknown"}>
      {statusLabel(status)}
    </span>
  );
}
