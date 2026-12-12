import { useEffect, useRef } from "react";

/**
 * Hero ribbons on a procedural 2D canvas (no texture, no shader). Granular crimson strokes of one thickness,
 * set at equal perpendicular gaps around a shared optical centre, form one sculpted silhouette. Each
 * composition is point-symmetric, so its centre of red intensity sits on the headline's centre.
 *
 * Geometry is in design units. The visible bounds of the composition are scaled uniformly, constrained by
 * both the available width and height; device pixel ratio only sets the backing store. Phones get a steeper
 * portrait composition rather than a squeezed one. Text contrast comes from one continuous, feathered
 * falloff behind the hero's text group (no per-label pockets), plus soft fades at the canvas edges.
 */

type Band = {
  c: number; // across-axis offset from the optical centre (+ = up/right of the stroke direction)
  a0: number; // along-axis start
  a1: number; // along-axis end
  phase: number;
};

type Composition = {
  name: string;
  angle: number; // stroke direction, degrees below the horizontal
  width: number; // stroke thickness
  bands: Band[];
  curve: number; // how far the stroke ends bow back at their sides
  amp: number; // drift of the ends
};

/** Strokes at equal pitch; band +k and -k mirror each other through the centre. */
function symmetric(name: string, angle: number, width: number, gap: number, half: number[], shift: number[], curve: number, amp: number): Composition {
  const pitch = width + gap;
  const bands: Band[] = [];
  half.forEach((h, k) => {
    const s = shift[k];
    bands.push({ c: k * pitch, a0: s - h, a1: s + h, phase: 0.7 + k * 1.37 });
    if (k > 0) bands.push({ c: -k * pitch, a0: -s - h, a1: -s + h, phase: 2.1 + k * 0.91 });
  });
  return { name, angle, width, bands, curve, amp };
}

const COMPOSITIONS: Record<string, Composition> = {
  // A: seven strong strokes; lengths sculpt a sheared lozenge
  strokes: symmetric("strokes", 45, 72, 26, [400, 350, 280, 190], [0, 46, 104, 170], 34, 22),
  // B: a narrower fan of nine thinner strokes
  fan: symmetric("fan", 45, 40, 18, [430, 395, 350, 290, 215], [0, 34, 76, 126, 186], 22, 18),
  // C: a compact cut ribbon of five wide strokes with nearly square ends
  ribbon: symmetric("ribbon", 45, 100, 16, [330, 285, 215], [0, 64, 150], 8, 16),
  // phones: five strokes at a steeper angle, so the silhouette is taller than it is wide
  portrait: symmetric("portrait", 68, 52, 18, [540, 470, 370], [0, 60, 140], 22, 18),
};

const DEFAULT_COMPOSITION = "strokes";

const BG = [0, 0, 0] as const;
const FADE = 56; // design units of dissolving grain at each end of a stroke
const RAMP = 10; // design units of soft ramp on the lower-left edge

function smooth(t: number) {
  const x = t < 0 ? 0 : t > 1 ? 1 : t;
  return x * x * (3 - 2 * x);
}

