import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, api } from './api';
import type { AuditView, EvidenceWorld, Health, Report, Role, Session } from './api';
import { ROLE_LABEL, ROLE_PRINCIPAL, MODE_TEXT, Status } from './ui';
import { Logo } from './brand/Logo';
import { nextStepCta } from './nextAction';
import type { Stage } from './nextAction';
import type { ScopeChange } from './components/WorldStrips';
import { Ribbons } from './landing/Ribbons';
import { CaseScreen } from './components/CaseScreen';
import { InvestigationScreen } from './components/InvestigationScreen';
import { FindingScreen } from './components/FindingScreen';
import { RepairScreen } from './components/RepairScreen';
import { ApprovalScreen } from './components/ApprovalScreen';
import { ReportScreen } from './components/ReportScreen';

const STAGES: { id: Stage; label: string }[] = [
  { id: 'case', label: 'Decision' },
  { id: 'investigation', label: 'Investigation' },
  { id: 'finding', label: 'Evidence' },
  { id: 'repairs', label: 'Repairs' },
  { id: 'approval', label: 'Approval' },
  { id: 'report', label: 'Report' },
];
const ROLES: Role[] = ['investigator', 'service_owner', 'partner_steward', 'qa'];
const REVIEWERS: Role[] = ['service_owner', 'partner_steward', 'qa'];

function stageFromHash(): Stage | null {
  const h = window.location.hash.replace('#', '') as Stage;
  return STAGES.some((s) => s.id === h) ? h : null;
}

/** A rail sub-line only when it tells the person something they can act on. */
function stageSub(stage: Stage, v: AuditView): { text: string; tone?: 'warn' } | null {
  switch (stage) {
    case 'case': return v.contract.success_criteria === 'approved' ? null : { text: 'Needs owner approval', tone: 'warn' };
    case 'investigation':
      if (v.clarifications.some((c) => c.status === 'open')) return { text: 'Waiting for partner' };
      return v.run?.status === 'running' ? { text: 'Running' } : null;
    case 'approval':
      if (v.superseded_release) return { text: 'Do not act on earlier release', tone: 'warn' };
      if (v.release || v.proposal.status === 'withdrawn') return null;
      if (v.rehearsal && !v.rehearsal.passed) return { text: 'Rehearsal failed', tone: 'warn' };
      return v.rehearsal?.passed ? { text: 'Waiting for approval' } : null;
    default: return null;
  }
}

function stageDone(stage: Stage, v: AuditView): boolean {
  switch (stage) {
    case 'case': return v.timeline.some((t) => t.kind.includes('agent') || t.kind.includes('tool'));
    case 'investigation': return !!v.finding && v.run?.status !== 'running' && !v.clarifications.some((c) => c.status === 'open');
    case 'finding': return !!v.finding;
    case 'repairs': return !!v.repair || v.proposal.status === 'withdrawn';
    case 'approval': return !!v.release || v.proposal.status === 'withdrawn';
    case 'report': return false;
  }
}

