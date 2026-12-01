import { DownOutlined, RightOutlined } from "@ant-design/icons";
import type { ReactNode } from "react";
import { useState } from "react";
import type { Suite } from "../api/ops";
import { SUITES } from "../api/ops";

/** The section a stack is shown under; falls back to its group when the API predates `suite`.
 * "self" is PracDevOps itself: shown on its own above the sections, never in a section's bulk action. */
export function suiteOf(r: { name: string; group: string; suite?: Suite | "self" }): Suite | "self" {
  if (r.suite) return r.suite;
  if (r.name === "PracDevOps") return "self";
  return r.group === "platform" || r.group === "si" ? r.group : "functional";
}

export type OpenMap = Record<Suite, boolean>;
const ALL_CLOSED: OpenMap = { platform: false, functional: false, si: false };
const ALL_OPEN: OpenMap = { platform: true, functional: true, si: true };

function load(key: string): OpenMap {
  try {
    const raw = localStorage.getItem(key);
    return raw ? { ...ALL_CLOSED, ...(JSON.parse(raw) as Partial<OpenMap>) } : ALL_CLOSED;
  } catch {
    return ALL_CLOSED;
  }
}

/**
 * Which suite sections are open on one screen. Every section starts collapsed; the choice is remembered per
 * browser under `storageKey` (a convenience only: blocked storage just means it is not remembered).
 */
export function useSuiteOpen(storageKey: string) {
  const [open, setOpenState] = useState<OpenMap>(() => load(storageKey));
  const set = (v: OpenMap) => {
    setOpenState(v);
    try { localStorage.setItem(storageKey, JSON.stringify(v)); } catch { /* not remembered */ }
  };
  const allOpen = SUITES.every(({ key }) => open[key]);
  return {
    open,
    allOpen,
    toggle: (k: Suite) => set({ ...open, [k]: !open[k] }),
    toggleAll: () => set(allOpen ? ALL_CLOSED : ALL_OPEN),
  };
}

/** A section header that opens and closes its section (click, Enter or Space). */
export function SuiteTitle({ title, open, onToggle, children }: { title: string; open: boolean; onToggle: () => void; children?: ReactNode }) {
  return (
    <span role="button" tabIndex={0} aria-expanded={open} style={{ cursor: "pointer", userSelect: "none" }}
      onClick={onToggle} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onToggle(); } }}>
      {open ? <DownOutlined style={{ fontSize: 12, marginRight: 8 }} /> : <RightOutlined style={{ fontSize: 12, marginRight: 8 }} />}
      {title}{children && <>{" "}{children}</>}
    </span>
  );
}
