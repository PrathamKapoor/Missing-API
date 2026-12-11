import { useEffect, useRef } from "react";

/**
 * Hero ribbons on a procedural 2D canvas (no texture, no shader). The backing store is the CSS size times
 * devicePixelRatio (capped at 2). Wide flat-red bands, packed edge to edge with thin dark seams, carry fine
 * per-pixel grain; their upper-right edges are crisp, their lower-left edges ramp over ~10px, and both ends
 * dissolve into one-pixel grain with a faint blue fringe. Geometry is in CSS px of a 1200x954 design and scales
 * with the canvas height, so the grain never stretches. The canvas fills the full-width hero; on screens wider
 * than the design the outer bands run further along the diagonal, out to both edges. The base is true black
 * and the lower edge fades out into the next section.
 */

type Band = {
  c: number; // across-axis centre (CSS px from canvas centre; + = up/right)
  w: number; // full width across
  a0: number; // along-axis start (+ = down/right)
  a1: number; // along-axis end
  curve: number; // how far the ends bow back at the band's sides (rounded, staggered ends)
  amp: number; // drift of the ends
  phase: number;
  glow: number; // brightness multiplier
};

const GW = 1200; // design width in CSS px
const GH = 954; // design height in CSS px
const CY = 0.4895; // canvas centre row (467 / 954)

// Band centres and widths across the diagonal, and how far each runs along it.
const BASE: Band[] = [
  { c: -672, w: 2, a0: -252, a1: 23, curve: 0, amp: 14, phase: 0.4, glow: 0.6 },
  { c: -574, w: 20, a0: -117, a1: 153, curve: 14, amp: 18, phase: 1.1, glow: 0.85 },
  { c: -467, w: 44, a0: -187, a1: 203, curve: 30, amp: 22, phase: 2.3, glow: 0.95 },
  { c: -367, w: 66, a0: -167, a1: 243, curve: 44, amp: 24, phase: 0.7, glow: 1 },
  { c: -277, w: 84, a0: -247, a1: 343, curve: 50, amp: 26, phase: 3.0, glow: 1 },
  { c: -182, w: 96, a0: -257, a1: 453, curve: 56, amp: 28, phase: 1.8, glow: 1 },
  { c: -82, w: 96, a0: -277, a1: 503, curve: 56, amp: 30, phase: 4.2, glow: 0.95 },
  { c: 18, w: 96, a0: -317, a1: 313, curve: 54, amp: 28, phase: 2.6, glow: 0.92 },
  { c: 103, w: 60, a0: -347, a1: 133, curve: 40, amp: 24, phase: 5.0, glow: 0.88 },
  { c: 158, w: 44, a0: -277, a1: 103, curve: 30, amp: 22, phase: 0.9, glow: 0.85 },
  { c: 223, w: 60, a0: -217, a1: 43, curve: 30, amp: 20, phase: 0.2, glow: 0.8 },
  { c: 363, w: 2, a0: -137, a1: 108, curve: 0, amp: 14, phase: 3.6, glow: 0.6 },
];

const BG = [0, 0, 0] as const; // the page's true black
const FADE = 56; // CSS px of the dissolving grain at each end of a band
const RAMP = 10; // CSS px soft ramp on the lower-left edge

function smooth(t: number) {
  const x = t < 0 ? 0 : t > 1 ? 1 : t;
  return x * x * (3 - 2 * x);
}

