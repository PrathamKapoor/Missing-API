import AnimatedContent from '../vendor/reactbits/AnimatedContent';
import type { AuditView, EvidenceWorld, Finding } from '../api';
import { Status, actionLabel, formatValue, humanKey, obsLabel } from '../ui';

interface Props {
  view: AuditView;
  finding: Finding;
  worlds: EvidenceWorld[] | null; // null: the current role may not see restricted facts
  evidenceError?: string | null;
  scopeChange?: ScopeChange | null;
}

/** Lookups the finding gained or lost since the previous check of the same audit. */
export interface ScopeChange { added: string[]; removed: string[] }

function EvidenceChange({ change, label }: { change: ScopeChange; label: (id: string) => string }) {
  const names = (ids: string[]) => ids.map(label).join(', ');
  return (
    <AnimatedContent trigger="mount" distance={12} duration={0.45} ease="power2.out" className="evidence-change" role="status">
      <span className="kicker">Evidence changed</span>
      <span>
        {change.added.length > 0 && <>Added to the agent's inventory: <strong>{names(change.added)}</strong>. </>}
        {change.removed.length > 0 && <>Removed from the agent's inventory: <strong>{names(change.removed)}</strong>. </>}
        Every situation below was checked again{change.added.length > 0 ? '; the new lookup is marked in each row' : ''}.
      </span>
    </AnimatedContent>
  );
}

const COLS = 'minmax(0, 1.2fr) minmax(0, 1fr) minmax(0, 1fr)';

/** Truth keys whose values differ between the worlds of one class. Object values are left to the details view. */
function differingKeys(ws: EvidenceWorld[]): string[] {
  if (ws.length < 2) return Object.keys(ws[0]?.truth ?? {}).filter((k) => typeof ws[0].truth[k] !== 'object');
  const keys = new Set(ws.flatMap((w) => Object.keys(w.truth)));
  return [...keys].filter((k) => {
    const vals = ws.map((w) => JSON.stringify(w.truth[k]));
    return typeof ws[0].truth[k] !== 'object' && new Set(vals).size > 1;
  });
}

export function WorldStrips({ view, finding, worlds, evidenceError, scopeChange }: Props) {
  const byId = new Map((worlds ?? []).map((w) => [w.id, w]));
  const scope = finding.scope;
  const groups = finding.classes.map((c) => ({ kind: c.status, cls: c }));
  const infeasible = finding.infeasible;

  const added = new Set(scopeChange?.added ?? []);
  const label = (q: string) => obsLabel(q, view.inventory, view.candidates);
  const changed = scopeChange && (scopeChange.added.length > 0 || scopeChange.removed.length > 0);

  // The airline facts the agent sees. They are identical for every situation in a group, so they are listed once.
  const SharedFacts = ({ obs, n }: { obs: Record<string, unknown>; n: number }) => (
    <div className="shared">
      <p className="slist-caption">{n > 1 ? `What the agent's tools return, the same in all ${n}` : "What the agent's tools return"}</p>
      <dl className="kvlist">
        {scope.map((q) => (
          <div key={q} className={added.has(q) ? 'is-new' : undefined}>
            <dt>{label(q)}{added.has(q) && <span className="new-tag">New</span>}</dt>
            <dd>{formatValue(obs[q])}</dd>
          </div>
        ))}
      </dl>
    </div>
  );

  return (
    <div>
      {changed && <EvidenceChange change={scopeChange} label={label} />}
      {groups.map(({ cls }, gi) => {
        // Situations are numbered across every group, so each one keeps a distinct number.
        const firstNumber = groups.slice(0, gi).reduce((n, g) => n + g.cls.world_ids.length, 0) + 1;
        const ws = cls.world_ids.map((id) => byId.get(id)).filter(Boolean) as EvidenceWorld[];
        const diff = worlds ? differingKeys(ws) : [];
        const n = cls.world_ids.length || cls.world_count || 0;
        const witness = finding.witnesses.find((w) => w.world_ids.length && w.world_ids.every((id) => cls.world_ids.includes(id)));
        const inWitness = new Set(witness?.world_ids ?? []);
        const title = cls.status === 'gap'
          ? `${n ? `${n} situations` : 'Situations'} the agent cannot tell apart`
          : n === 1 ? 'A situation the agent can recognise' : `${n ? `${n} situations` : 'Situations'} with one action that fits all`;
        const note = cls.status === 'gap'
          ? 'They need different actions, so no single choice is right in all of them.'
          : cls.common_actions[0] ? `${actionLabel(cls.common_actions[0], view.contract)} works in all of them.` : null;
        if (!cls.world_ids.length) {
          return (
            <section className="group" key={cls.class_id} aria-labelledby={`bay-${gi}`}>
              <div className="group-head"><h3 id={`bay-${gi}`}>{title}</h3><Status s={cls.status} /></div>
              <SharedFacts obs={cls.observation as Record<string, unknown>} n={n} />
              <p className="restricted">Visible to reviewers only: which situations these are, and which actions work in each.</p>
            </section>
          );
        }
        return (
          <section className="group" key={cls.class_id} aria-labelledby={`bay-${gi}`}>
            <div className="group-head">
              <h3 id={`bay-${gi}`}>{title}</h3>
              <Status s={cls.status} />
            </div>
            {note && <p className="group-note">{note}</p>}
            <SharedFacts obs={cls.observation as Record<string, unknown>} n={n} />
            <div className="slist">
              <div className="slist__head" style={{ gridTemplateColumns: COLS }} aria-hidden="true">
                <div>Situation</div>
                <div className="hl">Hidden from the agent</div>
                <div>Action that works</div>
              </div>
              <AnimatedContent
                key={`${finding.model_digest}-${cls.class_id}-${scope.join(',')}`}
                className="strips"
                trigger="mount"
                stagger={0.12}
                distance={12}
                duration={0.4}
                ease="power2.out"
                role="list"
              >
                {[...cls.world_ids].sort((a, b) => Number(inWitness.has(b)) - Number(inWitness.has(a))).map((wid, i) => {
                  const w = byId.get(wid);
                  const acts = w?.valid_actions ?? findActions(finding, wid);
                  const marked = inWitness.has(wid) && n > inWitness.size;
                  return (
                    <div className="strip" role="listitem" data-s={cls.status} data-witness={marked ? 'true' : undefined} key={wid} style={{ gridTemplateColumns: COLS }}>
                      <div>
                        <span className="cell-label">Situation {firstNumber + i}{marked ? ' · smallest example' : ''}</span>
                        <span className="world-name">{w?.label ?? 'Hidden situation'}</span>
                      </div>
                      <div className={worlds ? 'differs' : ''}>
                        <span className="cell-label cell-label--mobile">Hidden from the agent</span>
                        {worlds ? (
                          diff.length ? diff.map((k) => (
                            <span key={k} className="fact">
                              <span className="fact__key">{humanKey(k)}</span>
                              <span className="cell-value">{formatValue(w?.truth[k])}</span>
                            </span>
                          )) : <span className="muted">Nothing differs</span>
                        ) : (
                          <span className="muted">Visible to reviewers only</span>
                        )}
                      </div>
                      <div className="actions-cell">
                        <span className="cell-label cell-label--mobile">Action that works</span>
                        {acts === null ? (
                          <span className="muted">Visible to reviewers only</span>
                        ) : acts.length ? (
                          <ul>{acts.map((a) => <li key={a}>{actionLabel(a, view.contract)}</li>)}</ul>
                        ) : (
                          <span className="none">None</span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </AnimatedContent>
            </div>
            {witness && n > witness.world_ids.length && (
              <p className="fine group-foot">The {witness.world_ids.length} marked situations already conflict on their own.</p>
            )}
          </section>
        );
      })}

      {infeasible.length > 0 && (
        <section className="group" aria-labelledby="bay-infeasible">
          <div className="group-head">
            <h3 id="bay-infeasible">Situations where no action works, even with full information</h3>
            <Status s="infeasible" />
          </div>
          <div className="slist">
            <div className="strips" role="list">
              {infeasible.map((x) => {
                const w = byId.get(x.world_id);
                return (
                  <div className="strip" role="listitem" data-s="infeasible" key={x.world_id} style={{ gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 2fr)' }}>
                    <div><span className="world-name">{w?.label ?? 'Hidden situation'}</span></div>
                    <div>{x.reason} No new data source can fix this one; it needs the fallback route.</div>
                  </div>
                );
              })}
            </div>
          </div>
        </section>
      )}

      {!worlds && (
        <p className="restricted" style={{ marginTop: 16 }}>
          {evidenceError ?? 'The facts that differ between situations are restricted evidence.'} Switch the role to
          service owner, partner steward or QA to open the reviewer evidence view.
        </p>
      )}
    </div>
  );
}

function findActions(finding: Finding, wid: string): string[] | null {
  for (const w of finding.witnesses) {
    if (w.valid_actions[wid]) return w.valid_actions[wid];
  }
  return null;
}
