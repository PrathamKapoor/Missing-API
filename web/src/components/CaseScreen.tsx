import type { AuditView } from '../api';
import { Status, capital } from '../ui';

interface Props {
  view: AuditView;
  onInvestigate: () => void;
  busy: boolean;
  canInvestigate: boolean;
}

function personFrom(label: string): string {
  const m = label.match(/ to (.+)$/);
  return m ? m[1] : label;
}

function initials(name: string): string {
  return name.split(/\s+/).map((p) => p[0]).join('').slice(0, 2).toUpperCase();
}

export function CaseScreen({ view, onInvestigate, busy, canInvestigate }: Props) {
  const c = view.contract;
  const started = view.timeline.some((t) => t.kind.startsWith('tool') || t.kind === 'investigating');
  return (
    <div>
      <div className="case-hero">
        <p className="synthetic-note">Synthetic case. The airline, partner, passengers and policy are fictional.</p>
        <h1 style={{ marginTop: 16 }}>{c.question}</h1>
        <p className="question-meta">Goal set by the owner: {c.objective.charAt(0).toLowerCase() + c.objective.slice(1)}</p>
      </div>

      <section className="section" aria-labelledby="options-h">
        <h2 id="options-h" className="visually-hidden">The possible decisions</h2>
        <div className="passengers">
          {c.actions.map((a) => {
            const who = personFrom(a.label);
            return (
              <div className="pax" key={a.id}>
                <div className="initials" aria-hidden="true">{initials(who)}</div>
                <div>
                  <strong style={{ display: 'block' }}>{who}</strong>
                  <span className="fine">{a.label}</span>
                </div>
              </div>
            );
          })}
        </div>
        <p className="muted">
          The agent made one of these choices and got it wrong. Before anyone builds a new data feed, the audit asks
          a prior question: could anyone have chosen correctly with the information the agent is allowed to see?
        </p>
        <div className="btn-row" style={{ marginTop: 20 }}>
          <button className="btn" onClick={onInvestigate} disabled={busy || !canInvestigate}>
            {started ? 'Continue the investigation' : 'Investigate this decision'}
          </button>
          {!canInvestigate && <span className="fine">Switch the role to investigator to start the agent.</span>}
        </div>
      </section>

      <div className="cols-2 section">
        <section className="panel" aria-labelledby="policy-h">
          <h3 id="policy-h" style={{ marginBottom: 8 }}>The policy the agent must follow</h3>
          <ul className="policy-list">
            {c.policy.map((p) => (
              <li key={p.id}>
                <span className="policy-id">{p.id}</span>
                <span>{p.text}{p.kind === 'fallback' && <span className="fine"> (fallback route)</span>}</span>
              </li>
            ))}
          </ul>
        </section>
        <section className="panel" aria-labelledby="contract-h">
          <h3 id="contract-h" style={{ marginBottom: 12 }}>Decision contract</h3>
          <dl className="kv">
            <dt>Owner</dt><dd>{c.owner}</dd>
            <dt>Deadline</dt><dd>{c.deadline}</dd>
            <dt>Fallback</dt><dd>{c.fallback}</dd>
            <dt>Success rule</dt>
            <dd>{c.success_criteria === 'approved' ? <Status s="ok">Approved by owner</Status> : <Status s="unknown">Ambiguous</Status>}</dd>
            <dt>Revision</dt><dd>{c.contract_id} · {c.revision}</dd>
          </dl>
        </section>
      </div>

      <section className="section" aria-labelledby="assume-h">
        <h3 id="assume-h" style={{ marginBottom: 8 }}>Assumptions the result depends on</h3>
        <div className="panel">
          <ul className="policy-list">
            {c.assumptions.map((a) => (
              <li key={a.id}>
                <span className="policy-id">{a.id}</span>
                <span>
                  {a.text}{' '}
                  <span className="fine">Owner: {capital(a.owner_role.replace('_', ' '))}. </span>
                  {a.status === 'approved' ? <Status s="ok">Approved</Status> : a.status === 'unresolved' ? <Status s="unknown">Needs review</Status> : <Status s="fail">Rejected</Status>}
                </span>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </div>
  );
}
