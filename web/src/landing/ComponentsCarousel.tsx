import { useEffect, useRef, useState } from "react";
import { EDGES, NODES, type NodeId } from "./architecture";
import { ChevronIcon } from "./Icons";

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

type Card = { name: string; role: string; path: string; lines: string[]; glyph: string; note?: string };

const GLYPHS: Record<NodeId, string> = {
  inventory: "≡",
  investigator: "⌕",
  verifier: "✓",
  z3: "Z3",
  repair: "$",
  sandbox: "◎",
  approvals: "✎",
  store: "▤",
  replay: "↺",
};

const node = (id: NodeId): Card => {
  const n = NODES.find((x) => x.id === id)!;
  const out = EDGES.filter((e) => e.from === id).map((e) => `→ ${NODES.find((x) => x.id === e.to)!.label}`);
  const inc = EDGES.filter((e) => e.to === id).map((e) => `← ${NODES.find((x) => x.id === e.from)!.label}`);
  const first = EDGES.find((e) => e.from === id) ?? EDGES.find((e) => e.to === id);
  return { name: n.label, role: n.role, path: n.path, lines: [...inc, ...out], glyph: GLYPHS[id], note: first?.sentence };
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
      lines: ["gemini-3.5-flash-lite", "recorded 10 December 2026"],
      glyph: "▶",
      note: "Without flags the investigator replays this recording, with its provenance. No API key is needed.",
    },
    {
      name: "Live Gemini",
      role: "Called only with --live and GEMINI_API_KEY",
      path: "missingapi/agent/providers.py",
      lines: ["--live / -Live", "GEMINI_API_KEY"],
      glyph: "◆",
      note: "A scripted planner exists only as a labelled fallback. Verification never depends on the mode.",
    },
  ],
  Checker: [node("verifier"), node("z3"), node("repair")],
  "Sign-off": [node("sandbox"), node("approvals"), node("store"), node("replay")],
  Service: [
    {
      name: "Browser",
      role: "Landing at /, workbench at /workbench",
      path: "web/src",
      lines: ["→ FastAPI service", "HTTP + role headers"],
      glyph: "◫",
      note: "The React workbench and the landing page, served as the built UI.",
    },
    {
      name: "FastAPI service",
      role: "Starts the service and serves the built UI",
      path: "missingapi/serve.py",
      lines: ["→ api/routes.py", "--reset-demo", "--live"],
      glyph: "⚙",
      note: "--reset-demo starts a clean demo case, --live enables the Gemini route.",
    },
    {
      name: "Audit state machine",
      role: "Drives investigator, verifier, repair, rehearsal and approvals",
      path: "missingapi/api/audit.py",
      lines: ["→ Investigator", "→ Verifier", "→ Store"],
      glyph: "⇄",
      note: "GET /api/audits/{id}/bundle returns the bundle.json that replays offline.",
    },
  ],
} satisfies Record<string, Card[]>;

type Tab = keyof typeof TABS;
const TAB_NAMES = Object.keys(TABS) as Tab[];

function CardPanel({ card }: { card: Card }) {
  return (
    <div className="ma-comp-panel" aria-hidden="true">
      <div className="ma-comp-panel__bar">
        <i />
        <i />
        <i />
        <span>{card.path}</span>
      </div>
      <div className="ma-comp-panel__body">
        {card.lines.map((l) => (
          <div key={l} className="ma-comp-panel__line">
            {l}
          </div>
        ))}
        {card.note && <p className="ma-comp-panel__note">{card.note}</p>}
      </div>
    </div>
  );
}

export function ComponentsCarousel() {
  const [tab, setTab] = useState<Tab>("Agent");
  const [index, setIndex] = useState(0);
  const [step, setStep] = useState(416);
  const [viewW, setViewW] = useState(1204);
  const viewport = useRef<HTMLDivElement>(null);
  const cards = TABS[tab];
  const total = cards.length + 1; // + the closing "all components" card

  useEffect(() => {
    const measure = () => {
      setStep(window.innerWidth < 768 ? 324 : 416); // card width plus gap
      setViewW(viewport.current?.clientWidth ?? 1204);
    };
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, []);

  const visible = Math.max(1, Math.floor((viewW + 56) / step));
  const max = Math.max(0, total - visible);
  const clamped = Math.min(index, max);
  const offset = TAB_NAMES.indexOf(tab) * 2;

  return (
    <section id="components" className="ma-ext">
      <div className="ma-ext__head">
        <div className="ma-heading">
          <h2>There’s a module for that.</h2>
          <p>Each one is a real call path in the service.</p>
        </div>
        <div className="ma-tabs" role="tablist" aria-label="Component groups">
          {TAB_NAMES.map((t) => (
            <button
              key={t}
              type="button"
              role="tab"
              aria-selected={t === tab}
              className="ma-tab"
              onClick={() => {
                setTab(t);
                setIndex(0);
              }}
            >
              {t}
            </button>
          ))}
        </div>
      </div>
      <div className="ma-ext__viewport" ref={viewport}>
        <div className="ma-ext__track" style={{ transform: `translateX(${-clamped * step}px)` }}>
          {cards.map((c, i) => {
            const [bg, shadow] = SURFACES[(offset + i) % SURFACES.length];
            return (
              <a key={`${tab}-${c.name}`} href="#architecture" className="ma-ext-card" style={{ backgroundImage: bg, boxShadow: shadow }}>
                <div className="ma-ext-card__head">
                  <div className="ma-ext-card__title">
                    <span className="ma-ext-card__icon ma-ext-card__icon--glyph" aria-hidden="true">
                      {c.glyph}
                    </span>
                    {c.name}
                    <span className="ma-ext-card__chev">
                      <ChevronIcon />
                    </span>
                  </div>
                  <p className="ma-ext-card__desc">{c.role}</p>
                </div>
                <div className="ma-ext-card__img">
                  <CardPanel card={c} />
                </div>
              </a>
            );
          })}
          <a key={`${tab}-more`} href="#architecture" className="ma-ext-card ma-ext-card--more">
            <svg className="ma-ext-card__orbits" viewBox="0 0 240 240" aria-hidden="true">
              {[44, 76, 108].map((r) => (
                <circle key={r} cx="120" cy="120" r={r} fill="none" stroke="rgba(255,255,255,.14)" />
              ))}
              {NODES.map((n) => {
                const r = [44, 76, 108][n.orbit];
                const a = (n.angle * Math.PI) / 180;
                return <circle key={n.id} cx={120 + r * Math.cos(a)} cy={120 + r * Math.sin(a)} r="5" fill={n.orbit === 1 ? "#ff6363" : "#fff"} />;
              })}
              <circle cx="120" cy="120" r="9" fill="#ff6363" />
            </svg>
            <h3>All nine components</h3>
            <p>See how a finding is made</p>
          </a>
        </div>
      </div>
      <div className="ma-ext__foot">
        <a href="#architecture" className="ma-ext__more">
          See the architecture →
        </a>
        <div className="ma-ext__arrows">
          <button
            type="button"
            className="ma-round-btn"
            aria-label="Previous components"
            disabled={clamped === 0}
            onClick={() => setIndex(Math.max(0, clamped - 1))}
          >
            <ChevronIcon direction="left" />
          </button>
          <button
            type="button"
            className="ma-round-btn"
            aria-label="Next components"
            disabled={clamped >= max}
            onClick={() => setIndex(Math.min(max, clamped + 1))}
          >
            <ChevronIcon />
          </button>
        </div>
      </div>
    </section>
  );
}
