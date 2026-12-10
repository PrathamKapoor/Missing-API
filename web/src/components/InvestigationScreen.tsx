import { useState } from 'react';
import type { AuditView, Clarification, Role } from '../api';
import { MODE_TEXT, ROLE_LABEL, Status, when } from '../ui';

interface Props {
  view: AuditView;
  role: Role;
  busy: boolean;
  onInvestigate: () => void;
  onAnswer: (cid: string, answer: string) => void;
  onFault: (source: string, mode: 'timeout' | 'recover') => void;
}

export function InvestigationScreen({ view, role, busy, onInvestigate, onAnswer, onFault }: Props) {
  const open = view.clarifications.filter((c) => c.status === 'open');
  const answered = view.clarifications.filter((c) => c.status === 'answered');
  const faultSources = [
    ...view.candidates.filter((c) => c.provider !== view.inventory[0]?.provider).map((c) => ({ id: c.id, label: c.label })),
    ...view.inventory.filter((o) => o.in_inventory).map((o) => ({ id: o.id, label: o.label })),
  ];
  const anyDown = Object.entries(view.faults ?? {}).filter(([, v]) => v === 'timeout');
  // Start on a source that is down, so Restore acts on it after the screen remounts.
  const [faultSource, setFaultSource] = useState<string>(anyDown[0]?.[0] ?? faultSources[0]?.id ?? '');
  const selectedDown = anyDown.some(([k]) => k === faultSource);

  return (
    <div>
      <section className="section">
        <h2>Agent investigation</h2>
        <p className="lede">
          The investigator works through the airline's tool inventory, asks the owners about unclear meanings,
          runs the checker and proposes only queries from the authorized catalog. It cannot certify a result or
          grant itself access.
        </p>
        <div className="btn-row" style={{ marginBottom: 24 }}>
          <button className="btn" onClick={onInvestigate} disabled={busy || role !== 'investigator' || open.length > 0}>
            {view.timeline.some((t) => t.kind.includes('agent') || t.kind.includes('tool')) ? 'Continue from the last checkpoint' : 'Run the investigation'}
          </button>
          <span className="fine">Running as: {MODE_TEXT[view.mode] ?? view.mode}. {view.mode_detail}</span>
        </div>
        {role !== 'investigator' && open.length === 0 && (
          <p className="notice" data-tone="info" style={{ marginBottom: 16 }}>
            Only the investigator role runs the agent. Switch the role in the top bar to continue.
          </p>
        )}

        {open.map((c) => <ClarifyCard key={c.id} c={c} role={role} busy={busy} onAnswer={onAnswer} />)}

        {view.timeline.length === 0 ? (
          <div className="panel"><p className="muted">No steps yet. Run the investigation to see each tool call, its source and its result.</p></div>
        ) : (
          <ol className="timeline" aria-label="Investigation steps">
            {view.timeline.map((t) => (
              <li key={t.seq} data-kind={t.kind}>
                <div className="meta">
                  <span>{when(t.at)}</span>
                  <span className="tool">{t.kind.replace(/_/g, ' ')}</span>
                  <span>{t.actor}</span>
                  {t.mode && <span>{MODE_TEXT[String(t.mode)] ?? String(t.mode)}</span>}
                </div>
                <div className="summary">{t.summary}</div>
                {t.detail !== undefined && t.detail !== null && (
                  <details>
                    <summary>Show the recorded input and output</summary>
                    <pre>{typeof t.detail === 'string' ? t.detail : JSON.stringify(t.detail, null, 2)}</pre>
                  </details>
                )}
              </li>
            ))}
          </ol>
        )}
      </section>

      {answered.length > 0 && (
        <section className="section">
          <h3 style={{ marginBottom: 8 }}>Answers from the owners</h3>
          <div className="panel stack">
            {answered.map((c) => (
              <div key={c.id}>
                <strong>{c.question}</strong>
                <p>{c.answer} <span className="fine">({ROLE_LABEL[c.addressed_to_role] ?? c.addressed_to_role})</span></p>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="section" aria-labelledby="drill-h">
        <h3 id="drill-h" style={{ marginBottom: 8 }}>Failure drill</h3>
        <div className="panel stack">
          <p>
            Make one source time out and watch the verdict turn to Unknown. The run keeps its checkpoints and
            resumes when the source returns. No answer is invented while the source is down.
          </p>
          {anyDown.length > 0 && (
            <p className="notice" data-tone="warn">
              Down now: {anyDown.map(([k]) => faultSources.find((f) => f.id === k)?.label ?? k).join(', ')}. Findings that
              depend on it are Unknown.
            </p>
          )}
          <div className="btn-row">
            <label className="fine" htmlFor="fault-src">Source</label>
            <select id="fault-src" value={faultSource} onChange={(e) => setFaultSource(e.target.value)}
              style={{ font: 'inherit', padding: '8px', borderRadius: 6, maxWidth: '100%' }}>
              {faultSources.map((f) => <option key={f.id} value={f.id}>{f.label}</option>)}
            </select>
            <button className="btn secondary small" disabled={busy || role !== 'qa' || !faultSource} onClick={() => onFault(faultSource, 'timeout')}>
              Simulate a timeout
            </button>
            <button className="btn secondary small" disabled={busy || role !== 'qa' || !selectedDown} onClick={() => onFault(faultSource, 'recover')}>
              Restore the source
            </button>
          </div>
          {role !== 'qa' && <p className="fine">The drill is a QA action. Switch the role to QA engineer to use it.</p>}
        </div>
      </section>

      {view.checkpoints.length > 0 && (
        <section className="section">
          <h3 style={{ marginBottom: 8 }}>Checkpoints</h3>
          <div className="table-wrap panel" style={{ padding: 0 }}>
            <table className="data">
              <thead><tr><th>Step</th><th>Status</th><th>Attempt</th><th>Input digest</th><th>Saved</th></tr></thead>
              <tbody>
                {view.checkpoints.map((c, i) => (
                  <tr key={`${c.step}-${i}`}>
                    <td>{c.step}</td>
                    <td><Status s={c.status === 'accepted' || c.status === 'done' ? 'ok' : c.status === 'failed' ? 'fail' : 'neutral'}>{c.status}</Status></td>
                    <td>{c.attempt}</td>
                    <td className="digest">{c.input_digest.slice(0, 18)}</td>
                    <td>{when(c.at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}

function ClarifyCard({ c, role, busy, onAnswer }: { c: Clarification; role: Role; busy: boolean; onAnswer: (id: string, a: string) => void }) {
  const [text, setText] = useState('');
  const mine = role === c.addressed_to_role;
  return (
    <div className="clarify" style={{ marginBottom: 24 }} role="region" aria-label="Open question for an owner">
      <Status s="unknown">Waiting for an answer</Status>
      <h3 style={{ margin: '8px 0' }}>{c.question}</h3>
      <p className="fine">Asked by {c.asked_by}. Addressed to: {ROLE_LABEL[c.addressed_to_role] ?? c.addressed_to_role}. The run is paused at a checkpoint until this is answered.</p>
      {mine ? (
        <>
          {c.options && c.options.length > 0 && (
            <div className="btn-row" style={{ marginTop: 8 }}>
              {c.options.map((o) => (
                <button key={o} className="btn secondary small" disabled={busy} onClick={() => onAnswer(c.id, o)}>{o}</button>
              ))}
            </div>
          )}
          <label htmlFor={`ans-${c.id}`} className="fine" style={{ display: 'block', marginTop: 8 }}>Your answer</label>
          <textarea id={`ans-${c.id}`} rows={2} value={text} onChange={(e) => setText(e.target.value)} />
          <button className="btn" disabled={busy || !text.trim()} onClick={() => onAnswer(c.id, text.trim())}>Send the answer</button>
        </>
      ) : (
        <p style={{ marginTop: 8 }}><strong>Switch the role to {ROLE_LABEL[c.addressed_to_role] ?? c.addressed_to_role} to answer.</strong></p>
      )}
    </div>
  );
}