export function HeroCanvas() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let W = 0;
    let H = 0;
    let S = 1; // backing pixels per design-grid unit
    let BANDS = BASE;
    let img: ImageData;
    let buf32: Uint32Array;
    let noise: Float32Array;
    let clear: Float32Array; // 1 = full ribbon, 0 = cleared behind small hero text
    let body: Uint32Array; // static band bodies (edges, gradient, grain, text pockets) at full length
    const bg32 = (255 << 24) | (BG[2] << 16) | (BG[1] << 8) | BG[0]; // little-endian RGBA

    const size = () => {
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const rect = canvas.getBoundingClientRect();
      W = Math.max(1, Math.round(rect.width * dpr));
      H = Math.max(1, Math.round(rect.height * dpr));
      S = H / GH;
      // wider than the design: lengthen the outer bands along the diagonal so the artwork reaches both edges
      const extra = Math.max(0, (W / S - GW) / 2);
      BANDS = BASE.map((b) => {
        const reach = extra * 1.1 * Math.min(1, Math.abs(b.c) / 470);
        return b.c < 0 ? { ...b, a0: b.a0 - reach } : { ...b, a1: b.a1 + reach };
      });
      canvas.width = W;
      canvas.height = H;
      img = ctx.createImageData(W, H);
      buf32 = new Uint32Array(img.data.buffer);
      noise = new Float32Array(W * H);
      for (let i = 0; i < noise.length; i++) noise[i] = Math.random();
      buildClear();
      buildBody();
    };

    // Small text over the ribbons (elements marked data-ribbon-clear inside the hero) gets a soft-edged dark
    // pocket, so it keeps >= 4.5:1 contrast on every frame. Positions come from the live layout, in backing pixels.
    const PAD = 14;
    const SOFT = 40;
    const buildClear = () => {
      clear = new Float32Array(W * H).fill(1);
      // soft fade at the canvas's top and bottom edges, so no band is cut off by the canvas boundary
      const top = 60 * S;
      const bottom = 180 * S; // longer at the foot, so the hero melts into the section below
      for (let y = 0; y < H; y++) {
        const m = smooth(Math.min(y / top, (H - 1 - y) / bottom));
        if (m < 1) clear.fill(m, y * W, y * W + W);
      }
      const hero = canvas.closest("section") ?? document;
      const cb = canvas.getBoundingClientRect();
      if (!cb.width) return;
      const k = W / cb.width;
      hero.querySelectorAll<HTMLElement>("[data-ribbon-clear]").forEach((el) => {
        const r = el.getBoundingClientRect();
        if (!r.width || !r.height) return; // hidden at this breakpoint
        const l = (r.left - cb.left - PAD) * k;
        const rt = (r.right - cb.left + PAD) * k;
        const tp = (r.top - cb.top - PAD) * k;
        const bt = (r.bottom - cb.top + PAD) * k;
        const soft = SOFT * k;
        const xa = Math.max(0, Math.floor(l - soft));
        const xb = Math.min(W - 1, Math.ceil(rt + soft));
        const ya = Math.max(0, Math.floor(tp - soft));
        const yb = Math.min(H - 1, Math.ceil(bt + soft));
        for (let y = ya; y <= yb; y++) {
          const dy = y < tp ? tp - y : y > bt ? y - bt : 0;
          for (let x = xa; x <= xb; x++) {
            const dx = x < l ? l - x : x > rt ? x - rt : 0;
            const m = smooth(Math.hypot(dx, dy) / soft);
            const i = y * W + x;
            if (m < clear[i]) clear[i] = m;
          }
        }
      });
    };

    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const inv = Math.SQRT1_2;
    let raf = 0;
    let visible = true;
    let last = 0;

    const pack = (r: number, g: number, b: number) =>
      (255 << 24) | ((b & 255) << 16) | ((g & 255) << 8) | (r & 255);

    // Colour of one band pixel. `end` is 1 in the body and falls to 0 through the dissolving ends.
    const shade = (b: Band, d: number, hw: number, ramp: number, i: number, end: number) => {
      let a: number;
      if (b.w < 4) a = Math.max(0, 1 - Math.abs(d) / (hw + 0.5)) * b.glow;
      else a = Math.min(1, Math.max(0, hw + 0.5 - d)) * smooth((d + hw) / ramp); // crisp upper-right, soft lower-left
      a *= clear[i] * (0.45 + 0.55 * end); // ends soften as well as thin out
      if (a <= 0) return -1;
      // body: R ~150 -> ~190 towards the upper-right edge, fine per-pixel grain
      const k = (d / hw + 1) / 2;
      const grain = 1 + (noise[(i * 7919) % noise.length] - 0.5) * 0.16;
      let r = (150 + 40 * k) * grain * b.glow;
      let g = (6 + 8 * k) * b.glow;
      let bl = (17 + 15 * k) * grain * b.glow;
      if (end < 0.4) {
        // faint blue fringe where the grain is thinnest
        const f = (0.4 - end) * 1.6;
        r = r * (1 - f) + 40 * f;
        g = g * (1 - f) + 30 * f;
        bl = bl * (1 - f) + 120 * f;
      }
      return pack(BG[0] + (r - BG[0]) * a, BG[1] + (g - BG[1]) * a, BG[2] + (bl - BG[2]) * a);
    };

    // Per-row x span of a band (across within [c - hw - 1, c + hw + 1]).
    const span = (c: number, hw: number, cx: number, dy: number) => [
      Math.max(0, Math.floor(cx + dy + (c - hw - 1) / inv)),
      Math.min(W - 1, Math.ceil(cx + dy + (c + hw + 1) / inv)),
    ];

    const buildBody = () => {
      body = new Uint32Array(W * H).fill(bg32);
      const cx = W / 2;
      const cy = H * CY;
      const ramp = Math.max(1, RAMP * S);
      for (const b of BANDS) {
        const c = b.c * S;
        const hw = Math.max(0.6, (b.w * S) / 2);
        for (let y = 0; y < H; y++) {
          const dy = y - cy;
          const [x0, x1] = span(c, hw, cx, dy);
          for (let x = x0; x <= x1; x++) {
            const d = (x - cx - dy) * inv - c;
            if (d > hw + 0.5 || d < -hw - 0.5) continue;
            const i = y * W + x;
            const v = shade(b, d, hw, ramp, i, 1);
            if (v !== -1) body[i] = v;
          }
        }
      }
    };

    const draw = (time: number) => {
      const t = time / 1000;
      buf32.fill(bg32);
      const cx = W / 2;
      const cy = H * CY;
      const fade = FADE * S;
      const ramp = Math.max(1, RAMP * S);

      for (const b of BANDS) {
        const a0 = (b.a0 - b.amp * Math.sin(t * 0.5 + b.phase)) * S;
        const a1 = (b.a1 + b.amp * 0.8 * Math.sin(t * 0.43 + b.phase * 1.3)) * S;
        const c = b.c * S;
        const hw = Math.max(0.6, (b.w * S) / 2);
        const curve = b.curve * S;
        // along-range where every pixel is solid body (bow <= curve), copied from the cache
        const in0 = a0 + curve + fade;
        const in1 = a1 - 0.7 * curve - fade;

        for (let y = 0; y < H; y++) {
          const dy = y - cy;
          const [x0, x1] = span(c, hw, cx, dy);
          if (x1 < x0) continue;
          // along = (x - cx + dy) / sqrt2 grows with x; skip rows wholly before the head or after the tail
          if ((x1 - cx + dy) * inv < a0 || (x0 - cx + dy) * inv > a1) continue;
          const row = y * W;
          let xi0 = Math.max(x0, Math.ceil(in0 / inv + cx - dy));
          let xi1 = Math.min(x1, Math.floor(in1 / inv + cx - dy));
          if (xi0 <= xi1) buf32.set(body.subarray(row + xi0, row + xi1 + 1), row + xi0);
          else {
            xi0 = x1 + 1;
            xi1 = x1;
          }
          // dissolving ends, per pixel
          for (let x = x0; x <= x1; x++) {
            if (x === xi0) {
              x = xi1;
              continue;
            }
            const d = (x - cx - dy) * inv - c;
            if (d > hw + 0.5 || d < -hw - 0.5) continue;
            const along = (x - cx + dy) * inv;
            const u = d / hw;
            const bow = curve * u * u; // rounded, staggered ends: the sides start later / stop earlier
            const head = smooth((along - a0 - bow) / fade);
            const tail = smooth((a1 - bow * 0.7 - along) / fade);
            const end = head < tail ? head : tail;
            if (end <= 0) continue;
            const i = row + x;
            if (end < 1 && noise[i] * noise[i] > end) continue; // one-pixel grain
            const v = end < 1 ? shade(b, d, hw, ramp, i, end) : body[i];
            if (v !== -1) buf32[i] = v;
          }
        }
      }
      ctx.putImageData(img, 0, 0);
    };

    const loop = (time: number) => {
      raf = requestAnimationFrame(loop);
      if (!visible || time - last < 33) return; // ~30fps is enough for the slow drift
      last = time;
      draw(time);
    };

    size();
    draw(0);
    // re-measure the text pockets once web fonts have settled the layout
    document.fonts?.ready.then(() => {
      buildClear();
      buildBody();
      draw(performance.now());
    });
    const io = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
    });
    io.observe(canvas);
    const ro = new ResizeObserver(() => {
      size();
      draw(performance.now());
    });
    ro.observe(canvas);
    if (!reduce) raf = requestAnimationFrame(loop);
    return () => {
      cancelAnimationFrame(raf);
      io.disconnect();
      ro.disconnect();
    };
  }, []);

  return <canvas ref={ref} aria-hidden="true" />;
}
