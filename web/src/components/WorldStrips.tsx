import AnimatedContent from '../vendor/reactbits/AnimatedContent';
import type { AuditView, EvidenceWorld, Finding } from '../api';
import { ObsLines, Status, actionLabel, formatValue, humanKey, obsLabel } from '../ui';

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

const COLS = 'minmax(170px, 1.1fr) minmax(200px, 1.4fr) minmax(170px, 1fr) minmax(170px, 1fr)';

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
        if (!cls.world_ids.length) {
          return (
            <section className="bay" key={cls.class_id} aria-labelledby={`bay-${gi}`}>
              <div className="bay-head">
                <h3 id={`bay-${gi}`}>{cls.status === 'gap' ? `${n ? `${n} situations` : 'Situations'} the agent cannot tell apart` : `${n ? `${n} situations` : 'Situations'} the agent can handle`}</h3>
                <Status s={cls.status} />
              </div>
              <p><span className="muted">Visible to reviewers only:</span> which situations these are and which actions work in each. The agent's tools return:</p>
              <div className="strip" style={{ gridTemplateColumns: '1fr', marginTop: 8 }}>
                <div className="same">
                  {scope.map((q) => (
                    <span key={q} style={{ display: 'block', marginBottom: 4 }}>
                      <span className="cell-label">{obsLabel(q, view.inventory, view.candidates)}</span>
                      <ObsLines value={cls.observation[q]} />
                    </span>
                  ))}
                </div>
              </div>
            </section>
          );
        }
        return (
          <section className="bay" key={cls.class_id} aria-labelledby={`bay-${gi}`}>
            <div className="bay-head">
              <h3 id={`bay-${gi}`}>
                {cls.status === 'gap'
                  ? `${n} situations the agent cannot tell apart`
                  : n === 1 ? 'A situation the agent can recognise' : `${n} situations that look alike, with one action that fits all`}
              </h3>
              <Status s={cls.status} />
              {witness && n > witness.world_ids.length && (
                <span className="fine">The {witness.world_ids.length} marked strips are the smallest example on their own.</span>
              )}
              <span className="fine">
                {cls.status === 'gap'
                  ? 'No single action works in all of them.'
                  : `One action works in all of them: ${actionLabel(cls.common_actions[0], view.contract)}.`}
              </span>
            </div>
            <div className="strip-scroller">
              <div className="strip-header" style={{ gridTemplateColumns: COLS }} aria-hidden="true">
                <div>Situation</div>
                <div>What the agent's tools return (same in every row)</div>
                <div className="hl">≠ The fact that differs (hidden from the agent)</div>
                <div>Actions that work</div>
              </div>
              <AnimatedContent
                key={`${finding.model_digest}-${cls.class_id}-${scope.join(',')}`}
                className="strips"
                trigger="mount"
                stagger={0.22}
                distance={28}
                direction="horizontal"
                duration={0.55}
                ease="power2.out"
                role="list"
              >
                {[...cls.world_ids].sort((a, b) => Number(inWitness.has(b)) - Number(inWitness.has(a))).map((wid, i) => {
                  const w = byId.get(wid);
                  const acts = w?.valid_actions ?? findActions(finding, wid);
                  return (
                    <div className="strip" role="listitem" data-s={cls.status} data-witness={inWitness.has(wid) && n > inWitness.size ? 'true' : undefined} key={wid} style={{ gridTemplateColumns: COLS }}>
                      <div>
                        <span className="cell-label">Situation {firstNumber + i}{inWitness.has(wid) && n > inWitness.size ? ' · smallest example' : ''}</span>
                        <span className="world-name">{w?.label ?? 'Hidden situation'}</span>
                      </div>
                      <div className="same">
                        <dl className="obs-pairs">
                          {scope.map((q) => (
                            <div key={q} className={added.has(q) ? 'is-new' : undefined}>
                              <dt>{label(q)}{added.has(q) && <span className="new-tag">New</span>}</dt>
                              <dd>{formatValue(cls.observation[q])}</dd>
                            </div>
                          ))}
                        </dl>
                      </div>
                      <div className={worlds ? 'differs' : ''}>
                        {worlds ? (
                          diff.length ? diff.map((k) => (
                            <span key={k} style={{ display: 'block' }}>
                              <span className="cell-label">{humanKey(k)}</span>
                              <span className="cell-value">{formatValue(w?.truth[k])}</span>
                            </span>
                          )) : <span className="muted">Nothing differs</span>
                        ) : (
                          <span className="muted">Visible to reviewers only</span>
                        )}
                      </div>
                      <div className="actions-cell">
                        <span className="cell-label">Actions that work</span>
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
          </section>
        );
      })}

      {infeasible.length > 0 && (
        <section className="bay" aria-labelledby="bay-infeasible">
          <div className="bay-head">
            <h3 id="bay-infeasible">Situations where no action works, even with full information</h3>
            <Status s="infeasible" />
          </div>
          <div className="strips" role="list">
            {infeasible.map((x) => {
              const w = byId.get(x.world_id);
              return (
                <div className="strip" role="listitem" data-s="infeasible" key={x.world_id} style={{ gridTemplateColumns: '1fr 2fr' }}>
                  <div><span className="world-name">{w?.label ?? 'Hidden situation'}</span></div>
                  <div>{x.reason} No new data source can fix this one; it needs the fallback route.</div>
                </div>
              );
            })}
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
