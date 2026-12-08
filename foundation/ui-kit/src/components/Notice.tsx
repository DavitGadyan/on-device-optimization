import type { ReactNode } from "react";
import { Dot, type Tone } from "./StatusPill";

export function Notice({ tone = "warn", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <div className="ek-notice" data-tone={tone} role={tone === "error" ? "alert" : "note"}>
      <Dot tone={tone} />
      <div>{children}</div>
    </div>
  );
}
