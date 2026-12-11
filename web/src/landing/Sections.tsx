import { NODES, EDGES } from "./architecture";
import { CASE, LIMITS, README, REPLAY, WORKBENCH, readme } from "./content";
import { CopyCommand } from "./CopyCommand";
import { WorkbenchBlock } from "./Hero";
import { ArrowUpRightIcon, DocIcon, LockIcon, MarkIcon, TerminalIcon, WorkbenchIcon } from "./Icons";
import { IsoFigure } from "./IsoFigure";
import { ctaOffsets, ctaRows, Keyboard, valuesRows } from "./Keyboard";
import { Ribbons } from "./Ribbons";

const edge = (from: string, to: string) => EDGES.find((e) => e.from === from && e.to === to)!.sentence;

/* 3 — principles keyboard */
export function Values() {
  return (
    <section id="principles" className="ma-values-wrap">
      <div className="ma-values">
        <div className="ma-values__kbd">
          <Keyboard rows={valuesRows} offsets={[0, 0, 0, 0, 0, 0]} />
        </div>
        <div className="ma-values__text">
          <div className="ma-heading">
            <h2>The model never writes the verdict.</h2>
            <p>The verifier does, and Z3 checks it again.</p>
          </div>
          <a href={WORKBENCH} className="ma-btn-light">
            <WorkbenchIcon />
            Workbench
          </a>
        </div>
      </div>
    </section>
  );
}

/* 5 — investigator modes */
export function Modes() {
  const steps = ["Read the inventory", "Call nv_seat_map", "Call nv_pnr_status", "Ask the partner data steward", "Request a check", "Compare repairs"];
  return (
    <section id="modes" className="ma-ai">
      <div className="ma-ai__head">
        <span className="ma-eyebrow">Investigator</span>
        <h2>Recorded by default, live on request</h2>
        <p>Every step says which mode ran. Verification never depends on it.</p>
      </div>
      <div className="ma-ai__grid">
        <article className="ma-ai-card ma-ai-card--wide">
          <div className="ma-ai-card__media">
            <div className="ma-chat" aria-hidden="true">
              <div className="ma-chat__side">
                <div className="ma-chat__tools">▯ ▷ ↺</div>
                <div className="ma-chat__search">Search steps</div>
                <div className="ma-chat__item ma-chat__item--folder">Last-seat case</div>
                <div className="ma-chat__item ma-chat__item--folder">Recorded</div>
                <div className="ma-chat__item ma-chat__item--folder">Live</div>
                {steps.map((c, i) => (
                  <div key={c} className="ma-chat__item" data-active={i === 3}>
                    {c}
                  </div>
                ))}
              </div>
              <div className="ma-chat__main">
                <div className="ma-chat__bar">
                  <b>Investigate this decision</b>
                  <span>gemini-3.5-flash-lite · recorded</span>
                </div>
                <div className="ma-chat__bubble">
                  Two disrupted passengers need the last seat on <span className="ma-chat__tag">NV 417</span>. Who should
                  get it? Check with <span className="ma-chat__tag">nv_pnr_status</span> and{" "}
                  <span className="ma-chat__tag">nv_booking_order</span>.
                </div>
                <div className="ma-chat__steps">
                  <div>◌ Calling nv_loyalty_tier</div>
                  <div>◌ Asking the partner data steward (AS-4)</div>
                  <div>☑ Check requested from the verifier</div>
                </div>
                <div className="ma-chat__answer">{edge("investigator", "verifier")}</div>
              </div>
            </div>
          </div>
          <h3>Investigator</h3>
          <p>The model chooses tools; tool calls, the checker and the rehearsal run for real in every mode.</p>
        </article>
        <article className="ma-ai-card">
          <div className="ma-ai-card__media ma-quick-ai" aria-hidden="true">
            <div className="ma-quick-ai__bar">
              <MarkIcon width={20} height={20} />
              {REPLAY.serve}
              <small>Recorded ⇥</small>
            </div>
            <div className="ma-quick-ai__list">
              <div>Replays recordings/airline-last-seat.json</div>
              <div>A live gemini-3.5-flash-lite run</div>
              <div>Recorded on 10 December 2026</div>
              <div>Kept with its provenance</div>
              <div>Needs no API key</div>
              <div>Sends nothing to a model provider</div>
            </div>
          </div>
          <h3>Recorded mode</h3>
          <p>Without flags the investigator replays a recorded live run, so the workbench runs without an API key.</p>
        </article>
        <article className="ma-ai-card ma-ai-card--ext">
          <div className="ma-ai-card__media">
            <div className="ma-ai-ext">
              <div className="ma-ai-ext__code" aria-hidden="true">
                <span className="ma-ai-ext__dim"># Windows (PowerShell)</span>
                <span>{REPLAY.runWin} -Live</span>
                <span className="ma-ai-ext__dim"># macOS or Linux</span>
                <span>{REPLAY.runPosix} --live</span>
                <span className="ma-ai-ext__dim"># needs GEMINI_API_KEY, see .env.example</span>
              </div>
            </div>
          </div>
          <h3>Live mode</h3>
          <p>With --live and GEMINI_API_KEY set, Gemini runs. A scripted planner is a labelled fallback.</p>
        </article>
      </div>
      <a href="#limits" className="ma-ai__learn">
        Read where a result stops →
      </a>
    </section>
  );
}