export default function App() {
  const [role, setRole] = useState<Role>(() => (localStorage.getItem('ma.role') as Role) || 'investigator');
  const session: Session = { role, principal: ROLE_PRINCIPAL[role] };
  const sessionRef = useRef(session);
  sessionRef.current = session;

  const [health, setHealth] = useState<Health | null>(null);
  const [view, setView] = useState<AuditView | null>(null);
  const [loadState, setLoadState] = useState<'loading' | 'ready' | 'empty' | 'error'>('loading');
  const [loadError, setLoadError] = useState('');
  const [stage, setStageRaw] = useState<Stage>(() => stageFromHash() ?? 'case');
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<{ text: string; tone?: string } | null>(null);
  const [worlds, setWorlds] = useState<EvidenceWorld[] | null>(null);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [reportError, setReportError] = useState<string | null>(null);
  const mainRef = useRef<HTMLElement>(null);
  const railRef = useRef<HTMLElement>(null);
  const loadStateRef = useRef(loadState);
  loadStateRef.current = loadState;

  const setStage = useCallback((s: Stage, focus = true) => {
    setStageRaw(s);
    if (window.location.hash !== `#${s}`) window.history.replaceState(null, '', `#${s}`);
    if (focus) requestAnimationFrame(() => mainRef.current?.focus());
  }, []);

  useEffect(() => {
    localStorage.setItem('ma.role', role);
    // the audit view is role-dependent (restricted evidence is redacted for the investigator)
    if (loadStateRef.current === 'ready') void refreshRef.current().catch(() => undefined);
  }, [role]);
  useEffect(() => {
    const onHash = () => { const s = stageFromHash(); if (s) setStageRaw(s); };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  const refresh = useCallback(async (id?: string) => {
    const auditId = id ?? view?.audit_id ?? localStorage.getItem('ma.audit');
    if (!auditId) return null;
    const v = await api.audit(sessionRef.current, auditId);
    setView(v);
    localStorage.setItem('ma.audit', v.audit_id);
    return v;
  }, [view?.audit_id]);
  const refreshRef = useRef(refresh);
  refreshRef.current = refresh;

  // initial load: health, then the remembered audit or the most recent one
  const boot = useCallback(async () => {
    setLoadState('loading');
    try {
      const h = await api.health(sessionRef.current);
      setHealth(h);
      const remembered = localStorage.getItem('ma.audit');
      let v: AuditView | null = null;
      if (remembered) {
        try { v = await api.audit(sessionRef.current, remembered); } catch { v = null; }
      }
      if (!v) {
        const list = await api.listAudits(sessionRef.current);
        const arr = Array.isArray(list) ? list : list.audits ?? [];
        if (arr.length) v = await api.audit(sessionRef.current, arr[arr.length - 1].audit_id);
      }
      if (v) { setView(v); localStorage.setItem('ma.audit', v.audit_id); setLoadState('ready'); }
      else setLoadState('empty');
    } catch (e) {
      setLoadError(e instanceof ApiError ? e.message : String(e));
      setLoadState('error');
    }
  }, []);
  useEffect(() => { void boot(); }, [boot]);

  // keep the run visible while the agent works
  useEffect(() => {
    const running = view?.run?.status === 'running' || (view?.state === 'investigating' && !view?.run);
    if (!view || !running) return;
    const t = window.setInterval(() => { void refresh().catch(() => undefined); }, 1500);
    return () => window.clearInterval(t);
  }, [view, refresh]);

  // reviewer evidence view: restricted to reviewer roles
  useEffect(() => {
    if (!view?.finding) { setWorlds(null); return; }
    if (!REVIEWERS.includes(role)) { setWorlds(null); setEvidenceError('The investigator role cannot open the restricted evidence.'); return; }
    let cancelled = false;
    api.evidence(session, view.audit_id)
      .then((r) => { if (!cancelled) { setWorlds(Array.isArray(r) ? r : r.worlds); setEvidenceError(null); } })
      .catch((e) => { if (!cancelled) { setWorlds(null); setEvidenceError(e instanceof ApiError && e.status === 403 ? 'The service denied the evidence view for this role.' : 'The evidence view could not be loaded.'); } });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [view?.audit_id, view?.finding?.model_digest, view?.revision, role]);

  useEffect(() => { setReport(null); setReportError(null); }, [view?.revision, view?.state]);

  // Which lookups the finding gained or lost since the last check of this audit, so the evidence view can show what
  // changed. Tracked during render (no effect); a different audit or a demo reset starts with no change.
  const [scopeTrack, setScopeTrack] = useState<{ auditId: string; scope: string[]; change: ScopeChange | null } | null>(null);
  if (view?.finding) {
    const scope = view.finding.scope;
    if (!scopeTrack || scopeTrack.auditId !== view.audit_id) {
      setScopeTrack({ auditId: view.audit_id, scope, change: null });
    } else if (scopeTrack.scope.join('|') !== scope.join('|')) {
      const prev = scopeTrack.scope;
      setScopeTrack({ auditId: view.audit_id, scope, change: {
        added: scope.filter((q) => !prev.includes(q)),
        removed: prev.filter((q) => !scope.includes(q)),
      } });
    }
  }
  const scopeChange = view && scopeTrack?.auditId === view.audit_id ? scopeTrack.change : null;

  const run = useCallback(async (label: string, fn: () => Promise<unknown>, after?: (v: AuditView | null) => void) => {
    setBusy(true);
    try {
      await fn();
      const v = await refresh();
      setToast({ text: label });
      after?.(v);
    } catch (e) {
      if (e instanceof ApiError) {
        if (e.status === 409) { await refresh().catch(() => undefined); setToast({ text: `Out of date: ${e.message}. The page has been reloaded with the current revision.`, tone: 'warn' }); }
        else if (e.status === 403) setToast({ text: `Not allowed for ${ROLE_LABEL[role]}: ${e.message}`, tone: 'error' });
        else if (e.status === 0) setToast({ text: e.message, tone: 'error' });
        else setToast({ text: e.message, tone: 'error' });
      } else setToast({ text: String(e), tone: 'error' });
    } finally {
      setBusy(false);
    }
  }, [refresh, role]);

  // On narrow screens the rail scrolls sideways; keep the current step in view without moving the page.
  useEffect(() => {
    const list = railRef.current?.querySelector('ol');
    const cur = railRef.current?.querySelector<HTMLElement>('[aria-current="step"]');
    if (list && cur && list.scrollWidth > list.clientWidth) list.scrollLeft = cur.offsetLeft - 16;
  }, [stage, loadState]);
  useEffect(() => { if (!toast) return; const t = window.setTimeout(() => setToast(null), 6000); return () => window.clearTimeout(t); }, [toast]);

  const resetDemo = () => run('Demo case reset', async () => {
    setScopeTrack(null);
    const v = await api.resetDemo(session);
    localStorage.setItem('ma.audit', v.audit_id);
    setView(v);
    setLoadState('ready');
  }, () => setStage('case'));

  const id = view?.audit_id ?? '';
  const handlers = {
    investigate: () => { setStage('investigation', false); void run('Investigation started', () => api.investigate(session, id)); },
    answer: (cid: string, a: string) => run('Answer recorded; the run can resume', () => api.answer(session, id, cid, a)),
    fault: (src: string, mode: 'timeout' | 'recover') => run(mode === 'timeout' ? 'Source is now timing out' : 'Source restored', () => api.fault(session, id, src, mode)),
    verify: () => run('Checker finished', () => api.verify(session, id), () => setStage('finding')),
    reveal: (obs: string, on: boolean) => run(on ? 'Lookup added to the inventory; findings re-checked' : 'Lookup removed; findings re-checked',
      () => api.setInventory(session, id, view!.revision, obs, on)),
    repairs: () => run('Repairs compared', () => api.repairs(session, id), () => setStage('repairs')),
    rehearse: (ids: string[]) => run('Rehearsal finished', () => api.rehearse(session, id, ids), () => setStage('approval')),
    approve: (d: 'approve' | 'deny') => run(d === 'approve' ? 'Approval recorded' : 'Denial recorded', () => api.approve(session, id, d, view!.bundle_digest)),
    release: () => run('Release request sent', () => api.release(session, id, `release-${view!.bundle_digest}`)),
    loadReport: async () => {
      setBusy(true);
      try { setReport(await api.report(session, id)); setReportError(null); }
      catch (e) { setReportError(e instanceof ApiError ? e.message : String(e)); }
      finally { setBusy(false); }
    },
  };

  useEffect(() => { if (stage === 'report' && view && !report && !reportError && !busy) void handlers.loadReport(); });

  const next = view?.next_action ?? null;
  const cta = next && view ? nextStepCta(next, role, view) : null;
  const doNext = () => {
    if (!next || !cta || !view) return;
    if (cta.kind === 'switch-role' && cta.role) {
      setRole(cta.role); setToast({ text: `Now acting as ${ROLE_LABEL[cta.role]}` }); setStage(cta.stage); return;
    }
    switch (cta.runs) {
      case 'investigate': return handlers.investigate();
      case 'repairs': return handlers.repairs();
      case 'rehearse': return handlers.rehearse(view.repair!.minimal[0].candidates);
      case 'release': return handlers.release();
      case 'verify': return handlers.verify();
    }
    setStage(cta.stage);
  };

  return (
    <div className="ma-root wb">
      <a className="skip-link" href="#main">Skip to the investigation</a>
      <header className="ma-nav wb-nav">
        <div className="ma-nav__bar wb-bar">
          <Ribbons className="wb-bar__ribbon" tone="red" blur={7} band={46} angle={118}
            mask="linear-gradient(90deg, transparent 52%, #000 78%, #000 92%, transparent)" />
          <Logo className="brand" />
          <div className="wb-bar__place">
            <span className="kicker">Workbench</span>
          </div>
          <div className="wb-bar__right">
            {view && (
              <span className="mode-pill" data-mode={view.mode} title={view.mode_detail}>
                <span className="mode-dot" aria-hidden="true" />
                <b>{MODE_TEXT[view.mode] ?? view.mode}</b>
              </span>
            )}
            <label className="role-picker">
              Acting as
              <select value={role} onChange={(e) => setRole(e.target.value as Role)} aria-label="Acting as role">
                {ROLES.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
              </select>
            </label>
            {view && <button className="btn secondary small" onClick={resetDemo} disabled={busy}>Reset demo</button>}
          </div>
        </div>
      </header>

      {loadState === 'loading' && <div className="layout" style={{ display: 'block' }}><p className="loading" role="status">Loading the case…</p></div>}

      {loadState === 'error' && (
        <div className="layout" style={{ display: 'block' }}>
          <div className="empty" role="alert">
            <span className="kicker">Service unavailable</span>
            <h1>The audit service is not answering</h1>
            <p className="lede">{loadError} Start it with the launch command in the README, then try again.</p>
            <button className="btn" onClick={() => void boot()}>Try again</button>
          </div>
        </div>
      )}

      {loadState === 'empty' && (
        <div className="layout" style={{ display: 'block' }}>
          <div className="empty">
            <span className="kicker">No case open</span>
            <h1>Start with the last seat</h1>
            <p className="lede">Load the synthetic airline case: two passengers, one seat, and a partner whose records may or may not matter.</p>
            <button className="btn" onClick={resetDemo} disabled={busy}>Start the demo case</button>
          </div>
        </div>
      )}

      {loadState === 'ready' && view && (
        <div className="layout">
          <nav className="rail" aria-label="Audit steps" ref={railRef}>
            <ol>
              {STAGES.map((s, i) => (
                <li key={s.id}>
                  {(() => {
                    const sub = stageSub(s.id, view);
                    const done = stageDone(s.id, view);
                    return (
                      <button aria-current={stage === s.id ? 'step' : undefined} data-done={done || undefined} onClick={() => setStage(s.id)}>
                        <span className="n" aria-hidden="true">{done ? '✓' : i + 1}</span>
                        <span>
                          <span className="label">{s.label}</span>
                          {done && <span className="visually-hidden"> (complete)</span>}
                          {sub && <span className="sub" data-tone={sub.tone}>{sub.text}</span>}
                        </span>
                      </button>
                    );
                  })()}
                </li>
              ))}
            </ol>
          </nav>
          <main id="main" ref={mainRef} tabIndex={-1}>
            {next && stage !== 'case' && (
              <div className="next-bar" role="region" aria-label="Next step">
                <div className="what">
                  <span className="kicker kicker--accent">Next step{next.role ? ` · ${ROLE_LABEL[next.role] ?? next.role}` : ''}</span>
                  <strong>{next.label}</strong>
                  {next.hint && <span className="hint">{next.hint}</span>}
                </div>
                {cta && !(cta.kind === 'open' && cta.stage === stage) && (
                  <button className="btn" onClick={doNext} disabled={busy}>{cta.label}</button>
                )}
              </div>
            )}
            {(() => {
              const pendingIds = new Set(view.contract.assumptions.filter((a) => a.status !== 'approved').map((a) => a.id));
              const waiting = view.candidates.filter((c) => view.unavailable.includes(c.id)
                && [...(c.derivation ?? '').matchAll(/\bAS-\d+\b/g)].some((m) => pendingIds.has(m[0])));
              const waitingIds = new Set(waiting.map((c) => c.id));
              const down = view.unavailable.filter((id) => !waitingIds.has(id));
              return <>
                {down.length > 0 && (
                  <p className="notice" data-tone="warn" style={{ marginBottom: 24 }}>
                    <Status s="unknown">Source down</Status>{' '}
                    {down.join(', ')} {down.length === 1 ? 'is' : 'are'} not answering. Results that depend on {down.length === 1 ? 'it' : 'them'} stay Unknown until {down.length === 1 ? 'it returns' : 'they return'}.
                  </p>
                )}
                {waiting.length > 0 && stage !== 'case' && (
                  <p className="notice" data-tone="info" style={{ marginBottom: 24 }}>
                    <Status s="unknown">Waiting on the partner</Status>{' '}
                    {waiting.map((c) => c.id).join(', ')} cannot be used until the partner steward confirms {
                      [...new Set(waiting.flatMap((c) => [...(c.derivation ?? '').matchAll(/\bAS-\d+\b/g)].map((m) => m[0]).filter((id) => pendingIds.has(id))))].join(', ')}.
                  </p>
                )}
              </>;
            })()}
            {stage === 'case' && <CaseScreen view={view} action={cta ? {
              label: cta.label, onClick: doNext, disabled: busy,
              note: cta.kind === 'switch-role' ? next?.label : undefined,
            } : null} />}
            {stage === 'investigation' && <InvestigationScreen view={view} role={role} busy={busy} onInvestigate={handlers.investigate} onAnswer={handlers.answer} onFault={handlers.fault} />}
            {stage === 'finding' && <FindingScreen view={view} worlds={worlds} evidenceError={evidenceError} busy={busy} onVerify={handlers.verify}
              scopeChange={scopeChange} />}
            {stage === 'repairs' && <RepairScreen view={view} role={role} busy={busy} onReveal={handlers.reveal} onRepairs={handlers.repairs} onRehearse={handlers.rehearse} />}
            {stage === 'approval' && <ApprovalScreen view={view} worlds={worlds} role={role} busy={busy} onApprove={handlers.approve} onRelease={handlers.release} onRehearse={handlers.rehearse} />}
            {stage === 'report' && <ReportScreen session={session} view={view} report={report} reportError={reportError} onLoad={handlers.loadReport} busy={busy} />}
            {health && (
              <footer className="fine wb-footer">
                <details className="disclosure--text"><summary>Service details</summary>{' '}
                Investigator route: {health.routes.investigator.provider}{health.routes.investigator.model ? ` (${health.routes.investigator.model})` : ''}, {health.routes.investigator.available ? 'available' : 'unavailable'}. {health.routes.investigator.detail}
                {' '}TrueForge runtime: {health.routes.trueforge.available ? 'available' : 'not available'}. {health.routes.trueforge.detail} Schema {health.schema_version}. Revision {view.revision}.
                </details>
              </footer>
            )}
          </main>
        </div>
      )}

      {toast && <div className="toast" role="status" aria-live="polite" data-tone={toast.tone}>{toast.text}</div>}
    </div>
  );
}
