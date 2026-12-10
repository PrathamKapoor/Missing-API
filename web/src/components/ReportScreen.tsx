import { useState } from 'react';
import type { AuditView, Report, Session } from '../api';
import { ApiError, api } from '../api';
import { MODE_TEXT, Status, shortDigest, when } from '../ui';

interface Props {
  view: AuditView;
  report: Report | null;
  reportError: string | null;
  onLoad: () => void;
  busy: boolean;
  session: Session;
}

export function ReportScreen({ view, report, reportError, onLoad, busy, session }: Props) {
  const [copied, setCopied] = useState(false);
  const [dlError, setDlError] = useState<string | null>(null);
  const download = async () => {
    setDlError(null);
    try {
      const blob = await api.bundle(session, view.audit_id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = `missingapi-${view.audit_id}-bundle.json`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setDlError(e instanceof ApiError && e.status === 403
        ? 'The bundle holds restricted evidence. Switch to a reviewer role to download it.'
        : e instanceof Error ? e.message : String(e));
    }
  };
  if (!report) {
    return (
      <div className="section">
        <h2>Report</h2>
        <p className="lede">{reportError ?? 'The report is built from the latest verified finding.'}</p>
        <button className="btn" onClick={onLoad} disabled={busy}>Build the report</button>
      </div>
    );
  }
  const copy = async () => {
    try { await navigator.clipboard.writeText(report.replay_command); setCopied(true); setTimeout(() => setCopied(false), 2000); } catch { setCopied(false); }
  };
  return (
    <div className="section">
      <article className="report" aria-labelledby="report-h">
        <p className="synthetic-note">Synthetic case · {MODE_TEXT[report.mode] ?? report.mode} · generated {when(report.generated_at)}</p>
        <h2 id="report-h" style={{ marginTop: 16 }}>{report.headline}</h2>
        <Status s={report.verdict} />
        <dl>
          <dt>Decision</dt><dd>{report.decision}</dd>
          <dt>What blocks the agent</dt><dd>{report.blocker}</dd>
          <dt>What this proves, and where it stops</dt><dd>{report.proof_scope}</dd>
          <dt>Next owner action</dt><dd><strong>{report.next_owner_action}</strong></dd>
          <dt>Evidence bundle</dt>
          <dd>
            <span className="digest">{shortDigest(report.bundle_digest)}</span>{' '}
            <button className="btn secondary small" onClick={download}>Download the replay bundle</button>
            {dlError && <p className="fine" role="alert" style={{ marginTop: 4 }}>{dlError}</p>}
          </dd>
          <dt>Replay it yourself</dt>
          <dd>
            <pre className="code">{report.replay_command}</pre>
            <button className="btn secondary small" style={{ marginTop: 8 }} onClick={copy}>{copied ? 'Copied' : 'Copy the command'}</button>
            <p className="fine" style={{ marginTop: 4 }}>Runs offline on the frozen bundle. No model, network or browser needed.</p>
          </dd>
        </dl>
        {report.limits?.length > 0 && (
          <>
            <h3 style={{ marginBottom: 8 }}>Limits</h3>
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              {report.limits.map((l, i) => <li key={i}>{l}</li>)}
            </ul>
          </>
        )}
      </article>
    </div>
  );
}