/* 7 — offline replay */
export function Replay() {
  return (
    <section id="replay" className="ma-section">
      <div className="ma-container">
        <div className="ma-heading ma-heading--center">
          <h2>Don&apos;t take its word. Replay it.</h2>
          <p>Every finding replays offline from a frozen file.</p>
        </div>
        <div className="ma-auto">
          <article className="ma-auto-card ma-auto-card--wide">
            <Ribbons
              className="ma-auto-card__glass"
              tone="blue"
              blur={4}
              band={92}
              angle={58}
              mask="radial-gradient(48% 44% at 52% 60%, #000 40%, transparent 100%)"
            />
            <div className="ma-snippet-box" aria-hidden="true">
              replay verify → {CASE.verdicts.agent_tools}
              <span className="ma-snippet-box__emoji">✓</span>
              <span className="ma-snippet-box__send">Run</span>
            </div>
            <div className="ma-auto-card__text">
              <h5>
                <TerminalIcon />
                Verify
              </h5>
              <p>Rebuilds the finding from the fixture. Needs no API key and sends nothing to a model provider.</p>
            </div>
          </article>
          <article className="ma-auto-card">
            <div className="ma-quicklinks" aria-hidden="true">
              <div className="ma-quicklinks__search">
                <MarkIcon width={20} height={20} />
                repairs
              </div>
              <div className="ma-win__section">Results</div>
              <div className="ma-win__row" data-active="true">
                <span className="ma-win__glyph" style={{ background: "#59a86b", color: "#fff" }}>
                  ✓
                </span>
                {CASE.repair.verdict} <span className="ma-win__row-sub">settles every feasible case</span>
              </div>
              <div className="ma-win__row">
                <span className="ma-win__glyph">$</span>
                {CASE.repair.minimal[0][0]} <span className="ma-win__row-sub">3.0 verified</span>
              </div>
            </div>
            <div className="ma-auto-card__text">
              <h5>
                <DocIcon />
                Repairs
              </h5>
              <p>Prints the cheapest permitted set, its cost and whether its optimality is verified.</p>
            </div>
          </article>
          <article className="ma-auto-card">
            <div className="ma-hotkeys" aria-hidden="true">
              <div className="ma-key" style={{ width: 130 }}>
                exit
              </div>
              <span>+</span>
              <div className="ma-key">1</div>
            </div>
            <div className="ma-auto-card__text">
              <h5>
                <LockIcon />
                Tamper rejection
              </h5>
              <p>Change one field in a bundle and check prints “{REPLAY.checkTampered}” and exits 1.</p>
            </div>
          </article>
        </div>
      </div>
    </section>
  );
}

