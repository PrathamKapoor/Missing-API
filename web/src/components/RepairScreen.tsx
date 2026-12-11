import type { AuditView, Role } from '../api';
import { Status } from '../ui';
import { cheapestHeading, repairOutcome } from '../repairOutcome';

interface Props {
  view: AuditView;
  role: Role;
  busy: boolean;
  onReveal: (observationId: string, inInventory: boolean) => void;
  onRepairs: () => void;
  onRehearse: (ids: string[]) => void;
}

const REJECTION_TEXT: Record<string, string> = {
  forbidden: 'Not allowed by the data owner',
  source_unavailable: 'Source not available',
  encodes_answer: 'Returns the decision itself',
  derivable_from_existing: 'Already derivable from existing lookups',
  over_budget: 'Outside the search budget',
};

export function RepairScreen({ view, role, busy, onReveal, onRepairs, onRehearse }: Props) {
  const r = view.repair;
  const hidden = view.inventory.filter((o) => !o.in_inventory);
  const usable = view.inventory.filter((o) => o.in_inventory);
  const withdrawn = view.proposal.status === 'withdrawn' || r?.verdict === 'NOT_NEEDED';
  const minimalKeys = new Set((r?.minimal ?? []).map((m) => m.candidates.join('+')));
  const sufficientSingles = new Set((r?.sufficient_found ?? []).filter((s) => s.candidates.length === 1).map((s) => s.candidates[0]));
  const ownerAction = role === 'service_owner';
  // The existing lookups that now settle the decision: licensed ones added to the inventory and used by the finding.
  const settledBy = view.inventory.filter((o) => o.in_inventory && o.note && view.finding?.scope.includes(o.id));
  const heading = r ? cheapestHeading(r) : null;

  return (
    <div>
      <section className="section">
        <h2>Repairs compared</h2>
        <p className="lede">
          Existing tools come first. A new partner query is only worth proposing if nothing the airline already
          has, or may already use, settles the decision.
        </p>

        {withdrawn && (
          <div className="withdrawn" role="status" style={{ marginBottom: 24 }}>
            <Status s="NOT_NEEDED" />
            <h3 style={{ margin: '8px 0' }}>Proposal withdrawn: an existing lookup settles the decision</h3>
            <p>{view.proposal.reason || r?.headline}</p>
            {settledBy.length > 0 && view.finding && (
              <div className="verdict-change">
                <span>Settled by {settledBy.map((o) => o.label).join(', ')}.</span>
                <span>Verdict with it: <Status s={view.finding.verdict} /></span>
              </div>
            )}
            {settledBy.map((o) => o.freshness_seconds != null && (
              <p key={o.id} style={{ marginTop: 8 }}>
                Its partner status must be current: the lookup is trusted only while it is at most {o.freshness_seconds} seconds behind Coastline.
              </p>
            ))}
            <p style={{ marginTop: 8 }}>
              <strong>This holds only while these approved assumptions hold:</strong>
            </p>
            <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
              {view.contract.assumptions.filter((a) => a.status === 'approved').map((a) => (
                <li key={a.id}><span className="policy-id">{a.id}</span> {a.text}</li>
              ))}
            </ul>
            {view.fixture_id.startsWith('airline') && <p className="fine" style={{ marginTop: 8 }}>
              If the airline's view of partner bookings can lag behind the partner, the lookup alone no longer settles it.
              The fixture airline-interline-lag shows that case.
            </p>}
          </div>
        )}

        <div className={`option-card ${withdrawn ? 'first' : ''}`}>
          <div>
            <h3>Option 1: the airline's existing tools</h3>
            <p className="fine" style={{ margin: '4px 0 8px' }}>{usable.length} lookups in the agent's inventory.</p>
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              {usable.map((o) => <li key={o.id}>{o.label}{o.usable === false && <span className="fine"> (unusable: {o.unusable_reason})</span>}</li>)}
            </ul>
            {hidden.map((o) => (
              <div key={o.id} className="notice" data-tone="info" style={{ marginTop: 12 }}>
                <strong>Licensed but not in the agent's inventory: {o.label}.</strong>
                {o.note && <p className="fine">{o.note}</p>}
                <div className="btn-row" style={{ marginTop: 8 }}>
                  <button className="btn small" disabled={busy || !ownerAction} onClick={() => onReveal(o.id, true)}>
                    Add it to the agent's inventory
                  </button>
                  {!ownerAction && <span className="fine">Service owner action.</span>}
                </div>
              </div>
            ))}
          </div>
          <div>{r ? <Status s={r.base_verdict} /> : view.finding ? <Status s={view.finding.verdict} /> : null}</div>
        </div>

        {!withdrawn && (
          <div className="option-card" style={{ marginTop: 12 }}>
            <div>
              <h3>Option 2: a new query to Coastline Air</h3>
              <p className="fine" style={{ marginTop: 4 }}>Only candidates from the authorized catalog are compared. Permission is checked before cost.</p>
            </div>
            <div>{r && <Status s={r.verdict} />}</div>
          </div>
        )}
      </section>

      {withdrawn ? null : !r ? (
        <section className="section">
          <button className="btn" onClick={onRepairs} disabled={busy}>Compare the permitted repairs</button>
        </section>
      ) : (
        <>
          <section className="section">
            <div className="verdict-banner" data-s={r.verdict}>
              <Status s={r.verdict} />
              <div>
                <p className="big">{r.headline}</p>
                <p className="fine" style={{ marginTop: 8 }}>
                  Searched {r.search.subsets_evaluated} of {r.search.subsets_total} combinations of {r.search.eligible_candidates} permitted candidates
                  {r.search.complete ? ' (complete search)' : ' (search stopped at the budget)'}.
                  {' '}Cheapest status: {r.optimality === 'verified' ? 'verified among the authorized candidates tested' : r.optimality === 'unresolved' ? 'unresolved' : 'not applicable'}.
                  {!r.catalog_complete && ' The catalog is marked incomplete, so a cheaper query outside it may exist.'}
                </p>
              </div>
            </div>
          </section>

          {r.minimal.length > 0 && (
            <section className="section">
              <h3 style={{ marginBottom: 8 }}>{heading?.title}</h3>
              {heading?.caveat && <p className="fine" style={{ marginBottom: 8 }}>{heading.caveat}</p>}
              <div className="stack">
                {r.minimal.map((m) => {
                  const out = repairOutcome(view, r, m);
                  return (
                  <div className="option-card first" key={m.candidates.join('+')}>
                    <div>
                      <strong>{m.candidates.map((id) => view.candidates.find((c) => c.id === id)?.label ?? id).join(' + ')}</strong>
                      <p className="fine">Cost {m.cost} units (owner-declared, fictional). {m.candidates.length > 1 ? 'Needed together; neither works alone.' : ''}</p>
                      {out.kind === 'verified' ? (
                        <div className="verdict-change" aria-label="Verdict change with this repair">
                          <span>Changes the verdict:</span>
                          <Status s={out.before} /><span className="arrow" aria-hidden="true">→</span><Status s={out.after} />
                          <span>{out.note}</span>
                        </div>
                      ) : (
                        <div className="verdict-change"><Status s="neutral">Awaiting verification</Status><span>{out.reason}</span></div>
                      )}
                    </div>
                    <button className="btn small" disabled={busy} onClick={() => onRehearse(m.candidates)}>Rehearse this repair</button>
                  </div>
                  );
                })}
              </div>
            </section>
          )}

          <section className="section">
            <h3 style={{ marginBottom: 8 }}>Every candidate and why it was kept or rejected</h3>
            <p className="scroll-cue" aria-hidden="true">Scroll the table sideways for every column →</p>
            <div className="table-wrap panel" style={{ padding: 0 }} tabIndex={0} role="region" aria-label="Candidate queries">
              <table className="data">
                <thead><tr><th>Candidate query</th><th>Cost</th><th>Fields shared</th><th>Decision</th><th>Alone</th><th></th></tr></thead>
                <tbody>
                  {view.candidates.map((c) => {
                    const e = r.eligibility.find((x) => x.candidate_id === c.id);
                    const best = [...minimalKeys].some((k) => k.split('+').includes(c.id));
                    return (
                      <tr key={c.id} data-best={best}>
                        <td><strong>{c.label}</strong><br /><span className="fine">{c.derivation}</span></td>
                        <td className="num">{c.cost.scalar ?? '—'}</td>
                        <td className="num">{c.cost.fields_disclosed}</td>
                        <td>
                          {e?.eligible ? <Status s="ok">Permitted</Status> : <Status s="fail">{REJECTION_TEXT[e?.rejection ?? ''] ?? 'Rejected'}</Status>}
                          <br /><span className="fine">{e?.reason || c.permission_reason}</span>
                        </td>
                        <td>{e?.eligible ? (sufficientSingles.has(c.id) ? <Status s="covered">Sufficient</Status> : <Status s="gap">Not enough</Status>) : <span className="fine">Not tested</span>}</td>
                        <td>{e?.eligible && <button className="btn secondary small" disabled={busy} onClick={() => onRehearse([c.id])}>Rehearse</button>}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {r.forbidden_would_suffice.length > 0 && (
              <p className="fine" style={{ marginTop: 8 }}>
                For the record: {r.forbidden_would_suffice.map((s) => s.map((id) => view.candidates.find((c) => c.id === id)?.label ?? id).join(' + ')).join('; ')} would also settle it, but cannot be selected.
              </p>
            )}
          </section>
        </>
      )}

      {withdrawn && hidden.length === 0 && (
        <section className="section">
          <p className="fine">To replay the opposite outcome, the service owner can take the lookup back out of the inventory.</p>
          <button className="btn secondary small" disabled={busy || !ownerAction}
            onClick={() => { const o = view.inventory.find((x) => x.id.includes('interline')) ?? view.inventory[view.inventory.length - 1]; onReveal(o.id, false); }}>
            Remove the lookup again
          </button>
        </section>
      )}
    </div>
  );
}
