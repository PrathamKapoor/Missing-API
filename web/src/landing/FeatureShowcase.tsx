import { useEffect, useState, type ReactNode } from "react";
import { CASE, LOOP } from "./content";
import { FrameIcon, GapIcon, InvestigateIcon, MarkIcon, RehearseIcon, RepairIcon } from "./Icons";
import { Ribbons } from "./Ribbons";

/* Typing script: reveals `text` one character at a time once mounted (time-driven). */
function useTyped(text: string, delay = 700, speed = 90) {
  const [n, setN] = useState(0);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const done = setTimeout(() => setN(text.length), 0);
      return () => clearTimeout(done);
    }
    let i = 0;
    let timer: ReturnType<typeof setTimeout>;
    const tick = () => {
      i += 1;
      setN(i);
      if (i < text.length) timer = setTimeout(tick, speed);
    };
    timer = setTimeout(tick, delay);
    return () => clearTimeout(timer);
  }, [text, delay, speed]);
  return text.slice(0, n);
}

function SearchBar({ value, placeholder, right }: { value: string; placeholder: string; right?: ReactNode }) {
  return (
    <div className="ma-win__search">
      <span className="ma-win__back" aria-hidden="true">
        ←
      </span>
      <span className="ma-win__search-text">
        {value ? value : null}
        <span className="ma-win__caret" />
        {!value && <span className="ma-win__placeholder">{placeholder}</span>}
      </span>
      {right}
    </div>
  );
}

function Footer({ left, action }: { left: ReactNode; action: string }) {
  return (
    <div className="ma-win__foot">
      <div className="ma-win__foot-left">{left}</div>
      <div className="ma-win__foot-right">
        <span>{action}</span>
        <span className="ma-kbd">↵</span>
        <span className="ma-win__sep" />
        <span className="ma-win__hint">Actions</span>
        <span className="ma-kbd">Ctrl</span>
        <span className="ma-kbd">K</span>
      </div>
    </div>
  );
}

const Glyph = ({ c, bg }: { c: string; bg?: string }) => (
  <span className="ma-win__glyph" style={bg ? { background: bg, color: "#fff" } : undefined}>
    {c}
  </span>
);

/* 1 — the decision contract: lookups on the left, the selected lookup's detail on the right. */
function FrameWindow() {
  const rows: { label: string; glyph: string; bg?: string }[] = [
    ...CASE.visible.map((v) => ({ label: v.label, glyph: "⌕", bg: "#2f7cf6" })),
    { label: CASE.situations[0].correct_action_label.replace("Give the last NV 417 seat", "Action: seat"), glyph: "→", bg: "#59a86b" },
    { label: CASE.situations[1].correct_action_label.replace("Give the last NV 417 seat", "Action: seat"), glyph: "→", bg: "#59a86b" },
    { label: CASE.situations[0].label, glyph: "◐" },
    { label: CASE.situations[1].label, glyph: "◑" },
  ];
  const sel = CASE.visible[0];
  return (
    <div className="ma-win">
      <SearchBar value="" placeholder="Type to filter the contract..." right={<span className="ma-win__chip">☰ All Entries ⌄</span>} />
      <div className="ma-win__body">
        <div className="ma-win__list ma-win__list--split">
          <div className="ma-win__section">Authorized lookups</div>
          {rows.map((r, i) => (
            <div key={r.label} className="ma-win__row" data-active={i === 0}>
              <Glyph c={r.glyph} bg={r.bg} />
              {r.label}
            </div>
          ))}
        </div>
        <div className="ma-win__detail">
          <div className="ma-win__preview ma-win__preview--value">
            <div>{String(sel.value)}</div>
            <span className="ma-mono">{sel.id}</span>
          </div>
          <div className="ma-win__section" style={{ padding: 0 }}>
            Information
          </div>
          <div className="ma-win__info-row">
            Lookup <b>{sel.label}</b>
          </div>
          <div className="ma-win__info-row">
            Returns <b>{String(sel.value)}</b>
          </div>
          <div className="ma-win__info-row">
            Fixture <b>{CASE.source.fixture}</b>
          </div>
        </div>
      </div>
      <Footer
        left={
          <>
            <MarkIcon width={16} height={16} />
            Decision contract · synthetic
          </>
        }
        action="Investigate this decision"
      />
    </div>
  );
}

