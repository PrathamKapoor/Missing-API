import { Suspense, lazy, useEffect, useRef, useState } from "react";

const Grainient = lazy(() => import("../vendor/reactbits/Grainient"));
const Threads = lazy(() => import("../vendor/reactbits/Threads"));

/** Motion allowed and WebGL2 available. Checked once per mount; otherwise the static texture is shown. */
function canAnimate(): boolean {
  if (typeof window === "undefined") return false;
  if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return false;
  try {
    const gl = document.createElement("canvas").getContext("webgl2");
    if (!gl) return false;
    gl.getExtension("WEBGL_lose_context")?.loseContext();
    return true;
  } catch {
    return false;
  }
}

/**
 * A decorative shader layer. It mounts only once its section is near the viewport (the components pause
 * themselves offscreen), never takes pointer events, and falls back to a static textured gradient for reduced
 * motion or missing graphics acceleration. The fallback is also what paints before the shader's first frame.
 */
type Props = {
  kind: "grainient" | "threads";
  className: string;
  angle?: number;
  /** grainient only: "edge" is the crimson field at one side of the case; "wash" a faint red glow for empty areas */
  tone?: "edge" | "wash";
};

export function ShaderField({ kind, className, angle = 0, tone = "edge" }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const [live, setLive] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el || !canAnimate()) return;
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) {
        setLive(true);
        io.disconnect();
      }
    }, { rootMargin: "300px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <div ref={ref} className={`ma-shader ${className}`} data-live={live || undefined} aria-hidden="true">
      <div className="ma-shader__static" />
      {live && (
        <Suspense fallback={null}>
          {kind === "grainient" && tone === "wash" ? (
            <Grainient
              className="ma-shader__gl"
              colors={["#000000", "#070001", "#1e0306", "#55080f", "#9c121c"]}
              type="radial"
              bands={1}
              speed={0.25}
              flow={1.1}
              scale={1.4}
              softness={1}
              silk={0.2}
              grainAmount={0.12}
              grainSize={1.4}
              contrast={1}
              saturation={1}
              interactive={false}
              clickSwirl={false}
              intro={false}
            />
          ) : kind === "grainient" ? (
            <Grainient
              className="ma-shader__gl"
              colors={["#000000", "#1c0306", "#5a0a12", "#b0141f", "#e0262f"]}
              type="linear"
              angle={110}
              bands={1}
              speed={0.35}
              flow={0.9}
              scale={1.2}
              softness={1}
              silk={0.25}
              grainAmount={0.1}
              grainSize={1.3}
              contrast={1.05}
              saturation={1}
              interactive={false}
              clickSwirl={false}
              intro={false}
            />
          ) : (
            <Threads
              className="ma-shader__gl"
              color="#ff6363"
              accentColor="#6b0b12"
              lineCount={44}
              thickness={0.55}
              amplitude={1.1}
              distance={0.18}
              softness={1.1}
              speed={0.35}
              waves={1}
              split={0.06}
              fray={0.55}
              angle={angle}
              taper={0.9}
              brightness={1.2}
              fade={0.35}
              enableMouseInteraction={false}
            />
          )}
        </Suspense>
      )}
    </div>
  );
}
