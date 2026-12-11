import type { ReactNode } from 'react';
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

const COLS = 'minmax(0, 2fr) minmax(0, 0.8fr) minmax(0, 1.6fr) minmax(0, 1fr)';

interface Row {
  key: string; lookup: ReactNode; detail?: ReactNode; cost: ReactNode; effect: ReactNode;
  action?: ReactNode; tone?: 'best' | 'muted';
}

function OptionList({ rows, label }: { rows: Row[]; label: string }) {
  return (
    <div className="slist">
      <div className="slist__head" style={{ gridTemplateColumns: COLS }} aria-hidden="true">
        <div>Lookup</div><div>Cost</div><div>Verified effect</div><div>Action</div>
      </div>
      <ul className="olist" aria-label={label}>
        {rows.map((r) => (
          <li key={r.key} className="orow" data-tone={r.tone} style={{ gridTemplateColumns: COLS }}>
            <div className="orow__lookup">
              <span className="orow__name">{r.lookup}</span>
              {r.detail && <span className="fine orow__detail">{r.detail}</span>}
            </div>
            <div><span className="cell-label cell-label--mobile">Cost</span>{r.cost}</div>
            <div><span className="cell-label cell-label--mobile">Verified effect</span>{r.effect}</div>
            <div className="orow__action">{r.action}</div>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function RepairScreen({ view, role, busy, onReveal, onRepairs, onRehearse }: Props) {
  const r = view.repair;
  const hidden = view.inventory.filter((o) => !o.in_inventory);
  const usable = view.inventory.filter((o) => o.in_inventory);
  const withdrawn = view.proposal.status === 'withdrawn' || r?.verdict === 'NOT_NEEDED';
  const sufficientSingles = new Set((r?.sufficient_found ?? []).filter((s) => s.candidates.length === 1).map((s) => s.candidates[0]));
  const ownerAction = role === 'service_owner';
  // The existing lookups that now settle the decision: licensed ones added to the inventory and used by the finding.
  const settledBy = view.inventory.filter((o) => o.in_inventory && o.note && view.finding?.scope.includes(o.id));
  const heading = r ? cheapestHeading(r) : null;
  const candLabel = (id: string) => view.candidates.find((c) => c.id === id)?.label ?? id;
  const inMinimal = new Set((r?.minimal ?? []).flatMap((m) => m.candidates));
  const currentVerdict = r?.base_verdict ?? view.finding?.verdict;

  const rows: Row[] = [];
  rows.push({
    key: 'existing',
    lookup: "The airline's current tools",
    detail: usable.map((o) => o.label).join(' · '),
    cost: <span className="muted">In use</span>,
    effect: currentVerdict ? <Status s={currentVerdict} /> : <span className="muted">Not checked yet</span>,
  });
  for (const o of hidden) {
    rows.push({
      key: o.id,
      lookup: o.label,
      detail: o.note ?? 'Licensed, but not in the agent\'s tools.',
      cost: <span className="muted">Already licensed</span>,
      effect: <span className="muted">Checked once added</span>,
      action: <>
        <button className="btn secondary small" disabled={busy || !ownerAction} onClick={() => onReveal(o.id, true)}>Add it to the agent's inventory</button>
        {!ownerAction && <span className="fine">Service owner action</span>}
      </>,
    });
  }
  if (r && !withdrawn) {
    r.minimal.forEach((m) => {
      const out = repairOutcome(view, r, m);
      rows.push({
        key: 'min-' + m.candidates.join('+'),
        tone: 'best',
        lookup: <>{m.candidates.map(candLabel).join(' + ')} <span className="tag">{r.minimal.length > 1 ? 'Equally cheap' : heading?.proven ? 'Cheapest' : 'Lowest cost found'}</span></>,
        detail: m.candidates.length > 1 ? 'Needed together; neither works alone.' : undefined,
        cost: <span className="num">{m.cost} unit{m.cost === 1 ? '' : 's'}</span>,
        effect: out.kind === 'verified'
          ? <span className="verdict-change" aria-label="Verdict change with this repair"><Status s={out.before} /><span className="arrow" aria-hidden="true">→</span><Status s={out.after} /></span>
          : <span className="verdict-change"><Status s="neutral">Awaiting verification</Status><span className="fine">{out.reason}</span></span>,
        action: <button className="btn secondary small" disabled={busy} onClick={() => onRehearse(m.candidates)}>Rehearse this repair</button>,
      });
    });
    for (const c of view.candidates) {
      if (inMinimal.has(c.id)) continue;
      const e = r.eligibility.find((x) => x.candidate_id === c.id);
      rows.push({
        key: c.id,
        tone: e?.eligible ? undefined : 'muted',
        lookup: c.label,
        detail: e?.eligible ? undefined : (e?.reason || c.permission_reason),
        cost: <span className="num">{c.cost.scalar == null ? '—' : `${c.cost.scalar} unit${c.cost.scalar === 1 ? '' : 's'}`}</span>,
        effect: e?.eligible
          ? (sufficientSingles.has(c.id) ? <Status s="covered">Enough on its own</Status> : <Status s="gap">Not enough on its own</Status>)
          : <Status s="fail">{REJECTION_TEXT[e?.rejection ?? ''] ?? 'Rejected'}</Status>,
        action: e?.eligible ? <button className="btn secondary small" disabled={busy} onClick={() => onRehearse([c.id])}>Rehearse</button> : null,
      });
    }
  }

  return (
    <div>
      <section className="section">
        <h2>Repairs</h2>
        <p className="lede">
          Tools the airline already has come first. A new partner query is proposed only if nothing existing settles the decision.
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
            <details className="disclosure disclosure--inline">
              <summary>Conditions this depends on</summary>
              <div className="disclosure__body">
                <ul className="rule-list">
                  {view.contract.assumptions.filter((a) => a.status === 'approved').map((a) => (
                    <li key={a.id}><span className="policy-id">{a.id}</span><span>{a.text}</span></li>
                  ))}
                </ul>
                {view.fixture_id.startsWith('airline') && <p className="fine" style={{ marginTop: 8 }}>
                  If the airline's view of partner bookings can lag behind the partner, the lookup alone no longer settles it.
                  The fixture airline-interline-lag shows that case.
                </p>}
              </div>
            </details>
          </div>
        )}

        {r && !withdrawn && (
          <div className="verdict-banner" data-s={r.verdict} style={{ marginBottom: 24 }}>
            <Status s={r.verdict} />
            <p className="big">{r.headline}</p>
          </div>
        )}
        {heading?.caveat && !withdrawn && <p className="notice" data-tone="info" style={{ marginBottom: 16 }}>{heading.caveat}</p>}
        {r && !r.catalog_complete && !withdrawn && (
          <p className="notice" data-tone="warn" style={{ marginBottom: 16 }}>The catalog is marked incomplete, so a cheaper query outside it may exist.</p>
        )}

        <OptionList rows={rows} label="Repair options" />

        {!r && !withdrawn && (
          <div className="btn-row" style={{ marginTop: 20 }}>
            <button className="btn primary" onClick={onRepairs} disabled={busy}>Compare the permitted repairs</button>
          </div>
        )}

        {r && !withdrawn && (
          <details className="disclosure disclosure--inline">
            <summary>How the options were compared</summary>
            <div className="disclosure__body">
              <p className="fine">
                Searched {r.search.subsets_evaluated} of {r.search.subsets_total} combinations of {r.search.eligible_candidates} permitted candidates
                {r.search.complete ? ' (complete search)' : ' (search stopped at the budget)'}.
                {' '}Cheapest status: {r.optimality === 'verified' ? 'verified among the authorized candidates tested' : r.optimality === 'unresolved' ? 'unresolved' : 'not applicable'}.
                {' '}Costs are owner-declared, fictional units.
              </p>
              {r.forbidden_would_suffice.length > 0 && (
                <p className="fine">
                  For the record: {r.forbidden_would_suffice.map((s) => s.map(candLabel).join(' + ')).join('; ')} would also settle it, but cannot be selected.
                </p>
              )}
              <ul className="rule-list">
                {view.candidates.map((c) => (
                  <li key={c.id}><span className="policy-id">{c.cost.fields_disclosed} field{c.cost.fields_disclosed === 1 ? '' : 's'}</span><span><strong>{c.label}</strong><br /><span className="digest">{c.derivation}</span></span></li>
                ))}
              </ul>
            </div>
          </details>
        )}
      </section>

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