/* 2 — investigator: the AS-4 question is asked of an owner; tools run, the verdict is requested. */
function InvestigateWindow() {
  const typed = useTyped("how does Coastline report waitlisted bookings?", 600, 70);
  const idle = [
    { t: "Read the inventory", s: "4 authorized lookups", glyph: "⌕" },
    { t: "Ask an owner", s: "Partner data steward", glyph: "?" },
    { t: "Request a check", s: "Verifier", glyph: "✓" },
    { t: "Continue the run", s: "Investigator", glyph: "▸" },
    { t: "Reset demo", s: "Workbench", glyph: "↺" },
  ];
  return (
    <div className="ma-win">
      <SearchBar value={typed} placeholder="Ask about the inventory..." right={<span className="ma-win__hint">Recorded ⇥</span>} />
      <div className="ma-win__body">
        <div className="ma-win__list">
          <div className="ma-win__section">{typed ? "Assumption AS-4" : "Investigation"}</div>
          {(typed
            ? [
                { t: "Ask the partner data steward", s: typed, glyph: "?" },
                { t: "Request a check", s: "the investigator cannot write a verdict", glyph: "✓" },
              ]
            : idle
          ).map((r, i) => (
            <div key={r.t} className="ma-win__row" data-active={i === 0}>
              <Glyph c={r.glyph} bg={i === 0 ? "#ff6363" : undefined} />
              {r.t}
              <span className="ma-win__row-sub">{r.s}</span>
              <span className="ma-win__row-end">Step</span>
            </div>
          ))}
        </div>
      </div>
      <Footer left={<span className="ma-mono">recordings/airline-last-seat.json</span>} action="Answer as owner" />
    </div>
  );
}

/* 3 — the gap: each strip is one situation through every authorized lookup; only the hidden column differs. */
function GapWindow() {
  const typed = useTyped("same results", 500, 110);
  const cols = ["Seats", "Ines", "Tomas", "Ines tier", "Tomas tier", "First", "Ines backup", "Tomas backup"];
  const strip = (s: (typeof CASE.situations)[number]) => [
    "1",
    "disrupted",
    "disrupted",
    "silver",
    "silver",
    "Ines",
    s.backup.ines,
    s.backup.tomas,
  ];
  const a = strip(CASE.situations[0]);
  const b = strip(CASE.situations[1]);
  const cells = [...cols, ...a, ...b, ...a.map((x, i) => (x === b[i] ? "=" : "≠"))];
  return (
    <div className="ma-win">
      <SearchBar value={typed} placeholder="Search situations..." right={<span className="ma-win__chip">All Situations ⌄</span>} />
      <div className="ma-win__body">
        <div className="ma-win__list">
          <div className="ma-win__section">Smallest conflicting example · Z3 agrees</div>
          <div className="ma-win__emoji-grid ma-win__emoji-grid--strips">
            {cells.map((c, i) => (
              <div
                key={i}
                className="ma-win__emoji"
                data-head={i < 8 || undefined}
                data-hidden={i % 8 >= 6 || undefined}
                data-active={i === 30 || undefined}
              >
                {c}
              </div>
            ))}
          </div>
        </div>
      </div>
      <Footer left={<>Verifier – {CASE.verdicts.agent_tools}</>} action="Open the finding" />
    </div>
  );
}

/* 4 — repairs: existing tools on the left, the cheapest permitted query on the right. */
function RepairWindow() {
  const typed = useTyped("cheapest permitted query", 500, 80);
  const done = typed.length > 12;
  return (
    <div className="ma-win">
      <SearchBar value={typed} placeholder="Search candidate queries..." right={<span className="ma-win__hint">Cost order ⇥</span>} />
      <div className="ma-win__body">
        <div className="ma-win__list">
          <div className="ma-win__section">Repairs compared</div>
          <div className="ma-win__calc">
            <div>
              Existing tools
              <small>{CASE.verdicts.agent_tools}</small>
            </div>
            <div>
              {done ? CASE.repair.minimal[0][0] : "Searching…"}
              <small>{done ? `cost ${CASE.repair.min_cost} · ${CASE.repair.optimality}` : "Permitted partner queries"}</small>
            </div>
          </div>
          <div className="ma-win__section">Why candidates were rejected</div>
          {["Not enough on its own", "Not allowed by the data owner", "Returns the decision itself"].map((t) => (
            <div key={t} className="ma-win__row">
              <Glyph c="×" />
              {t}
              <span className="ma-win__row-sub">rejection reason</span>
              <span className="ma-win__row-end">Rejected</span>
            </div>
          ))}
        </div>
      </div>
      <Footer left={<span className="ma-mono">missingapi/verifier/repair.py</span>} action="Stage this set" />
    </div>
  );
}

