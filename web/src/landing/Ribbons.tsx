import type { CSSProperties } from "react";

/**
 * Code-built light ribbons: diagonal soft bands under a grain layer, used as section backdrops.
 * Each instance only changes tone, softness and the mask that shapes the glow.
 */
type Tone = "red" | "blue" | "pink";

const TONES: Record<Tone, [string, string, string]> = {
  red: ["rgb(232, 52, 60)", "rgb(255, 112, 108)", "rgb(170, 16, 34)"],
  pink: ["rgba(255, 46, 92, 0.95)", "rgba(255, 112, 120, 0.9)", "rgba(220, 20, 32, 0.95)"],
  blue: ["rgb(24, 120, 250)", "rgb(80, 215, 255)", "rgb(8, 36, 170)"],
};

const GRAIN =
  "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 .55 0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>\")";

export function Ribbons({
  className,
  tone = "red",
  blur = 10,
  band = 64,
  angle = 45,
  mask = "radial-gradient(closest-side, #000 35%, transparent 100%)",
  style,
}: {
  className?: string;
  tone?: Tone;
  blur?: number;
  band?: number;
  angle?: number;
  mask?: string;
  style?: CSSProperties;
}) {
  const [a, b, c] = TONES[tone];
  const gap = Math.round(band * 0.28);
  const stripes = `repeating-linear-gradient(${angle}deg, transparent 0 ${gap}px, ${c} ${gap + 4}px, ${a} ${Math.round(band * 0.55)}px, ${b} ${band - gap}px, transparent ${band}px)`;
  return (
    <div className={`ma-ribbons ${className ?? ""}`} aria-hidden="true" style={style}>
      <div
        className="ma-ribbons__bands"
        style={{ backgroundImage: stripes, filter: `blur(${blur}px)`, WebkitMaskImage: mask, maskImage: mask }}
      />
      <div className="ma-ribbons__grain" style={{ backgroundImage: GRAIN, WebkitMaskImage: mask, maskImage: mask }} />
    </div>
  );
}
