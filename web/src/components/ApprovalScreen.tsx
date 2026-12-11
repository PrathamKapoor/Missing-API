import type { AuditView, EvidenceWorld, Role } from '../api';
import { ROLE_LABEL, ROLE_PRINCIPAL, Status, shortDigest, when } from '../ui';

interface Props {
  view: AuditView;
  worlds?: EvidenceWorld[] | null;
  role: Role;
  busy: boolean;
  onApprove: (decision: 'approve' | 'deny') => void;
  onRelease: () => void;
  onRehearse: (ids: string[]) => void;
}

const APPROVER_ROLES: Role[] = ['service_owner', 'partner_steward'];

export function ApprovalScreen({ view, worlds, role, busy, onApprove, onRelease, onRehearse }: Props) {
  const reh = view.rehearsal;
  const current = view.approvals.filter((a) => a.valid && a.bundle_digest === view.bundle_digest);
  const stale = view.approvals.filter((a) => !a.valid || a.bundle_digest !== view.bundle_digest);
  const approvedBy = (r: Role) => current.find((a) => a.role === r && a.decision === 'approve');
  const deniedBy = (r: Role) => current.find((a) => a.role === r && a.decision === 'deny');
  const bothApproved = APPROVER_ROLES.every((r) => approvedBy(r));
  const proposalLive = ['proposed', 'approved', 'released'].includes(view.proposal.status);

  return (
    <div>
      <section className="section">
        <h2>Rehearse and approve</h2>
        {view.proposal.status !== 'withdrawn' && <p className="lede">
          The proposed query is tested against a simulated partner, including waitlisted, expired, denied and timed-out
          answers. Both owners then approve this exact version; any later change cancels their approval.
        </p>}
        {view.proposal.status === 'withdrawn' && (
          <>
            {view.superseded_release && (
              <p className="notice" data-tone="warn" role="alert">
                <Status s="fail">Do not act on the earlier release</Status>{' '}
                It was released before the proposal was withdrawn. {view.superseded_release.reason}
              </p>
            )}
            <p className="notice" data-tone="info">{view.proposal.reason || 'An existing lookup settles the decision.'} There is nothing to approve.</p>
          </>
        )}
      </section>
      {view.proposal.status === 'withdrawn' ? <StaleList view={view} stale={stale} withdrawn /> : <>

      <section className="section">
        <h3 style={{ marginBottom: 8 }}>Sandbox rehearsal</h3>
        {!reh ? (
          <div className="panel">
            <p className="muted">No rehearsal yet.</p>
            {view.repair?.minimal?.[0] && (
              <button className="btn" style={{ marginTop: 12 }} disabled={busy} onClick={() => onRehearse(view.repair!.minimal[0].candidates)}>
                Rehearse the cheapest repair
              </button>
            )}
          </div>
        ) : (
          <div className="stack">
            <div className="verdict-banner" data-s={reh.passed ? 'SUFFICIENT' : 'TASK_INFEASIBLE'}>
              <Status s={reh.passed ? 'ok' : 'fail'}>{reh.passed ? 'Rehearsal passed' : 'Rehearsal failed'}</Status>
              <div>
                <p className="big">
                  {reh.candidate_ids.map((id) => view.candidates.find((c) => c.id === id)?.label ?? id).join(' + ')}
                </p>
                <p className="fine" style={{ marginTop: 8 }}>
                  Before: {reh.before_verdict?.replace(/_/g, ' ').toLowerCase() ?? '—'}. After: {reh.after_verdict?.replace(/_/g, ' ').toLowerCase() ?? '—'}.
                </p>
              </div>
            </div>
            {reh.failures && reh.failures.length > 0 && (
              <div className="notice" data-tone="error">
                <strong>What failed</strong>
                <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
                  {reh.failures.map((f, i) => <li key={i}>{String(f.detail ?? f.semantics ?? JSON.stringify(f))}</li>)}
                </ul>
              </div>
            )}
            {reh.trace && reh.trace.length > 0 && (<>
              <p className="scroll-cue" aria-hidden="true">Scroll the table sideways for every column →</p>
              <div className="table-wrap panel" style={{ padding: 0 }} tabIndex={0} role="region" aria-label="Rehearsal results">
                <table className="data">
                  {(() => {
                    const order = [...new Set(reh.trace.map((t) => t.world_id))];
                    const label = (id?: string) => worlds?.find((w) => w.id === id)?.label ?? `Situation ${order.indexOf(id) + 1}`;
                    const person = (ref?: string) => ref ? ref.charAt(0).toUpperCase() + ref.slice(1) : '—';
                    const hasPartner = reh.trace.some((t) => t.partner_status != null);
                    return <>
                      <thead><tr><th>Situation</th><th>Passenger</th>{hasPartner && <th>Partner record</th>}<th>Query answer</th><th>Model expects</th><th>Result</th></tr></thead>
                      <tbody>
                        {reh.trace.map((t, i) => (
                          <tr key={i}>
                            <td>{t.label ?? label(t.world_id)}</td>
                            <td>{person(t.passenger_ref)}</td>
                            {hasPartner && <td>{String(t.partner_status ?? '—')}</td>}
                            <td><strong>{String(t.predicate_output ?? '—')}</strong></td>
                            <td>{String(t.expected ?? '—')}</td>
                            <td>{t.ok === undefined ? '—' : <Status s={t.ok ? 'ok' : 'fail'} />}{t.note && <span className="fine"> {t.note}</span>}</td>
                          </tr>
                        ))}
                      </tbody>
                    </>;
                  })()}
                </table>
              </div>
            </>)}
            {reh.contract_draft && (
              <details className="panel">
                <summary><strong>Proposed query contract for the partner</strong></summary>
                <pre className="code" style={{ marginTop: 12 }}>{JSON.stringify(reh.contract_draft, null, 2)}</pre>
              </details>
            )}
          </div>
        )}
      </section>

      <section className="section" aria-labelledby="approve-h">
        <h3 id="approve-h" style={{ marginBottom: 8 }}>Approvals</h3>
        <div className="fine approval-version">
          <span>Approvals apply to this exact version.</span>
          <details className="disclosure--text"><summary>Technical details</summary>Bundle digest <span className="digest">{shortDigest(view.bundle_digest)}</span>, revision {view.revision}.</details>
        </div>
        <div className="approval-grid">
          {APPROVER_ROLES.map((r) => {
            const a = approvedBy(r) ?? deniedBy(r);
            const mine = role === r;
            return (
              <div className="panel" key={r}>
                <h4>{ROLE_LABEL[r]}</h4>
                <p className="fine">{ROLE_PRINCIPAL[r]}</p>
                <div style={{ margin: '12px 0' }}>
                  {a ? (a.decision === 'approve' ? <Status s="ok">Approved {when(a.at)}</Status> : <Status s="fail">Denied {when(a.at)}</Status>) : <Status s="neutral">Waiting</Status>}
                </div>
                {mine ? (
                  <div className="btn-row">
                    <button className="btn small" disabled={busy || !proposalLive || !reh?.passed || !!a} onClick={() => onApprove('approve')}>Approve this bundle</button>
                    <button className="btn danger small" disabled={busy || !proposalLive || !!a} onClick={() => onApprove('deny')}>Deny</button>
                  </div>
                ) : (
                  <p className="fine">Switch the role to {ROLE_LABEL[r].toLowerCase()} to decide.</p>
                )}
                {mine && !reh?.passed && proposalLive && <p className="fine" style={{ marginTop: 8 }}>Approval opens after a passing rehearsal.</p>}
              </div>
            );
          })}
        </div>
        <StaleList view={view} stale={stale} />
      </section>

      <section className="section" aria-labelledby="release-h">
        <h3 id="release-h" style={{ marginBottom: 8 }}>Release the change request</h3>
        {view.release ? (
          <div className="receipt" role="status">
            <Status s="ok">Released</Status>
            <p style={{ marginTop: 8 }}>Change request <strong>{view.release.change_request_id}</strong></p>
            <p className="fine">Receipt {view.release.receipt_id}, {when(view.release.at)}. <span className="digest" title="Bundle digest">{shortDigest(view.release.bundle_digest)}</span></p>
            <p className="fine" style={{ marginTop: 8 }}>Production release belongs to the data owner. This receipt is the change request they act on.</p>
            <button className="btn secondary small" style={{ marginTop: 12 }} disabled={busy || role !== 'service_owner'} onClick={onRelease}>
              Send the release request again
            </button>
            <span className="fine"> A repeat returns this same receipt.</span>
          </div>
        ) : (
          <div className="panel">
            <p style={{ marginBottom: 12 }}>
              {bothApproved ? 'Both owners approved this exact bundle.' : 'Release needs an approval from both the service owner and the partner data steward on the current bundle.'}
            </p>
            <button className="btn" disabled={busy || !bothApproved || role !== 'service_owner'} onClick={onRelease}>Release the change request</button>
            {role !== 'service_owner' && <span className="fine"> Service owner action.</span>}
          </div>
        )}
      </section>
      </>}
    </div>
  );
}

function StaleList({ stale, withdrawn }: { view: AuditView; stale: AuditView['approvals']; withdrawn?: boolean }) {
  if (!stale.length) return null;
  return (
    <div className="panel" style={{ marginTop: 16 }}>
      <strong>Approvals that no longer count</strong>
      <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
        {stale.map((a, i) => (
          <li key={i}>{ROLE_LABEL[a.role] ?? a.role} {a.decision === 'approve' ? 'approved' : 'denied'} an earlier version{' '}
            <span className="digest" title="Bundle digest">({shortDigest(a.bundle_digest)})</span>: {withdrawn ? 'it was cancelled when the proposal was withdrawn.' : a.invalid_reason ?? 'it has changed since.'}</li>
        ))}
      </ul>
    </div>
  );
}
