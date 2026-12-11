import { useEffect, useRef } from "react";
import { EDGES, NODES, type NodeId } from "./architecture";

/**
 * The nine components as one HTML5 canvas animation. The same nodes and particles move between two states:
 * a loose orbit (the components on their three rings, particles circling them) and the resolved call graph
 * (each node at its place, labelled, with packets running along every real call path). Nothing is swapped
 * or cross-faded: the same objects reorganise. The pointer pushes particles aside and hovering a node shows
 * its role; a click replays the transition. Pauses offscreen; under reduced motion it draws the resolved
 * graph once.
 */

const PERIOD = 14; // seconds per cycle: orbit, resolve, hold with packets, relax
const RED = "255, 99, 99";
const WHITE = "255, 255, 255";
const ORBIT_R = [0.16, 0.27, 0.38]; // ring radii as a fraction of the shorter side

type Particle = { node: number; ring: number; ang: number; spd: number; jx: number; jy: number; x: number; y: number; vx: number; vy: number; size: number };

const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
const ease = (t: number) => {
  const x = clamp(t);
  return x * x * x * (x * (x * 6 - 15) + 10);
};
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

function mulberry32(seed: number) {
  let s = seed;
  return () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** How resolved the graph is at a point in the cycle: 0 = orbit, 1 = call graph. */
function cycle(seconds: number) {
  const t = seconds % PERIOD;
  if (t < 2) return 0;
  if (t < 4.2) return ease((t - 2) / 2.2);
  if (t < 12) return 1;
  return 1 - ease((t - 12) / 2);
}

export function ComponentFlow({ highlight, className }: { highlight: NodeId[]; className?: string }) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const highlightRef = useRef(highlight);
  const redrawRef = useRef<() => void>(() => {});

  useEffect(() => {
    const wrap = wrapRef.current;
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!wrap || !canvas || !ctx) return;

    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const mono = getComputedStyle(document.documentElement).getPropertyValue("--ma-mono").trim() || "ui-monospace, monospace";
    const rng = mulberry32(417);
    const index = new Map(NODES.map((n, i) => [n.id, i]));
    const edges = EDGES.map((e, k) => ({ a: index.get(e.from)!, b: index.get(e.to)!, k }));

    let W = 0;
    let H = 0;
    let narrow = false;
    const pointer = { x: -1e4, y: -1e4, inside: false };
    let hover = -1;
    let clock = 0; // seconds into the cycle
    let raf = 0;
    let last = 0;
    let visible = false;

    const particles: Particle[] = Array.from({ length: 90 }, (_, i) => {
      const node = i % NODES.length;
      return {
        node,
        ring: NODES[node].orbit,
        ang: rng() * Math.PI * 2,
        spd: (0.12 + rng() * 0.22) * (rng() < 0.5 ? -1 : 1),
        jx: (rng() - 0.5) * 2,
        jy: (rng() - 0.5) * 2,
        x: 0,
        y: 0,
        vx: 0,
        vy: 0,
        size: 0.8 + rng() * 1.3,
      };
    });

    // layout: the graph inside padded bounds; labels need room on both sides
    const graphPos = (i: number) => {
      const [fx, fy] = narrow ? NODES[i].narrow : NODES[i].wide;
      const padX = narrow ? 54 : 84;
      const padT = narrow ? 34 : 44;
      const padB = narrow ? 44 : 52;
      return [padX + fx * (W - 2 * padX), padT + fy * (H - padT - padB)] as const;
    };
    const orbitPos = (i: number, t: number) => {
      const n = NODES[i];
      const r = ORBIT_R[n.orbit] * Math.min(W, H) * (narrow ? 1.15 : 1.25);
      const a = (n.angle * Math.PI) / 180 + t * (0.18 - n.orbit * 0.05);
      return [W / 2 + Math.cos(a) * r * (narrow ? 1 : 1.35), H / 2 + Math.sin(a) * r] as const;
    };

    const resize = () => {
      const r = wrap.getBoundingClientRect();
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      W = Math.max(1, r.width);
      H = Math.max(1, r.height);
      narrow = W / H < 1.1;
      canvas.width = Math.round(W * dpr);
      canvas.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      for (const p of particles) {
        const [x, y] = orbitPos(p.node, 0);
        p.x = x;
        p.y = y;
      }
      if (reduce || !visible) draw(1, 0);
    };

    const nodePositions = (a: number, t: number) =>
      NODES.map((_, i) => {
        const [ox, oy] = orbitPos(i, t);
        const [gx, gy] = graphPos(i);
        return [lerp(ox, gx, a), lerp(oy, gy, a)] as const;
      });

    const curve = (ax: number, ay: number, bx: number, by: number) => {
      // a gentle bow so parallel paths do not overlap
      const mx = (ax + bx) / 2;
      const my = (ay + by) / 2;
      const dx = bx - ax;
      const dy = by - ay;
      const len = Math.hypot(dx, dy) || 1;
      const bow = Math.min(28, len * 0.12);
      return [mx - (dy / len) * bow, my + (dx / len) * bow] as const;
    };
    const along = (ax: number, ay: number, cx: number, cy: number, bx: number, by: number, s: number) => {
      const u = 1 - s;
      return [u * u * ax + 2 * u * s * cx + s * s * bx, u * u * ay + 2 * u * s * cy + s * s * by] as const;
    };

    const draw = (a: number, t: number) => {
      ctx.clearRect(0, 0, W, H);
      const lit = new Set(highlightRef.current.map((id) => index.get(id)!));
      const pos = nodePositions(a, t);
      const minSide = Math.min(W, H);

      // the orbit rings, fading as the graph resolves
      if (a < 1) {
        ctx.lineWidth = 1;
        for (let k = 0; k < 3; k++) {
          ctx.strokeStyle = `rgba(${WHITE}, ${0.12 * (1 - a)})`;
          ctx.beginPath();
          const r = ORBIT_R[k] * minSide * (narrow ? 1.15 : 1.25);
          ctx.ellipse(W / 2, H / 2, r * (narrow ? 1 : 1.35), r, 0, 0, Math.PI * 2);
          ctx.stroke();
        }
        ctx.fillStyle = `rgba(${RED}, ${1 - a})`;
        ctx.beginPath();
        ctx.arc(W / 2, H / 2, 7, 0, Math.PI * 2);
        ctx.fill();
      }

      // call paths and the packets running along them
      for (const e of edges) {
        const [ax, ay] = pos[e.a];
        const [bx, by] = pos[e.b];
        const [cx, cy] = curve(ax, ay, bx, by);
        const hot = lit.has(e.a) || lit.has(e.b) || hover === e.a || hover === e.b;
        ctx.strokeStyle = `rgba(${hot ? RED : WHITE}, ${(hot ? 0.6 : 0.32) * a})`;
        ctx.lineWidth = hot ? 1.4 : 1;
        ctx.setLineDash([3, 5]);
        ctx.lineDashOffset = -t * 18;
        ctx.beginPath();
        ctx.moveTo(ax, ay);
        ctx.quadraticCurveTo(cx, cy, bx, by);
        ctx.stroke();
        ctx.setLineDash([]);
        if (a > 0.6) {
          // packets: the pipeline order staggers them so the flow reads from inventory to replay
          for (let q = 0; q < 2; q++) {
            const s = (t * 0.32 + q * 0.5 + e.k * 0.11) % 1;
            const [px, py] = along(ax, ay, cx, cy, bx, by, s);
            const fade = Math.sin(s * Math.PI) * (a - 0.6) * 2.5;
            ctx.fillStyle = `rgba(${RED}, ${clamp(fade)})`;
            ctx.beginPath();
            ctx.arc(px, py, 2.2, 0, Math.PI * 2);
            ctx.fill();
          }
        }
      }

      // particles: orbiting the centre, then gathering around their component
      for (const p of particles) {
        const [nx, ny] = pos[p.node];
        const r = ORBIT_R[p.ring] * minSide * (narrow ? 1.15 : 1.25);
        const oa = p.ang + t * p.spd;
        const ox = W / 2 + Math.cos(oa) * r * (narrow ? 1 : 1.35) + p.jx * 10;
        const oy = H / 2 + Math.sin(oa) * r + p.jy * 10;
        const ga = p.ang + t * p.spd * 2.4;
        const gx = nx + Math.cos(ga) * (14 + Math.abs(p.jx) * 10);
        const gy = ny + Math.sin(ga) * (14 + Math.abs(p.jy) * 10);
        let tx = lerp(ox, gx, a);
        let ty = lerp(oy, gy, a);
        if (pointer.inside) {
          const dx = p.x - pointer.x;
          const dy = p.y - pointer.y;
          const d = Math.hypot(dx, dy);
          if (d < 90 && d > 0.01) {
            const push = (1 - d / 90) * 46;
            tx += (dx / d) * push;
            ty += (dy / d) * push;
          }
        }
        if (reduce) {
          p.x = tx;
          p.y = ty;
        } else {
          p.vx = (p.vx + (tx - p.x) * 0.09) * 0.78;
          p.vy = (p.vy + (ty - p.y) * 0.09) * 0.78;
          p.x += p.vx;
          p.y += p.vy;
        }
        const hot = lit.has(p.node);
        ctx.fillStyle = `rgba(${hot ? RED : WHITE}, ${hot ? 0.75 : 0.38})`;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
        ctx.fill();
      }

      // nodes and their labels
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      NODES.forEach((n, i) => {
        const [x, y] = pos[i];
        const hot = lit.has(i);
        const over = hover === i;
        const r = over ? 8 : hot ? 6.5 : 5;
        if (hot || over) {
          const g = ctx.createRadialGradient(x, y, 0, x, y, 30);
          g.addColorStop(0, `rgba(${RED}, ${over ? 0.4 : 0.28})`);
          g.addColorStop(1, `rgba(${RED}, 0)`);
          ctx.fillStyle = g;
          ctx.beginPath();
          ctx.arc(x, y, 30, 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.fillStyle = hot ? `rgb(${RED})` : "#f4f4f5";
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "rgba(0,0,0,0.9)";
        ctx.lineWidth = 2;
        ctx.stroke();
        // labels fade in as the graph resolves; on the orbit only the lit ones are named
        const la = Math.max(a, hot ? 0.55 : 0) * (over ? 1 : 0.92);
        if (la > 0.02) {
          ctx.font = `500 ${narrow ? 10 : 11}px ${mono}`;
          ctx.fillStyle = `rgba(${hot || over ? WHITE : "200, 200, 204"}, ${la})`;
          const label = n.label.toUpperCase();
          const tw = ctx.measureText(label).width;
          const lx = clamp(x, tw / 2 + 6, W - tw / 2 - 6);
          ctx.fillText(label, lx, y + 12);
        }
      });

      // hovered node: its role, in a small plate
      if (hover >= 0) {
        const [x, y] = pos[hover];
        const role = NODES[hover].role;
        ctx.font = `400 12px ${mono}`;
        const tw = Math.min(ctx.measureText(role).width, W - 24);
        const bx = clamp(x - tw / 2 - 10, 6, W - tw - 26);
        const by = y - 44 < 4 ? y + 30 : y - 44;
        ctx.fillStyle = "rgba(12, 12, 14, 0.92)";
        ctx.strokeStyle = `rgba(${RED}, 0.6)`;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.roundRect(bx, by, tw + 20, 26, 6);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#fff";
        ctx.textAlign = "left";
        ctx.textBaseline = "middle";
        ctx.fillText(role, bx + 10, by + 13, tw);
      }
    };

    const frame = (now: number) => {
      raf = requestAnimationFrame(frame);
      const dt = last ? Math.min(0.25, (now - last) / 1000) : 1 / 60; // real time, even on slow devices
      last = now;
      clock += dt;
      draw(cycle(clock), clock);
    };
    const start = () => {
      if (reduce || raf || !visible) return;
      last = 0;
      raf = requestAnimationFrame(frame);
    };
    const stop = () => {
      cancelAnimationFrame(raf);
      raf = 0;
    };

    const local = (e: PointerEvent) => {
      const r = canvas.getBoundingClientRect();
      return [e.clientX - r.left, e.clientY - r.top] as const;
    };
    const onMove = (e: PointerEvent) => {
      const [x, y] = local(e);
      pointer.x = x;
      pointer.y = y;
      pointer.inside = true;
      const pos = nodePositions(reduce ? 1 : cycle(clock), clock);
      let best = -1;
      let bd = 22;
      pos.forEach(([nx, ny], i) => {
        const d = Math.hypot(nx - x, ny - y);
        if (d < bd) {
          bd = d;
          best = i;
        }
      });
      hover = best;
      canvas.style.cursor = best >= 0 ? "help" : "pointer";
      if (reduce) draw(1, 0);
    };
    const onLeave = () => {
      pointer.inside = false;
      hover = -1;
      if (reduce) draw(1, 0);
    };
    const onClick = () => {
      // replay the transition from the orbit
      clock = 0;
      if (reduce) draw(1, 0);
    };

    const ro = new ResizeObserver(resize);
    ro.observe(wrap);
    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible) start();
      else stop();
    });
    io.observe(wrap);
    canvas.addEventListener("pointermove", onMove);
    canvas.addEventListener("pointerleave", onLeave);
    canvas.addEventListener("click", onClick);
    redrawRef.current = () => {
      if (reduce || !raf) draw(reduce ? 1 : cycle(clock), clock);
    };
    resize();
    draw(reduce ? 1 : 0, 0);

    return () => {
      stop();
      ro.disconnect();
      io.disconnect();
      canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerleave", onLeave);
      canvas.removeEventListener("click", onClick);
    };
  }, []);

  // a new highlighted group redraws the still frame; with motion on, the loop picks it up on its next frame
  useEffect(() => {
    highlightRef.current = highlight;
    redrawRef.current();
  }, [highlight]);

  return (
    <div ref={wrapRef} className={`ma-flow ${className ?? ""}`}>
      <canvas
        ref={canvasRef}
        role="img"
        aria-label="Animated diagram of the nine components: Inventory and Investigator feed the Verifier, which is cross-checked by Z3 and drives Repair search, then Rehearsal, Approvals, Store and Replay."
      />
    </div>
  );
}
