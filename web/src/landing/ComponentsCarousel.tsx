import { useCallback, useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { EDGES, NODES, type NodeId } from "./architecture";
import { ChevronIcon } from "./Icons";
import { ComponentFlow } from "./ComponentFlow";
import { ShaderField } from "./ShaderField";
import { ModuleGlyph, type ModuleIcon } from "./ModuleIcons";

/* Card surfaces: a gradient with a soft glow per component group. */
const SURFACES: [string, string][] = [
  ["linear-gradient(138deg, rgba(32, 35, 91, 0.7) 22%, rgba(7, 9, 33, 0.7) 82%)", "rgba(255, 255, 255, 0.1) 0px 1px 0px 0px inset, rgba(7, 13, 79, 0.05) 0px 0px 20px 3px, rgba(7, 13, 79, 0.05) 0px 0px 40px 20px, rgba(255, 255, 255, 0.06) 0px 0px 0px 1px inset"],
  ["radial-gradient(94.21% 78.4% at 50% 29.91%, rgba(43, 94, 180, 0.7), rgba(13, 16, 35, 0.42))", "rgba(255, 255, 255, 0.1) 0px 1px 0px 0px inset, rgba(7, 13, 79, 0.1) 0px 0px 20px 3px, rgba(85, 0, 98, 0.1) 0px 0px 40px 20px, rgba(255, 255, 255, 0.06) 0px 0px 0px 1px inset"],
  ["radial-gradient(30% 40% at 52% 36.91%, rgb(13, 110, 48), rgb(8, 53, 24))", "rgba(255, 255, 255, 0.1) 0px 1px 0px 0px inset, rgba(46, 212, 105, 0.05) 0px 0px 20px 3px, rgba(46, 212, 105, 0.05) 0px 0px 40px 20px, rgba(255, 255, 255, 0.06) 0px 0px 0px 1px inset"],
  ["radial-gradient(84.35% 70.19% at 50% 38.11%, rgba(2, 96, 101, 0.57), rgba(5, 136, 178, 0.06))", "rgba(255, 255, 255, 0.1) 0px 1px 0px 0px inset, rgba(0, 0, 0, 0.4) 0px 30px 50px 0px, rgba(3, 122, 129, 0.09) 0px 4px 24px 0px, rgba(255, 255, 255, 0.06) 0px 0px 0px 1px inset"],
  ["radial-gradient(99.74% 100% at 50% 0%, rgba(74, 21, 75, 0.7), rgba(29, 5, 29, 0.42))", "rgba(0, 0, 0, 0.5) 0px 30px 50px 0px, rgba(255, 255, 255, 0.1) 0px 1px 0px 0px inset, rgba(79, 7, 59, 0.1) 0px 0px 20px 3px, rgba(85, 0, 98, 0.1) 0px 0px 40px 20px, rgba(255, 255, 255, 0.06) 0px 0px 0px 1px inset"],
  ["radial-gradient(86.88% 75.47% at 50% 24.53%, rgba(82, 48, 145, 0.7), rgba(26, 11, 51, 0.14))", "rgba(255, 255, 255, 0.1) 0px 1px 0px 0px inset, rgba(0, 0, 0, 0.4) 0px 30px 50px 0px, rgba(51, 3, 129, 0.09) 0px 4px 24px 0px, rgba(255, 255, 255, 0.06) 0px 0px 0px 1px inset"],
  ["radial-gradient(123.97% 75.85% at 50% 24.15%, rgba(119, 78, 0, 0.7), rgba(51, 23, 17, 0.22))", "rgba(255, 255, 255, 0.1) 0px 1px 0px 0px inset, rgba(0, 0, 0, 0.4) 0px 30px 50px 0px, rgba(129, 56, 3, 0.09) 0px 4px 24px 0px, rgba(255, 255, 255, 0.06) 0px 0px 0px 1px inset"],
  ["radial-gradient(126.42% 76.6% at 50% 32.26%, rgba(84, 95, 102, 0.7), rgba(0, 36, 69, 0.13))", "rgba(255, 255, 255, 0.1) 0px 1px 0px 0px inset, rgba(7, 13, 79, 0.1) 0px 0px 20px 3px, rgba(7, 40, 79, 0.1) 0px 0px 40px 20px, rgba(255, 255, 255, 0.06) 0px 0px 0px 1px inset"],
  ["radial-gradient(215.15% 78.4% at 50% 29.91%, rgba(170, 12, 155, 0.7), rgba(0, 0, 0, 0))", "rgba(0, 0, 0, 0.4) 0px 30px 50px 0px, rgba(129, 3, 124, 0.09) 0px 4px 24px 0px, rgba(255, 255, 255, 0.1) 0px 1px 0px 0px inset, rgba(255, 255, 255, 0.06) 0px 0px 0px 1px inset"],
];

type Card = {
  name: string;
  role: string;
  path: string;
  icon: ModuleIcon;
  /** What calls this component and what it calls: the real call paths, drawn in the card. */
  calls: { from: string[]; to: string[] };
  /** Facts that are not call paths (model, flags), shown in the code panel. */
  facts?: string[];
  note?: string;
  nodes: NodeId[];
};

const ICONS: Record<NodeId, ModuleIcon> = {
  inventory: "inventory",
  investigator: "investigator",
  verifier: "verifier",
  z3: "z3",
  repair: "repair",
  sandbox: "sandbox",
  approvals: "approvals",
  store: "store",
  replay: "replay",
};

const label = (id: NodeId) => NODES.find((x) => x.id === id)!.label;

const node = (id: NodeId): Card => {
  const n = NODES.find((x) => x.id === id)!;
  const first = EDGES.find((e) => e.from === id) ?? EDGES.find((e) => e.to === id);
  return {
    name: n.label,
    role: n.role,
    path: n.path,
    icon: ICONS[id],
    calls: { from: EDGES.filter((e) => e.to === id).map((e) => label(e.from)), to: EDGES.filter((e) => e.from === id).map((e) => label(e.to)) },
    note: first?.sentence,
    nodes: [id],
  };
};

/* Tabs follow the product's own orbits (architecture.ts ORBITS), plus the service shell from the README diagram. */
const TABS = {
  Agent: [
    node("inventory"),
    node("investigator"),
    {
      name: "Recorded replay",
      role: "The default investigator: a recorded Gemini run",
      path: "recordings/airline-last-seat.json",
      icon: "recorded",
      calls: { from: ["Recording"], to: ["Investigator"] },
      facts: ["gemini-3.5-flash-lite", "recorded 10 December 2026"],
      note: "Without flags the investigator replays this recording, with its provenance. No API key is needed.",
      nodes: ["investigator"],
    },
    {
      name: "Live Gemini",
      role: "Called only with --live and GEMINI_API_KEY",
      path: "missingapi/agent/providers.py",
      icon: "live",
      calls: { from: ["--live"], to: ["Investigator"] },
      facts: ["--live / -Live", "GEMINI_API_KEY"],
      note: "A scripted planner exists only as a labelled fallback. Verification never depends on the mode.",
      nodes: ["investigator"],
    },
  ],
  Checker: [node("verifier"), node("z3"), node("repair")],
  "Sign-off": [node("sandbox"), node("approvals"), node("store"), node("replay")],
  Service: [
    {
      name: "Browser",
      role: "Landing at /, workbench at /workbench",
      path: "web/src",
      icon: "browser",
      calls: { from: ["Visitor"], to: ["FastAPI"] },
      facts: ["HTTP + role headers"],
      note: "The React workbench and the landing page, served as the built UI.",
      nodes: [],
    },
    {
      name: "FastAPI service",
      role: "Starts the service and serves the built UI",
      path: "missingapi/serve.py",
      icon: "server",
      calls: { from: ["Browser"], to: ["api/routes.py"] },
      facts: ["--reset-demo", "--live"],
      note: "--reset-demo starts a clean demo case, --live enables the Gemini route.",
      nodes: [],
    },
    {
      name: "Audit state machine",
      role: "Drives investigator, verifier, repair, rehearsal and approvals",
      path: "missingapi/api/audit.py",
      icon: "statemachine",
      calls: { from: ["FastAPI"], to: ["Investigator", "Verifier", "Store"] },
      note: "GET /api/audits/{id}/bundle returns the bundle.json that replays offline.",
      nodes: ["investigator", "verifier", "store"],
    },
  ],
} satisfies Record<string, Card[]>;

type Tab = keyof typeof TABS;
const TAB_NAMES = Object.keys(TABS) as Tab[];

/** The card's own call paths: callers on the left, the component in the middle, callees on the right. */
function CallPaths({ card }: { card: Card }) {
  const W = 312;
  const H = 132;
  const cx = W / 2;
  const cy = H / 2;
  const ys = (n: number) => Array.from({ length: n }, (_, i) => (n === 1 ? cy : 22 + (i * (H - 44)) / (n - 1)));
  const fromY = ys(card.calls.from.length);
  const toY = ys(card.calls.to.length);
  return (
    <svg className="ma-calls" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${card.name}: called by ${card.calls.from.join(", ") || "nothing"}; calls ${card.calls.to.join(", ") || "nothing"}.`}>
      {card.calls.from.map((f, i) => (
        <g key={`f-${f}`}>
          <path className="ma-calls__edge" d={`M78 ${fromY[i]} C ${cx - 40} ${fromY[i]}, ${cx - 50} ${cy}, ${cx - 26} ${cy}`} />
          <rect className="ma-calls__pill" x="2" y={fromY[i] - 11} width="76" height="22" rx="11" />
          <text className="ma-calls__text" x="40" y={fromY[i] + 4}>{f.length > 11 ? `${f.slice(0, 10)}…` : f}</text>
        </g>
      ))}
      {card.calls.to.map((t, i) => (
        <g key={`t-${t}`}>
          <path className="ma-calls__edge ma-calls__edge--out" d={`M${cx + 26} ${cy} C ${cx + 50} ${cy}, ${cx + 40} ${toY[i]}, ${W - 78} ${toY[i]}`} />
          <rect className="ma-calls__pill ma-calls__pill--out" x={W - 78} y={toY[i] - 11} width="76" height="22" rx="11" />
          <text className="ma-calls__text" x={W - 40} y={toY[i] + 4}>{t.length > 11 ? `${t.slice(0, 10)}…` : t}</text>
        </g>
      ))}
      <circle className="ma-calls__halo" cx={cx} cy={cy} r="26" />
      <circle className="ma-calls__core" cx={cx} cy={cy} r="18" />
      <g transform={`translate(${cx - 11} ${cy - 11})`} className="ma-calls__icon">
        <ModuleGlyph name={card.icon} />
      </g>
    </svg>
  );
}

function CardPanel({ card }: { card: Card }) {
  return (
    <div className="ma-comp-panel">
      <div className="ma-comp-panel__bar" aria-hidden="true">
        <i />
        <i />
        <i />
        <span>{card.path}</span>
      </div>
      <div className="ma-comp-panel__body">
        {card.facts?.map((l) => (
          <div key={l} className="ma-comp-panel__line">
            {l}
          </div>
        ))}
        {card.note && <p className="ma-comp-panel__note">{card.note}</p>}
      </div>
    </div>
  );
}

/** Pointer-following light and a slight tilt; both off for coarse pointers and reduced motion (in CSS). */
function spotlight(e: ReactPointerEvent<HTMLElement>) {
  const el = e.currentTarget;
  const r = el.getBoundingClientRect();
  const x = (e.clientX - r.left) / r.width;
  const y = (e.clientY - r.top) / r.height;
  el.style.setProperty("--mx", `${(x * 100).toFixed(1)}%`);
  el.style.setProperty("--my", `${(y * 100).toFixed(1)}%`);
  el.style.setProperty("--rx", `${((0.5 - y) * 4).toFixed(2)}deg`);
  el.style.setProperty("--ry", `${((x - 0.5) * 5).toFixed(2)}deg`);
}
function unlight(e: ReactPointerEvent<HTMLElement>) {
  const el = e.currentTarget;
  el.style.setProperty("--rx", "0deg");
  el.style.setProperty("--ry", "0deg");
}

export function ComponentsCarousel() {
  const [tab, setTab] = useState<Tab>("Agent");
  const [edge, setEdge] = useState({ start: true, end: false, progress: 0, size: 1 });
  const scroller = useRef<HTMLDivElement>(null);
  const drag = useRef({ active: false, x: 0, left: 0, moved: 0 });
  const cards = TABS[tab];
  const group = [...new Set(cards.flatMap((c) => c.nodes))];

  const measure = useCallback(() => {
    const el = scroller.current;
    if (!el) return;
    const max = el.scrollWidth - el.clientWidth;
    setEdge({ start: el.scrollLeft <= 2, end: el.scrollLeft >= max - 2, progress: max > 0 ? el.scrollLeft / max : 0, size: el.clientWidth / el.scrollWidth });
  }, []);

  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    el.scrollTo({ left: 0 });
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [tab, measure]);

  const page = (dir: 1 | -1) => {
    const el = scroller.current;
    if (!el) return;
    const card = el.querySelector<HTMLElement>(".ma-ext-card");
    const step = card ? card.offsetWidth + parseFloat(getComputedStyle(el.firstElementChild!).columnGap || "0") : 320;
    el.scrollBy({ left: dir * step, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  };

  // mouse drag to scroll; touch and trackpads scroll natively
  const onDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (e.pointerType !== "mouse" || e.button !== 0 || (e.target as Element).closest(".ma-flow")) return;
    drag.current = { active: true, x: e.clientX, left: e.currentTarget.scrollLeft, moved: 0 };
  };
  const onMove = (e: ReactPointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (!d.active) return;
    const dx = e.clientX - d.x;
    d.moved = Math.max(d.moved, Math.abs(dx));
    if (d.moved > 4) {
      e.currentTarget.classList.add("is-dragging");
      e.currentTarget.scrollLeft = d.left - dx;
    }
  };
  const onUp = (e: ReactPointerEvent<HTMLDivElement>) => {
    drag.current.active = false;
    e.currentTarget.classList.remove("is-dragging");
  };

  return (
    <section id="components" className="ma-ext ma-has-wash">
      <ShaderField kind="grainient" tone="wash" className="ma-wash ma-wash--components" />
      <div className="ma-ext__head">
        <div className="ma-heading">
          <h2>There’s a module for that.</h2>
          <p>Each one is a real call path in the service.</p>
        </div>
        <div className="ma-tabs" role="tablist" aria-label="Component groups">
          {TAB_NAMES.map((t) => (
            <button key={t} type="button" role="tab" aria-selected={t === tab} className="ma-tab" onClick={() => setTab(t)}>
              {t}
            </button>
          ))}
        </div>
      </div>
      <div
        className="ma-ext__viewport"
        ref={scroller}
        role="region"
        aria-label={`${tab} components, scroll sideways for more`}
        tabIndex={0}
        onScroll={measure}
        onPointerDown={onDown}
        onPointerMove={onMove}
        onPointerUp={onUp}
        onPointerLeave={onUp}
        onClickCapture={(e) => {
          if (drag.current.moved > 4) {
            e.preventDefault();
            e.stopPropagation();
            drag.current.moved = 0;
          }
        }}
      >
        <div className="ma-ext__track">
          {cards.map((c, i) => {
            const [bg, shadow] = SURFACES[(TAB_NAMES.indexOf(tab) * 2 + i) % SURFACES.length];
            return (
              <a
                key={`${tab}-${c.name}`}
                href="#architecture"
                className="ma-ext-card"
                style={{ backgroundImage: bg, boxShadow: shadow }}
                onPointerMove={spotlight}
                onPointerLeave={unlight}
                draggable={false}
              >
                <div className="ma-ext-card__head">
                  <div className="ma-ext-card__title">
                    <span className="ma-ext-card__icon" aria-hidden="true">
                      <ModuleGlyph name={c.icon} />
                    </span>
                    {c.name}
                    <span className="ma-ext-card__chev">
                      <ChevronIcon />
                    </span>
                  </div>
                  <p className="ma-ext-card__desc">{c.role}</p>
                </div>
                <div className="ma-ext-card__img">
                  <CallPaths card={c} />
                  <CardPanel card={c} />
                </div>
              </a>
            );
          })}
          <div key={`${tab}-flow`} className="ma-ext-card ma-ext-card--flow">
            <div className="ma-ext-card--flow__head">
              <span className="ma-kicker">All nine components</span>
              <p>Hover a component for its role. Click to replay how the call graph forms.</p>
            </div>
            <ComponentFlow highlight={group} className="ma-ext-card--flow__canvas" />
            <a href="#architecture" className="ma-ext-card--flow__link">
              See how a finding is made →
            </a>
          </div>
        </div>
      </div>
      <div className="ma-ext__foot">
        <a href="#architecture" className="ma-ext__more">
          See the architecture →
        </a>
        <div className="ma-ext__progress" aria-hidden="true">
          <span style={{ width: `${Math.max(12, edge.size * 100)}%`, left: `${edge.progress * (100 - Math.max(12, edge.size * 100))}%` }} />
        </div>
        <div className="ma-ext__arrows">
          <button type="button" className="ma-round-btn" aria-label="Previous components" disabled={edge.start} onClick={() => page(-1)}>
            <ChevronIcon direction="left" />
          </button>
          <button type="button" className="ma-round-btn" aria-label="Next components" disabled={edge.end} onClick={() => page(1)}>
            <ChevronIcon />
          </button>
        </div>
      </div>
    </section>
  );
}
