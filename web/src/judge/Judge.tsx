import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { Logo } from '../brand/Logo';
import { Ribbons } from '../landing/Ribbons';
import { Status, formatValue } from '../ui';
import { WORKBENCH_PATH } from '../route';
import './judge.css';

type LookupState = 'none' | 'current' | 'stale';
type Passenger = 'ines' | 'tomas';

interface Situation {
  id: string; label: string;
  partner_status: Record<Passenger, string>;
  lag_seconds: number | null;
  agent_sees: Record<string, unknown>;
  correct_actions: string[];
  class_status: 'covered' | 'gap' | null;
  class_size: number;
  policy_action: string | null;
}
interface Check {
  state: LookupState; computed: true; fixture: string; synthetic: boolean; question: string;
  passengers: { id: Passenger; name: string; action: string }[];
  actions: Record<string, string>;
  lookups: { id: string; label: string; freshness_seconds: number | null; new: boolean }[];
  interline_lookup: { id: string; label: string; freshness_seconds: number | null; in_scope: boolean; note: string };
  freshness_assumption: { id: string; text: string; status: 'approved' | 'unresolved' | 'rejected' };
  verdict: string; headline: string; worlds_considered: number; elapsed_ms: number;
  cross_check: { engine: string; result: string; agrees: boolean | null };
  witness: string[];
  situations: Situation[];
  repair: { verdict: string; headline: string; minimal: { id: string; label: string; provider: string }[][] };
}
interface Health { routes: { investigator: { mode: string; detail: string } } }

const WORKBENCH = `${WORKBENCH_PATH}#case`;
const STATUS_WORD: Record<string, string> = { confirmed: 'confirmed seat', none: 'no booking', waitlisted: 'waitlisted' };

async function fetchCheck(state: LookupState): Promise<Check> {
  const res = await fetch(`/api/judge/check?lookup=${state}`, { headers: { Accept: 'application/json' } });
  if (!res.ok) throw new Error(`The verifier service answered ${res.status}.`);
  return res.json();
}

/** Who did what: every result on the page carries one of these. */
function Source({ kind, children }: { kind: 'you' | 'computed' | 'recorded'; children?: ReactNode }) {
  const word = { you: 'Your choice', computed: 'Computed now', recorded: 'Recorded run' }[kind];
  return <span className="jw-src" data-kind={kind}>{word}{children ? <span className="jw-src__more">{children}</span> : null}</span>;
}

function Verdict({ c, checkedAt }: { c: Check; checkedAt: string }) {
  const z3 = c.cross_check.agrees === true ? 'Z3 agrees' : c.cross_check.agrees === false ? 'Z3 disagrees' : 'Z3 not run';
  return (
    <div className="verdict-banner jw-verdict" data-s={c.verdict}>
      <Status s={c.verdict} />
      <div>
        <p className="big">{c.headline}</p>
        <p className="fine jw-meta">
          <Source kind="computed" /> verify() on {c.fixture} at {checkedAt} · {z3} · {c.worlds_considered} reviewed situations · {c.elapsed_ms} ms
        </p>
      </div>
    </div>
  );
}

function Facts({ c, situation, highlight }: { c: Check; situation: Situation; highlight?: boolean }) {
  return (
    <dl className="kvlist jw-facts">
      {c.lookups.map((l) => (
        <div key={l.id} className={l.new && highlight ? 'is-new' : undefined}>
          <dt>{l.label}{l.new && highlight && <span className="new-tag">Lookup</span>}</dt>
          <dd>{formatValue(situation.agent_sees[l.id])}</dd>
        </div>
      ))}
    </dl>
  );
}

function PartnerTruth({ s, names }: { s: Situation; names: Record<Passenger, string> }) {
  return (
    <p className="jw-truth">
      <span className="jw-truth__k">Hidden from the agent · Coastline Air</span>
      {(['ines', 'tomas'] as Passenger[]).map((p) => (
        <span key={p}><b>{names[p].split(' ')[0]}</b> {STATUS_WORD[s.partner_status[p]] ?? s.partner_status[p]}</span>
      ))}
      {s.lag_seconds != null && <span className="jw-lag">The interline view is {s.lag_seconds} s behind</span>}
    </p>
  );
}

