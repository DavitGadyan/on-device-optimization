import type { ReactNode } from "react";

export interface AppBarProps {
  /** Application name, shown as the wordmark. */
  name: string;
  /** What is running right now: model, runtime, precision, input size. */
  identity?: readonly string[];
  /** Right-hand slot, normally a StatusPill. */
  end?: ReactNode;
}

export function AppBar({ name, identity = [], end }: AppBarProps) {
  return (
    <header className="ek-appbar">
      <h1 className="ek-appbar__name">{name}</h1>
      {identity.length > 0 && (
        <ul className="ek-appbar__identity" aria-label="Running configuration">
          {identity.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      )}
      {end && <div className="ek-appbar__end">{end}</div>}
    </header>
  );
}
