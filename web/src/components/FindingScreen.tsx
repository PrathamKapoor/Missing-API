import type { AuditView, EvidenceWorld } from '../api';
import { Status, obsLabel } from '../ui';
import { WorldStrips } from './WorldStrips';
import type { ScopeChange } from './WorldStrips';

interface Props {
  view: AuditView;
  worlds: EvidenceWorld[] | null;
  evidenceError: string | null;
  busy: boolean;
  onVerify: () => void;
  scopeChange?: ScopeChange | null;
}

function plural(n: number, word: string): string {
  return `${n} ${word}${n === 1 ? '' : 's'}`;
}

export function FindingScreen({ view, worlds, evidenceError, busy, onVerify, scopeChange }: Props) {
  const f = view.finding;
  if (!f) {
    return (
      <div className="section">
        <h2>What the agent could see</h2>
        <p className="lede">No finding yet. The checker runs during the investigation, or you can run it directly on the frozen model.</p>
        <button className="btn" onClick={onVerify} disabled={busy}>Run the checker</button>
      </div>
    );
  }
  const gapCount = f.classes.filter((c) => c.status === 'gap').length;
  const disagrees = f.cross_check.agrees === false;
  return (
    <div>
      <section className="section">
        <h2>What the agent could see</h2>
        <p className="lede">
          Situations in one group look the same to the agent. If they need different actions, no agent could choose
          correctly every time.
        </p>
        <div className="verdict-banner" data-s={f.verdict}>
          <Status s={f.verdict} />
          <p className="big">{f.headline}</p>
        </div>
        {disagrees && (
          <p className="notice" data-tone="warn" style={{ marginTop: 12 }}>
            <Status s="unknown">Checks disagree</Status> The independent cross-check disagrees, so the verdict is held as Unknown.
          </p>
        )}
        <details className="disclosure disclosure--inline">
          <summary>How this was checked</summary>
          <div className="disclosure__body">
            <p className="fine">
              {plural(f.worlds_considered, 'situation')} checked. The agent can tell {plural(f.classes.length, 'group')} apart;
              {' '}{gapCount} of them {gapCount === 1 ? 'has' : 'have'} no action that works throughout. Lookups in scope: {f.scope.map((q) => obsLabel(q, view.inventory, view.candidates)).join('; ')}.
            </p>
            <p className="fine">
              Independent cross-check ({f.cross_check.engine}): {f.cross_check.agrees === true ? 'agrees' : disagrees ? 'disagrees' : 'not run'}.
              {f.witnesses.length > 0 && f.witnesses[0].world_ids.length > 0 && ` Smallest example: ${plural(f.witnesses[0].world_ids.length, 'situation')} (${f.witnesses[0].minimality === 'inclusion_minimal' ? 'no smaller subset still conflicts' : 'minimality not verified'}).`}
              {' '}Model <span className="digest">{f.model_digest.slice(0, 12)}</span>.
            </p>
          </div>
        </details>
      </section>

      {f.unknowns.length > 0 && (
        <section className="section">
          <h3 style={{ marginBottom: 8 }}>What is still unknown</h3>
          <div className="panel stack">
            {f.unknowns.map((u, i) => (
              <div key={i}>
                <Status s="unknown">{u.reason.replace(/_/g, ' ')}</Status>
                <p style={{ marginTop: 4 }}>{u.detail}</p>
                {u.clarification_request && <p className="fine">Clarification requested: {u.clarification_request}</p>}
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="section" aria-label="Situations side by side">
        <WorldStrips view={view} finding={f} worlds={worlds} evidenceError={evidenceError} scopeChange={scopeChange ?? null} />
      </section>
    </div>
  );
}