function Pair({ c, choice, names }: { c: Check; choice: Passenger | null; names: Record<Passenger, string> }) {
  const pair = c.witness.map((id) => c.situations.find((s) => s.id === id)!).filter(Boolean);
  const chosen = choice ? `seat_${choice}` : null;
  return (
    <div className="jw-pair">
      {pair.map((s, i) => {
        const works = chosen ? s.correct_actions.includes(chosen) : null;
        return (
          <article key={s.id} className="panel jw-world">
            <p className="kicker">Situation {String.fromCharCode(65 + i)}</p>
            <h3>{s.label}</h3>
            <PartnerTruth s={s} names={names} />
            <p className="slist-caption">What the agent's tools return</p>
            <Facts c={c} situation={s} highlight={c.interline_lookup.in_scope} />
            <p className="jw-correct">
              <span className="jw-correct__k">Correct action</span>
              {s.correct_actions.map((a) => c.actions[a]).join(' or ')}
            </p>
            {works !== null && (
              <p className="jw-yours" data-ok={works}>
                <Status s={works ? 'ok' : 'fail'}>{works ? 'Your choice works here' : 'Your choice fails here'}</Status>
              </p>
            )}
          </article>
        );
      })}
    </div>
  );
}

function useHeadingFocus(active: boolean) {
  const ref = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (!active || !ref.current) return;
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    ref.current.focus({ preventScroll: true });
    ref.current.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
  }, [active]);
  return ref;
}

