export interface CountListProps {
  counts: readonly (readonly [name: string, count: number])[];
  /** Shown when nothing is detected. Teaches rather than says "nothing here". */
  empty?: string;
  max?: number;
}

export function CountList({ counts, empty = "No objects above the confidence threshold.", max = 4 }: CountListProps) {
  if (counts.length === 0) return <p className="ek-counts__empty">{empty}</p>;
  const shown = counts.slice(0, max);
  const hidden = counts.length - shown.length;
  return (
    <>
      <ul className="ek-counts">
        {shown.map(([name, count]) => (
          <li className="ek-counts__row" key={name}>
            <span className="ek-counts__n">{count}</span>
            <span className="ek-counts__name">{name}</span>
          </li>
        ))}
      </ul>
      {hidden > 0 && (
        <p className="ek-counts__empty" style={{ marginTop: 14 }}>
          and {hidden} more {hidden === 1 ? "class" : "classes"}
        </p>
      )}
    </>
  );
}