/* 5 — rehearsal answers cycle, then the two owners sign one bundle digest. */
const REHEARSAL = [
  ["Confirmed", "Synthetic partner answer"],
  ["Waitlisted", "Synthetic partner answer"],
  ["Expired", "Synthetic partner answer"],
  ["Denied", "Synthetic partner answer"],
  ["Timed out", "Synthetic partner answer"],
  ["Service owner", "Approves the bundle digest"],
  ["Partner data steward", "Approves the bundle digest"],
];

function RehearseWindow() {
  const typed = useTyped("rehearse cq_backup_confirmed", 400, 70);
  const [active, setActive] = useState(0);
  useEffect(() => {
    if (typed.length < 28) return;
    const id = setInterval(() => setActive((a) => (a + 1) % 5), 1100);
    return () => clearInterval(id);
  }, [typed.length]);
  return (
    <div className="ma-win">
      <SearchBar value={typed} placeholder="Search rehearsal..." right={<span className="ma-win__hint">Sandbox ⇥</span>} />
      <div className="ma-win__body">
        <div className="ma-win__list">
          <div className="ma-win__section">Rehearsal and approvals</div>
          {REHEARSAL.map(([t, s], i) => (
            <div key={t} className="ma-win__row" data-active={i === active}>
              <Glyph c={i < 5 ? "▣" : "✓"} bg={i < 5 ? "#2f7cf6" : "#59a86b"} />
              {t}
              <span className="ma-win__row-sub">{s}</span>
              <span className="ma-win__row-end">{i < 5 ? "Rehearsal" : "Approval"}</span>
            </div>
          ))}
        </div>
      </div>
      <Footer left={<span className="ma-mono">missingapi/sandbox.py</span>} action="Approve bundle" />
    </div>
  );
}

const STATES = [
  { ...LOOP[0], Icon: FrameIcon, Win: FrameWindow },
  { ...LOOP[1], Icon: InvestigateIcon, Win: InvestigateWindow },
  { ...LOOP[2], Icon: GapIcon, Win: GapWindow },
  { ...LOOP[3], Icon: RepairIcon, Win: RepairWindow },
  { ...LOOP[4], Icon: RehearseIcon, Win: RehearseWindow },
];

export function FeatureShowcase() {
  const [active, setActive] = useState(0);
  const state = STATES[active];
  const Win = state.Win;
  return (
    <section id="loop" className="ma-section ma-feature">
      <div className="ma-heading ma-heading--center">
        <h2>Find the gap, not a better prompt.</h2>
        <p>One decision, the lookups it may call.</p>
      </div>
      <div className="ma-feature__frame">
        <div className="ma-feature__screen">
          <Ribbons
            className="ma-feature__bg"
            tone="red"
            blur={16}
            band={104}
            angle={42}
            mask="radial-gradient(36% 42% at 50% 64%, #000 45%, transparent 100%)"
          />
          <div className="ma-feature__window-slot">
            <Win key={active} />
          </div>
          <div className="ma-dock" role="toolbar" aria-label="Product loop demos">
            {STATES.map((s, i) => (
              <button
                key={s.label}
                type="button"
                className="ma-dock__item"
                aria-pressed={i === active}
                aria-label={s.label}
                onClick={() => setActive(i)}
              >
                <s.Icon />
                {i === active && <span className="ma-dock__tip">{s.label}</span>}
              </button>
            ))}
          </div>
        </div>
      </div>
      <p className="ma-feature__caption" aria-live="polite">
        <strong>{state.lead}</strong> {state.text}
      </p>
    </section>
  );
}
