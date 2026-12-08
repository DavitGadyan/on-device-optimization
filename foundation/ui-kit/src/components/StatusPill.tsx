export type Tone = "live" | "idle" | "warn" | "error";

export function Dot({ tone = "idle" }: { tone?: Tone }) {
  return <span className="ek-dot" data-tone={tone} aria-hidden="true" />;
}

export interface StatusPillProps {
  label: string;
  tone?: Tone;
  /** Spoken status for screen readers, e.g. "Desktop twin, live". */
  title?: string;
}

/** Status is always a dot plus words, never colour alone. */
export function StatusPill({ label, tone = "idle", title }: StatusPillProps) {
  return (
    <span className="ek-pill" role="status" aria-label={title ?? label}>
      <Dot tone={tone} />
      {label}
    </span>
  );
}
