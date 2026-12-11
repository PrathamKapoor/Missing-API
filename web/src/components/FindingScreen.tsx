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
        <h2>What the agent can see</h2>
        <p className="lede">No finding yet. The checker runs during the investigation, or you can run it directly on the frozen model.</p>
        <button className="btn" onClick={onVerify} disabled={busy}>Run the checker</button>
      </div>
    );
  }
  const gapCount = f.classes.filter((c) => c.status === 'gap').length;
  return (
    <div>
      <section className="section">
        <h2>What the agent can see</h2>
        <p className="lede">
          Each strip is one situation the reviewers consider possible. Strips in the same bay look identical
          through every lookup the agent is allowed to use. If no single action works for every strip in a bay,
          no agent could get it right every time: the information is missing.
        </p>
        <div className="verdict-banner" data-s={f.verdict}>
          <Status s={f.verdict} />
          <div>
            <p className="big">{f.headline}</p>
            <p className="fine" style={{ marginTop: 8 }}>
              {plural(f.worlds_considered, 'situation')} checked. The agent can tell {plural(f.classes.length, 'group')} apart;
              {' '}{gapCount} of them {gapCount === 1 ? 'has' : 'have'} no action that works throughout. Lookups in scope: {f.scope.map((q) => obsLabel(q, view.inventory, view.candidates)).join('; ')}.
            </p>
            <p className="fine">
              Independent cross-check ({f.cross_check.engine}): {f.cross_check.agrees === true ? 'agrees' : f.cross_check.agrees === false ? 'DISAGREES, so the verdict is held as Unknown' : 'not run'}.
              {f.witnesses.length > 0 && f.witnesses[0].world_ids.length > 0 && ` Smallest example: ${plural(f.witnesses[0].world_ids.length, 'situation')} (${f.witnesses[0].minimality === 'inclusion_minimal' ? 'no smaller subset still conflicts' : 'minimality not verified'}).`}
            </p>
          </div>
        </div>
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
