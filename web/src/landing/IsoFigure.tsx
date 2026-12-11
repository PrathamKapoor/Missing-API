/**
 * Original isometric line figures for the architecture grid (FIG_01–06 slots). Each is a stack of slabs drawn
 * in a blueprint style: thin grey edges and one blue accent.
 */
const COS = Math.cos(Math.PI / 6);
const SIN = 0.5;

function slab(cx: number, cy: number, w: number, d: number, h: number) {
  // top face corners (isometric), then the two visible side faces
  const p = (x: number, y: number, z: number) => [cx + (x - y) * COS, cy + (x + y) * SIN - z] as const;
  const t = [p(0, 0, h), p(w, 0, h), p(w, d, h), p(0, d, h)];
  const b = [p(w, 0, 0), p(w, d, 0), p(0, d, 0)];
  const pts = (a: readonly (readonly [number, number])[]) => a.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  return {
    top: pts(t),
    right: pts([t[1], t[2], b[1], b[0]]),
    left: pts([t[3], t[2], b[1], b[2]]),
  };
}

export function IsoFigure({
  width,
  height,
  layers,
  accent,
  size = 0.42,
}: {
  width: number;
  height: number;
  layers: number;
  accent: number;
  size?: number;
}) {
  const w = width * size;
  const d = w * 0.62;
  const gap = Math.min(34, (height * 0.42) / layers);
  const cx = width / 2 - (w - d) * COS * 0.5;
  const base = height / 2 + (layers * gap) / 2 - (w + d) * SIN * 0.5 + 10;
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} fill="none" aria-hidden="true">
      {Array.from({ length: layers }, (_, i) => {
        const s = slab(cx, base - i * gap, w, d, 8);
        const on = i === accent;
        return (
          <g key={i} strokeWidth="1" strokeLinejoin="round">
            <polygon points={s.left} fill={on ? "#0b2f6e" : "#0c0d0f"} stroke={on ? "#2f7cf6" : "#2a2b2e"} />
            <polygon points={s.right} fill={on ? "#0a2556" : "#0a0b0d"} stroke={on ? "#2f7cf6" : "#2a2b2e"} />
            <polygon points={s.top} fill={on ? "rgba(47,124,246,.32)" : "rgba(255,255,255,.02)"} stroke={on ? "#56c2ff" : "#3a3b3e"} />
          </g>
        );
      })}
    </svg>
  );
}
