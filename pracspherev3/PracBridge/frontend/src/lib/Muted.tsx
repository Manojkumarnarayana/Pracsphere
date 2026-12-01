import type { ReactNode } from "react";

/** Secondary text in the suite's muted colour (design token, no raw hex). */
export default function Muted({ children }: { children: ReactNode }) {
  return <span style={{ color: "var(--pr-text-muted)" }}>{children}</span>;
}
