import type { AuditView } from '../api';
import { Status, capital } from '../ui';

export interface CaseAction { label: string; onClick: () => void; disabled: boolean; note?: string }

interface Props {
  view: AuditView;
  action: CaseAction | null;
}

function personFrom(label: string): string {
  const m = label.match(/ to (.+)$/);
  return m ? m[1] : label;
}

/** The screen's lines come from the fixture: flight from the contract title, time from its deadline. */
function caseLines(view: AuditView) {
  const c = view.contract;
  const flight = c.title.match(/\b[A-Z]{2}\s?\d{2,4}\b/)?.[0] ?? null;
  const time = (c.deadline.match(/\b\d{1,2}:\d{2}\b/) ?? c.objective.match(/\b\d{1,2}:\d{2}\b/))?.[0] ?? null;
  const people = c.actions.map((a) => personFrom(a.label));
  const question = c.title ? `Who gets the ${c.title.charAt(0).toLowerCase()}${c.title.slice(1)}?` : c.question;
  const constraint = time
    ? `${people.length === 2 ? 'Both passengers need' : 'Every passenger needs'} a flight departing before ${time}.`
    : c.objective;
  return { flight, people, question, constraint };
}

export function CaseScreen({ view, action }: Props) {
  const c = view.contract;
  const { flight, people, question, constraint } = caseLines(view);
  const pending = c.assumptions.filter((a) => a.status !== 'approved');
  const contractOpen = c.success_criteria !== 'approved';

  return (
    <div className="case">
      <div className="wb-intro">
        <p className="wb-intro__name">Decision workbench</p>
        <p className="wb-intro__text">
          See what an AI agent knew when it made a decision. If a crucial fact was missing, the workbench tests which
          permitted lookup would have helped.
        </p>
      </div>
      <p className="eyebrow">{[flight, view.synthetic ? 'Fictional case' : null].filter(Boolean).join(' · ')}</p>
      <h1>{question}</h1>
      <p className="case-constraint">{constraint}</p>

      <dl className="case-facts">
        <div>
          <dt>Passengers</dt>
          <dd>{people.join(' · ')}</dd>
        </div>
      </dl>

      {contractOpen && (
        <p className="notice" data-tone="warn">
          <Status s="unknown">Blocked</Status> The owner has not approved what counts as success, so no verdict can be final.
        </p>
      )}

      {action && (
        <div className="case-action">
          <button className="btn primary" onClick={action.onClick} disabled={action.disabled}>
            {action.label}<span aria-hidden="true" className="arrow">→</span>
          </button>
          {action.note && <span className="fine">{action.note}</span>}
        </div>
      )}

      <div className="disclosures">
        <details className="disclosure">
          <summary>Rebooking rules</summary>
          <div className="disclosure__body">
            <ul className="rule-list">
              {c.policy.map((p) => (
                <li key={p.id}>
                  <span className="policy-id">{p.id}</span>
                  <span>{p.text}{p.kind === 'fallback' && <span className="fine"> Fallback route.</span>}</span>
                </li>
              ))}
            </ul>
          </div>
        </details>
        <details className="disclosure">
          <summary>
            Decision details
            {pending.length > 0 && <span className="disclosure__flag">{pending.length} assumption{pending.length === 1 ? '' : 's'} awaiting review</span>}
          </summary>
          <div className="disclosure__body">
            <dl className="kv">
              <dt>Goal</dt><dd>{c.objective}</dd>
              <dt>Owner</dt><dd>{c.owner}</dd>
              <dt>Deadline</dt><dd>{c.deadline}</dd>
              <dt>Fallback</dt><dd>{c.fallback}</dd>
              <dt>Success rule</dt>
              <dd>{c.success_criteria === 'approved' ? 'Approved by the owner' : 'Not yet approved'}</dd>
              <dt>Contract</dt><dd className="digest">{c.contract_id} · revision {c.revision}</dd>
            </dl>
            <h4 className="disclosure__sub">Assumptions the result depends on</h4>
            <ul className="rule-list">
              {c.assumptions.map((a) => (
                <li key={a.id}>
                  <span className="policy-id">{a.id}</span>
                  <span>
                    {a.text}{' '}
                    <span className="fine">Owner: {capital(a.owner_role.replace('_', ' '))}.</span>{' '}
                    {a.status === 'approved' ? <Status s="ok">Approved</Status> : a.status === 'unresolved' ? <Status s="unknown">Needs review</Status> : <Status s="fail">Rejected</Status>}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </details>
      </div>
    </div>
  );
}
