import type { Point, Tripwire, Zone } from "./api";

export type Draft = { kind: "zone"; points: Point[] } | { kind: "line"; points: Point[] } | null;

interface Props {
  zones: Zone[];
  tripwires: Tripwire[];
  occupancy: Record<string, number>;
  draft: Draft;
  onPoint?: (p: Point) => void;
}

/** Zones and tripwires in normalised frame coordinates, drawn over the feed. Clicks add draft points while editing. */
export function ZoneLayer({ zones, tripwires, occupancy, draft, onPoint }: Props) {
  const editing = draft !== null && onPoint !== undefined;
  return (
    <>
    <svg
      className="se-zones"
      viewBox="0 0 1000 1000"
      preserveAspectRatio="none"
      data-editing={editing}
      aria-label={editing ? "Click on the frame to place points" : "Zones and tripwires"}
      onClick={(e) => {
        if (!editing) return;
        const r = e.currentTarget.getBoundingClientRect();
        onPoint([Math.round(((e.clientX - r.left) / r.width) * 1000) / 1000, Math.round(((e.clientY - r.top) / r.height) * 1000) / 1000]);
      }}
    >
      {zones.map((z) => {
        const pts = z.polygon.map(([x, y]) => `${x * 1000},${y * 1000}`).join(" ");
        const [lx, ly] = z.polygon.reduce(([ax, ay], [x, y]) => [Math.min(ax, x), Math.min(ay, y)], [1, 1]);
        const n = occupancy[z.id];
        return (
          <g key={z.id} className="se-zone" data-kind={z.kind}>
            <polygon points={pts} vectorEffect="non-scaling-stroke" />
          </g>
        );
      })}
      {tripwires.map((t) => (
        <g key={t.id} className="se-wire">
          <line x1={t.a[0] * 1000} y1={t.a[1] * 1000} x2={t.b[0] * 1000} y2={t.b[1] * 1000} vectorEffect="non-scaling-stroke" />
        </g>
      ))}
      {draft && draft.points.length > 0 && (
        <g className="se-draft">
          {draft.kind === "zone" ? (
            <polyline points={draft.points.map(([x, y]) => `${x * 1000},${y * 1000}`).join(" ")} vectorEffect="non-scaling-stroke" />
          ) : (
            draft.points.length === 2 && <line x1={draft.points[0]![0] * 1000} y1={draft.points[0]![1] * 1000} x2={draft.points[1]![0] * 1000} y2={draft.points[1]![1] * 1000} vectorEffect="non-scaling-stroke" />
          )}
          {draft.points.map(([x, y], i) => <circle key={i} cx={x * 1000} cy={y * 1000} r={9} />)}
        </g>
      )}
    </svg>
    <div className="se-zone-labels" aria-hidden="true">
      {zones.map((z) => {
        const [lx, ly] = z.polygon.reduce(([ax, ay], [x, y]) => [Math.min(ax, x), Math.min(ay, y)], [1, 1]);
        const n = occupancy[z.id];
        return <span key={z.id} data-kind={z.kind} style={{ left: `${lx * 100}%`, top: `${ly * 100}%` }}>{z.name}{n !== undefined ? ` · ${n}` : ""}{z.kind === "restricted" ? " · restricted" : ""}</span>;
      })}
      {tripwires.map((t) => <span key={t.id} data-kind="wire" style={{ left: `${t.a[0] * 100}%`, top: `${t.a[1] * 100}%` }}>{t.name}</span>)}
    </div>
    </>
  );
}