export default function Judge() {
  const [checks, setChecks] = useState<Partial<Record<LookupState, { c: Check; at: string }>>>({});
  const [busy, setBusy] = useState<LookupState | null>('none');
  const [error, setError] = useState<string | null>(null);
  const [choice, setChoice] = useState<Passenger | null>(null);
  const [health, setHealth] = useState<Health | null>(null);

  // Fetches one check and records when it was computed. Callers set `busy` first.
  const settle = useCallback((state: LookupState) => fetchCheck(state)
    .then((c) => setChecks((prev) => ({ ...prev, [state]: { c, at: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) } })))
    .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)))
    .finally(() => setBusy(null)), []);

  const run = (state: LookupState) => { setBusy(state); setError(null); void settle(state); };

  useEffect(() => {
    void settle('none');
    fetch('/api/health').then((r) => (r.ok ? r.json() : null)).then(setHealth).catch(() => setHealth(null));
  }, [settle]);

  const base = checks.none?.c;
  const current = checks.current;
  const stale = checks.stale;
  const names = Object.fromEntries((base?.passengers ?? []).map((p) => [p.id, p.name])) as Record<Passenger, string>;
  const revealRef = useHeadingFocus(!!choice);
  const currentRef = useHeadingFocus(!!current);
  const staleRef = useHeadingFocus(!!stale);

  const startOver = () => {
    setChoice(null);
    setChecks((prev) => ({ none: prev.none }));
    window.scrollTo({ top: 0 });
  };

  const proposal = base?.repair.minimal[0] ?? [];
  const staleProposal = stale?.c.repair.minimal[0] ?? [];
  const fresh = current?.c.interline_lookup.freshness_seconds;
  const investigator = health?.routes.investigator;

  return (
    <div className="ma-root wb jw">
      <a className="skip-link" href="#main">Skip to the walkthrough</a>
      <header className="ma-nav wb-nav">
        <div className="ma-nav__bar wb-bar">
          <Ribbons className="wb-bar__ribbon" tone="red" blur={7} band={46} angle={118}
            mask="linear-gradient(90deg, transparent 52%, #000 78%, #000 92%, transparent)" />
          <Logo className="brand" />
          <div className="wb-bar__place"><span className="kicker">Judge walkthrough</span></div>
          <div className="wb-bar__right">
            <a className="btn secondary small" href={WORKBENCH}>Open the full workbench <span className="arrow" aria-hidden="true">→</span></a>
          </div>
        </div>
      </header>

      <main id="main" className="jw-main" tabIndex={-1}>
        <section className="jw-step" aria-labelledby="jw-q">
          <span className="synthetic-note">Synthetic case{base ? ` · ${base.fixture}` : ''}</span>
          <h1 id="jw-q">{base?.question ?? 'Two disrupted passengers need the last seat on NV 417. Who should get it?'}</h1>
          <p className="lede">An agent has to decide. Below is everything its tools return about the two passengers. Who would you give the seat to?</p>

          {error && !base && (
            <div className="notice" data-tone="error" role="alert">
              {error} The walkthrough needs the audit service. <a href={WORKBENCH}>Try the workbench</a> or start the service with the README command.
            </div>
          )}
          {!base && !error && <p className="loading" role="status">Asking the verifier…</p>}

          {base && (
            <div className="panel jw-agent">
              <p className="slist-caption">What the agent's tools return</p>
              <Facts c={base} situation={base.situations[0]} />
              <div className="btn-row jw-choose" role="group" aria-label="Who gets the last seat?">
                {base.passengers.map((p) => (
                  <button key={p.id} className={`btn${choice && choice !== p.id ? ' secondary' : ''}`} aria-pressed={choice === p.id}
                    onClick={() => setChoice(p.id)}>
                    Give it to {p.name}
                  </button>
                ))}
                {choice && <Source kind="you">: {names[choice]}</Source>}
              </div>
            <p className="jw-legend jw-legend--after fine">
              <Source kind="you" /> your clicks.
              <Source kind="computed" /> this page asked the real verifier just now.
              {investigator && <><Source kind="recorded" /> the workbench's investigator: {investigator.detail}</>}
            </p>
            </div>
          )}
        </section>

        {base && choice && (
          <section className="jw-step" aria-labelledby="jw-reveal">
            <span className="jw-n" aria-hidden="true">1</span>
            <h2 id="jw-reveal" ref={revealRef} tabIndex={-1}>Two situations, the same answers, opposite correct actions</h2>
            <p className="fine"><Source kind="you" /> you gave the seat to <b>{names[choice]}</b>.</p>
            <p className="lede">The tools return exactly the same values in both. The fact that decides who should fly is at the partner airline, and the agent cannot see it.</p>
            <Verdict c={base} checkedAt={checks.none!.at} />
            <Pair c={base} choice={choice} names={names} />
            <p className="fine jw-proof">
              Minimal proof: these {base.witness.length} situations. The verifier reviewed {base.worlds_considered}; the agent's tools return the same values in all {base.worlds_considered}, and no single action is correct in every one.
            </p>
            {proposal.length > 0 && (
              <div className="notice jw-proposal">
                <p><Source kind="computed" /> <strong>The repair search proposes a change request.</strong> The cheapest permitted fix is a new query for {proposal[0].provider}: “{proposal.map((q) => q.label).join('” and “')}”</p>
              </div>
            )}
            <div className="jw-act">
              <div>
                <strong>But Northvale already has a lookup for this.</strong>
                <span className="muted"> {base.interline_lookup.label}. {base.interline_lookup.note}</span>
              </div>
              <button className="btn" onClick={() => run('current')} disabled={!!busy || !!current}>
                {busy === 'current' ? 'Checking…' : current ? 'Lookup added' : 'Add the existing lookup'}
              </button>
            </div>
          </section>
        )}

        {current && base && (
          <section className="jw-step" aria-labelledby="jw-current">
            <span className="jw-n" aria-hidden="true">2</span>
            <h2 id="jw-current" ref={currentRef} tabIndex={-1}>With the existing lookup, every situation has one right answer</h2>
            <p className="fine"><Source kind="you" /> you added <b>{current.c.interline_lookup.label}</b> to the agent's tools.</p>
            <Verdict c={current.c} checkedAt={current.at} />
            <div className="panel jw-table-wrap">
              <table className="jw-table">
                <caption className="visually-hidden">What the lookup shows in each reviewed situation and the action it leads to</caption>
                <thead><tr><th scope="col">Situation</th><th scope="col">The lookup shows</th><th scope="col">Action it leads to</th><th scope="col">Correct?</th></tr></thead>
                <tbody>
                  {current.c.situations.map((s) => {
                    const ok = s.policy_action ? s.correct_actions.includes(s.policy_action) : false;
                    return (
                      <tr key={s.id}>
                        <th scope="row">{s.label}</th>
                        <td>{formatValue(s.agent_sees[current.c.interline_lookup.id])}</td>
                        <td>{s.policy_action ? current.c.actions[s.policy_action] : 'None'}</td>
                        <td><Status s={ok ? 'ok' : 'fail'}>{ok ? 'Correct' : 'Wrong'}</Status></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="withdrawn jw-withdrawn" role="status">
              <p className="jw-meta"><Status s={current.c.repair.verdict} /> <Source kind="computed" /> search_repairs() at {current.at}</p>
              <h3>The change request is withdrawn</h3>
              <p>{current.c.repair.headline} The proposed query{proposal.length ? ` to ${proposal[0].provider}` : ''} is not needed: the agent only needs the lookup Northvale already licenses.</p>
              <div className="jw-assume">
                <span className="kicker">This holds only if the lookup is current</span>
                <span className="fine"> Reviewed assumption, recorded in the case file, not computed.</span>
                <p>
                  Assumption {current.c.freshness_assumption.id} ({current.c.freshness_assumption.status}): “{current.c.freshness_assumption.text}”
                  {fresh != null && <> The lookup's answers may be up to {fresh} seconds old, and an answer inside that limit can still miss a recent change.</>}
                </p>
              </div>
            </div>
            <div className="jw-act">
              <div><strong>What if the interline view lags behind the partner?</strong><span className="muted"> Check the same decision with a stale lookup.</span></div>
              <button className="btn" onClick={() => run('stale')} disabled={!!busy || !!stale}>
                {busy === 'stale' ? 'Checking…' : stale ? 'Stale lookup tested' : 'Test a stale lookup'}
              </button>
            </div>
          </section>
        )}

        {stale && current && (
          <section className="jw-step" aria-labelledby="jw-stale">
            <span className="jw-n" aria-hidden="true">3</span>
            <h2 id="jw-stale" ref={staleRef} tabIndex={-1}>When the lookup is stale, the gap comes back</h2>
            <p className="fine"><Source kind="you" /> you tested the lagging variant ({stale.c.fixture}), in which {stale.c.freshness_assumption.id} is {stale.c.freshness_assumption.status}.</p>
            <Verdict c={stale.c} checkedAt={stale.at} />
            <Pair c={stale.c} choice={choice} names={names} />
            <div className="notice" data-tone="warn">
              <p className="jw-meta"><Source kind="computed" /> verify() and search_repairs() at {stale.at}</p>
              <p>
                <strong>The withdrawal no longer holds.</strong> The lookup shows the same values in both situations, but one of them is out of date.
                {staleProposal.length > 0 && <> The repair search asks {staleProposal[0].provider} again: “{staleProposal.map((q) => q.label).join('” and “')}”</>}
              </p>
              <p className="fine">So the result and its freshness assumption travel together. Before acting on the withdrawal, the owner confirms the interline view is current.</p>
            </div>
          </section>
        )}

        <section className="jw-end panel" aria-labelledby="jw-end">
          <h2 id="jw-end">See the whole audit</h2>
          <p className="muted">The workbench runs this case end to end: the investigator's tool calls, the partner's answer, a rehearsal, two human approvals, the release, the withdrawal and the report.</p>
          <div className="btn-row">
            <a className="btn" href={WORKBENCH}>Open the full workbench <span className="arrow" aria-hidden="true">→</span></a>
            {choice && <button className="btn secondary" onClick={startOver}>Start the walkthrough again</button>}
          </div>
        </section>
      </main>
    </div>
  );
}