export function HeroCanvas({ variant }: { variant?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let W = 0;
    let H = 0;
    let S = 1; // backing pixels per design unit
    let CX = 0; // optical centre in backing pixels
    let CY = 0;
    let comp: Composition = COMPOSITIONS[DEFAULT_COMPOSITION];
    let cos = Math.SQRT1_2;
    let sin = Math.SQRT1_2;
    let img: ImageData;
    let buf32: Uint32Array;
    let noise: Float32Array;
    let field: Float32Array; // 1 = full ribbon; lower behind the text group and at the canvas edges
    let body: Uint32Array; // static stroke bodies at full length
    const bg32 = (255 << 24) | (BG[2] << 16) | (BG[1] << 8) | BG[0];

    const pick = () => {
      const chosen = variant ?? canvas.closest<HTMLElement>("[data-hero-variant]")?.dataset.heroVariant;
      const portrait = W < H * 0.85;
      comp = COMPOSITIONS[portrait ? "portrait" : chosen && COMPOSITIONS[chosen] ? chosen : DEFAULT_COMPOSITION];
      const r = (comp.angle * Math.PI) / 180;
      cos = Math.cos(r);
      sin = Math.sin(r);
    };

    // Screen-space bounds of the composition in design units, including drift and the dissolving ends.
    const bounds = () => {
      let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
      const hw = comp.width / 2;
      for (const b of comp.bands) {
        for (const a of [b.a0 - comp.amp, b.a1 + comp.amp]) {
          for (const c of [b.c - hw, b.c + hw]) {
            const x = a * cos + c * sin;
            const y = a * sin - c * cos;
            x0 = Math.min(x0, x); x1 = Math.max(x1, x);
            y0 = Math.min(y0, y); y1 = Math.max(y1, y);
          }
        }
      }
      return { w: x1 - x0, h: y1 - y0, mx: (x0 + x1) / 2, my: (y0 + y1) / 2 };
    };

    // The hero's text group (title, introduction, actions), in backing pixels.
    const group = () => {
      const cb = canvas.getBoundingClientRect();
      const el = canvas.closest("section")?.querySelector<HTMLElement>("[data-hero-group]");
      if (!el || !cb.width) return null;
      const k = W / cb.width;
      const r = el.getBoundingClientRect();
      const t = el.querySelector("h1")?.getBoundingClientRect() ?? r;
      return {
        l: (r.left - cb.left) * k, r: (r.right - cb.left) * k, t: (r.top - cb.top) * k, b: (r.bottom - cb.top) * k,
        titleMid: ((t.top + t.bottom) / 2 - cb.top) * k, k,
      };
    };

    const size = () => {
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const rect = canvas.getBoundingClientRect();
      W = Math.max(1, Math.round(rect.width * dpr));
      H = Math.max(1, Math.round(rect.height * dpr));
      pick();
      const g = group();
      const box = bounds();
      // Uniform scale from the visible artwork bounds, limited by width and by height, never oversized.
      const availW = W * (W < H * 0.85 ? 1.15 : 0.82);
      const availH = H * 0.86;
      S = Math.min(availW / box.w, availH / box.h, 1.35 * dpr);
      CX = W / 2 - box.mx * S;
      // Centre the silhouette on the text group, a little above its middle so the actions sit low in it.
      const mid = g ? g.t + (g.b - g.t) * 0.42 : H * 0.48;
      CY = Math.min(H - (box.h * S) / 2, Math.max((box.h * S) / 2 * 0.9, mid)) - box.my * S;
      canvas.width = W;
      canvas.height = H;
      img = ctx.createImageData(W, H);
      buf32 = new Uint32Array(img.data.buffer);
      noise = new Float32Array(W * H);
      for (let i = 0; i < noise.length; i++) noise[i] = Math.random();
      buildField(g);
      buildBody();
    };

    const buildField = (g: ReturnType<typeof group>) => {
      field = new Float32Array(W * H).fill(1);
      const top = 60 * S;
      const bottom = 200 * S;
      for (let y = 0; y < H; y++) {
        const m = smooth(Math.min(y / top, (H - 1 - y) / bottom));
        if (m < 1) field.fill(m, y * W, y * W + W);
      }
      if (!g) return;
      // One wide, feathered ellipse over the whole text group: continuous, no steps, no per-label halos.
      const ex = (g.l + g.r) / 2;
      const ey = (g.t + g.b) / 2;
      const rx = Math.max(1, ((g.r - g.l) / 2) * 1.05 + 40 * g.k);
      const ry = Math.max(1, ((g.b - g.t) / 2) * 1.1 + 40 * g.k);
      const depth = 0.42;
      for (let y = 0; y < H; y++) {
        const qy = ((y - ey) / ry) ** 2;
        if (qy > 9) continue;
        const row = y * W;
        for (let x = 0; x < W; x++) {
          const q = qy + ((x - ex) / rx) ** 2;
          if (q > 9) continue;
          field[row + x] *= 1 - depth * Math.exp(-q * 0.9);
        }
      }
    };

    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
    let raf = 0;
    let visible = !document.hidden;
    let last = 0;
    let pointer = 0; // -1..1 across the viewport, eased
    let pointerTarget = 0;

    const pack = (r: number, g: number, b: number) => (255 << 24) | ((b & 255) << 16) | ((g & 255) << 8) | (r & 255);

    // Colour of one stroke pixel. `end` is 1 in the body and falls to 0 through the dissolving ends.
    const shade = (d: number, hw: number, ramp: number, i: number, end: number) => {
      let a = Math.min(1, Math.max(0, hw + 0.5 - d)) * smooth((d + hw) / ramp); // crisp upper-right, soft lower-left
      a *= field[i] * (0.45 + 0.55 * end);
      if (a <= 0) return -1;
      const k = (d / hw + 1) / 2;
      const grain = 1 + (noise[(i * 7919) % noise.length] - 0.5) * 0.16;
      let r = (150 + 40 * k) * grain;
      let g = 6 + 8 * k;
      let bl = (17 + 15 * k) * grain;
      if (end < 0.4) {
        const f = (0.4 - end) * 1.6; // faint blue fringe where the grain is thinnest
        r = r * (1 - f) + 40 * f;
        g = g * (1 - f) + 30 * f;
        bl = bl * (1 - f) + 120 * f;
      }
      return pack(r * a, g * a, bl * a);
    };

    // Per-row x span of a stroke whose across offset lies in [lo, hi].
    const span = (lo: number, hi: number, dy: number): [number, number] => {
      const xa = CX + (lo + dy * cos) / sin;
      const xb = CX + (hi + dy * cos) / sin;
      return [Math.max(0, Math.floor(Math.min(xa, xb))), Math.min(W - 1, Math.ceil(Math.max(xa, xb)))];
    };

    const buildBody = () => {
      body = new Uint32Array(W * H).fill(bg32);
      const ramp = Math.max(1, RAMP * S);
      const hw = Math.max(0.6, (comp.width * S) / 2);
      for (const b of comp.bands) {
        const c = b.c * S;
        for (let y = 0; y < H; y++) {
          const dy = y - CY;
          const [x0, x1] = span(c - hw - 1, c + hw + 1, dy);
          for (let x = x0; x <= x1; x++) {
            const d = (x - CX) * sin - dy * cos - c;
            if (d > hw + 0.5 || d < -hw - 0.5) continue;
            const i = y * W + x;
            const v = shade(d, hw, ramp, i, 1);
            if (v !== -1) body[i] = v;
          }
        }
      }
    };

    const draw = (time: number) => {
      const t = time / 1000;
      buf32.fill(bg32);
      const fade = FADE * S;
      const ramp = Math.max(1, RAMP * S);
      const hw = Math.max(0.6, (comp.width * S) / 2);
      const curve = comp.curve * S;
      const lean = pointer * 14; // subtle pointer response: the strokes reach a little towards the pointer

      for (const b of comp.bands) {
        const a0 = (b.a0 - comp.amp * Math.sin(t * 0.5 + b.phase) + lean) * S;
        const a1 = (b.a1 + comp.amp * 0.8 * Math.sin(t * 0.43 + b.phase * 1.3) + lean) * S;
        const c = b.c * S;
        const in0 = a0 + curve + fade;
        const in1 = a1 - 0.7 * curve - fade;
        for (let y = 0; y < H; y++) {
          const dy = y - CY;
          const [x0, x1] = span(c - hw - 1, c + hw + 1, dy);
          if (x1 < x0) continue;
          const alongAt = (x: number) => (x - CX) * cos + dy * sin;
          if (alongAt(x1) < a0 || alongAt(x0) > a1) continue;
          const row = y * W;
          // the solid interior along this row comes straight from the cache
          let xi0 = Math.max(x0, Math.ceil((in0 - dy * sin) / cos + CX));
          let xi1 = Math.min(x1, Math.floor((in1 - dy * sin) / cos + CX));
          if (xi0 <= xi1) buf32.set(body.subarray(row + xi0, row + xi1 + 1), row + xi0);
          else {
            xi0 = x1 + 1;
            xi1 = x1;
          }
          for (let x = x0; x <= x1; x++) {
            if (x === xi0) {
              x = xi1;
              continue;
            }
            const d = (x - CX) * sin - dy * cos - c;
            if (d > hw + 0.5 || d < -hw - 0.5) continue;
            const along = alongAt(x);
            const u = d / hw;
            const bow = curve * u * u;
            const head = smooth((along - a0 - bow) / fade);
            const tail = smooth((a1 - bow * 0.7 - along) / fade);
            const end = head < tail ? head : tail;
            if (end <= 0) continue;
            const i = row + x;
            if (end < 1 && noise[i] * noise[i] > end) continue; // one-pixel grain
            const v = end < 1 ? shade(d, hw, ramp, i, end) : body[i];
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
      pointer += (pointerTarget - pointer) * 0.08;
      draw(time);
    };

    const onPointer = (e: PointerEvent) => {
      pointerTarget = Math.max(-1, Math.min(1, (e.clientX / window.innerWidth) * 2 - 1));
    };
    const onVisibility = () => {
      visible = !document.hidden && onscreen;
    };
    let onscreen = true;

    size();
    draw(0);
    canvas.dataset.composition = comp.name;
    const refit = () => {
      size();
      canvas.dataset.composition = comp.name;
      draw(performance.now());
    };
    // the text group moves once web fonts settle; refit the artwork to it
    document.fonts?.ready.then(refit);
    const io = new IntersectionObserver(([e]) => {
      onscreen = e.isIntersecting;
      onVisibility();
    });
    io.observe(canvas);
    const ro = new ResizeObserver(refit);
    ro.observe(canvas);
    document.addEventListener("visibilitychange", onVisibility);
    if (!reduce) {
      raf = requestAnimationFrame(loop);
      if (finePointer) window.addEventListener("pointermove", onPointer, { passive: true });
    }
    return () => {
      cancelAnimationFrame(raf);
      io.disconnect();
      ro.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("pointermove", onPointer);
    };
  }, [variant]);

  return <canvas ref={ref} aria-hidden="true" />;
}