/* 8 — withdrawal: what the workbench does, and the withdrawn proposal */
export function Withdrawal() {
  const items = [
    "Tries existing lookups first.",
    "Asks an owner.",
    "Records every rejection.",
    "Rehearses timeouts.",
    "Voids stale approvals.",
    "Keeps Unknown as Unknown.",
    "Replays offline.",
    "Names the mode that ran.",
  ];
  return (
    <section id="withdrawal" className="ma-section">
      <div className="ma-else">
        <div className="ma-else__text">
          <p className="ma-else__list">
            <span>What else does it do?</span>
            <br />
            <span>It withdraws its own proposal.</span> {items.join(" ")} <a href="#case">See the last-seat case.</a>
          </p>
          <div className="ma-else__badge">
            <span className="ma-badge">
              <MarkIcon width={16} height={16} />
              Release or withdraw
            </span>
          </div>
          <p className="ma-else__desc">
            When an existing lookup already settles the decision, the proposal is withdrawn.{" "}
            <a href={readme("the-product-loop")}>Learn more</a>
          </p>
        </div>
        <div className="ma-else__visual">
          <div className="ma-notes">
            <Ribbons
              className="ma-notes__ribbon"
              tone="red"
              blur={5}
              band={70}
              angle={40}
              mask="radial-gradient(46% 46% at 50% 50%, #000 45%, transparent 100%)"
            />
            <div className="ma-notes__win" aria-hidden="true">
              <div style={{ color: "rgba(255,255,255,.5)" }}>▷ ⧉ +&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Rehearse and approve</div>
              <p className="ma-notes__title">Do not act on the earlier release</p>
              The <u>interline booking lookup</u> already tells the situations apart, so the proposed partner query is
              withdrawn.
              <p className="ma-notes__subtitle">Approvals that no longer count</p>
              <div className="ma-notes__task" data-done="true">Interline lookup added to the inventory</div>
              <div className="ma-notes__task" data-done="true">Checker: enough information</div>
              <div className="ma-notes__task" data-done="true">Earlier release marked superseded</div>
              <div className="ma-notes__task">Service owner approval</div>
              <div className="ma-notes__task">Partner data steward approval</div>
              <div className="ma-notes__task">Holds while {CASE.as5.id} is true</div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

/* 9 — the last-seat case */
const SEEN = [
  ...CASE.visible.map((v) => ({
    id: v.id,
    t: v.label,
    big:
      typeof v.value === "object"
        ? (() => {
            const vals = Object.values(v.value as Record<string, string>);
            return vals.every((x) => x === vals[0]) ? `${vals[0]} ×${vals.length}` : vals.join(" · ");
          })()
        : String(v.value).replace("_", " "),
  })),
  { id: "backup", t: "Hidden from the agent: who holds the Coastline seat", big: "Ines ⇄ Tomas" },
  { id: CASE.interline_lookup.id, t: CASE.interline_lookup.label, big: `${CASE.interline_lookup.freshness_seconds} s` },
  { id: CASE.as5.id, t: "The withdrawal holds only while this is true", big: CASE.as5.id },
];

export function LastSeatCase() {
  return (
    <section id="case" className="ma-community" tabIndex={-1}>
      <Ribbons
        className="ma-community__bg"
        tone="red"
        blur={9}
        band={110}
        angle={-38}
        mask="radial-gradient(50% 40% at 55% 45%, #000 25%, transparent 100%)"
      />
      <div className="ma-heading ma-heading--center" style={{ position: "relative", maxWidth: 486, margin: "0 auto" }}>
        <h2>One seat, two passengers.</h2>
        <p>Only one already holds a confirmed Coastline seat. The agent has no lookup that shows which.</p>
      </div>
      <div className="ma-community__cards">
        {CASE.situations.map((s) => (
          <a key={s.id} href={WORKBENCH} className="ma-cc">
            <div className="ma-cc__top">
              <MarkIcon width={24} height={24} />
              {s.backup_holder === "ines" ? "Ines Moreau" : "Tomas Reyes"} holds it
              <span className="ma-cc__stat">{s.correct_action}</span>
            </div>
            <p>
              {s.label}.
            </p>
            <span className="ma-cc__cta">{s.correct_action_label} →</span>
          </a>
        ))}
      </div>
      <div className="ma-videos">
        <div className="ma-videos__track">
          {[...SEEN, ...SEEN].map((v, i) => (
            <div key={`${v.id}-${i}`} className="ma-video" aria-hidden={i >= SEEN.length || undefined}>
              <div className="ma-video__thumb ma-video__thumb--value">
                <span className="ma-mono">{v.id}</span>
                <b>{v.big}</b>
              </div>
              <div className="ma-video__title">{v.t}</div>
            </div>
          ))}
        </div>
      </div>
      <p className="ma-community__yt">A synthetic case: airline, partner, people and policy are fictional.</p>
      <a href={WORKBENCH} className="ma-community__ytlink">
        <span className="ma-community__ytmark" aria-hidden="true">
          <MarkIcon width={16} height={16} />
        </span>
        Follow this investigation in the workbench →
      </a>
    </section>
  );
}

/* 10 — architecture grid. `--flush` marks a row whose NEXT row attaches with no gap
   (gaps 50/0/50/0/0). */
function TextCell({ title, body, href, span }: { title: string; body: string; href: string; span?: number }) {
  return (
    <a href={href} className="ma-cell ma-cell--text" style={span ? { gridColumn: `span ${span}` } : undefined}>
      <ArrowUpRightIcon className="ma-cell__arrow" />
      <h4>{title}</h4>
      <p>{body}</p>
    </a>
  );
}
function FigCell({ n, w, h, layers, accent, span }: { n: number; w: number; h: number; layers: number; accent: number; span?: number }) {
  return (
    <div className="ma-cell ma-cell--fig" style={span ? { gridColumn: `span ${span}` } : undefined} data-span={span}>
      <span className="ma-cell__fig-label">FIG_0{n}</span>
      <IsoFigure width={w} height={h} layers={layers} accent={accent} />
    </div>
  );
}

export function Architecture() {
  const arch = readme("architecture");
  return (
    <section id="architecture" className="ma-build">
      <div className="ma-build__grid">
        <div className="ma-build__row">
          <div style={{ display: "flex", flexDirection: "column" }}>
            <div className="ma-cell" style={{ minHeight: 271 }}>
              <h3 className="ma-build__title">How a finding is made.</h3>
            </div>
            <a href={arch} className="ma-cell ma-build__intro">
              <p>Nine components, each one a module in the service. Every dependency is a real call path.</p>
              <span className="ma-build__docs">
                Read the architecture <ArrowUpRightIcon />
              </span>
            </a>
          </div>
          <FigCell n={1} w={488} h={385} layers={5} accent={2} span={2} />
        </div>
        <div className="ma-build__row ma-build__row--flush ma-build__row--tall">
          <FigCell n={2} w={362} h={356} layers={2} accent={1} span={2} />
          <TextCell title="Verifier and Z3" body="Each finding is rebuilt as a separate Z3 problem; the workbench shows whether the two agree." href={arch} />
        </div>
        <div className="ma-build__row">
          <FigCell n={3} w={258} h={168} layers={3} accent={0} />
          <TextCell title="Repair search" body="Adds permitted partner queries and reruns the verifier on every subset, cheapest first." href={arch} />
          <FigCell n={4} w={250} h={159} layers={3} accent={2} />
        </div>
        <div className="ma-build__row ma-build__row--flush ma-build__row--mid">
          <TextCell title="Rehearsal and approvals" body="Both owners approve the exact bundle digest; a later change voids their approval." href={arch} />
          <FigCell n={5} w={364} h={329} layers={4} accent={3} span={2} />
        </div>
        <div className="ma-build__row ma-build__row--flush ma-build__row--tall">
          <FigCell n={6} w={362} h={356} layers={3} accent={1} span={2} />
          <TextCell title="Store and replay" body="Artifacts are named by their digest; a bundle replays offline, exit 0 or exit 1." href={arch} />
        </div>
        <div className="ma-build__row ma-build__row--flush">
          <span />
          <a href={readme("reproduce-the-results")} className="ma-build__start">
            Reproduce the results <ArrowUpRightIcon />
          </a>
        </div>
      </div>
    </section>
  );
}

/* 11 — CTA */
export function Cta() {
  return (
    <section className="ma-cta">
      <div className="ma-cta__kbd">
        <Keyboard rows={ctaRows} offsets={ctaOffsets} />
      </div>
      <div className="ma-cta__body">
        <div className="ma-heading ma-heading--center">
          <h2>Could the agent have known?</h2>
          <p>Open the workbench and run the last-seat case.</p>
        </div>
        <div className="ma-hero__cta ma-cta__actions">
          <WorkbenchBlock />
        </div>
      </div>
    </section>
  );
}

/* 12 — footer: six columns of real destinations; the newsletter row holds the limits and a copyable command */
type FLink = [string, string, boolean?];
const FOOTER: { h: string; links: FLink[] }[] = [
  {
    h: "Product loop",
    links: [["Frame the decision", "#loop"], ["Investigate", "#loop"], ["Find the gap", "#loop"], ["Z3 check", "#principles"], ["Compare repairs", "#loop"], ["Rehearse and approve", "#loop"], ["Withdraw", "#withdrawal"], ["Replay", "#replay"]],
  },
  { h: "Components", links: NODES.map((n) => [n.label, "#components"] as FLink) },
  {
    h: "Results",
    links: [["INFORMATION_GAP", "#verdicts"], ["SUFFICIENT", "#verdicts"], ["REPAIR_FOUND", "#verdicts"], ["Unknown", "#verdicts"], ["Withdrawn", "#verdicts"], ["exit 0 / exit 1", "#verdicts"]],
  },
  {
    h: "Replay",
    links: [["replay verify", "#replay"], ["replay repairs", "#replay"], ["replay bundle", "#replay"], ["replay check", "#replay"], ["Fixture evaluation", readme("reproduce-the-results"), true]],
  },
  {
    h: "Modes",
    links: [["Recorded replay", "#modes"], ["Live Gemini", "#modes"], ["Scripted fallback", "#modes"], ["Last-seat case", "#case"], ["Workbench", WORKBENCH]],
  },
  {
    h: "Project",
    links: [["README", README, true], ["Quickstart", readme("quickstart"), true], ["Reproduce the results", readme("reproduce-the-results"), true], ["Where it stops", readme("what-the-result-means-and-where-it-stops"), true], ["Layout", readme("layout"), true], ["Third-party notices", readme("third-party-notices"), true]],
  },
];

export function SiteFooter() {
  return (
    <footer className="ma-footer">
      <Ribbons
        className="ma-footer__glow"
        tone="pink"
        blur={8}
        band={96}
        angle={-45}
        mask="radial-gradient(44% 40% at 50% 50%, #000 30%, transparent 100%)"
      />
      <div className="ma-footer__panel">
        <div className="ma-footer__cols">
          {FOOTER.map((col) => (
            <div key={col.h} className="ma-footer__col">
              <h3>{col.h}</h3>
              <ul>
                {col.links.map(([label, href, ext]) => (
                  <li key={label}>
                    <a href={href}>
                      {label}
                      {ext && <ArrowUpRightIcon />}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <div id="limits" className="ma-footer__news">
          <div>
            <h3>Where a result stops.</h3>
            <p>{LIMITS[0]}</p>
          </div>
          <div className="ma-footer__form">
            <CopyCommand command={REPLAY.verify.replace(".\\.venv\\Scripts\\python", "python")} />
            <small>{LIMITS.slice(1).join(" ")}</small>
          </div>
        </div>
      </div>
    </footer>
  );
}
