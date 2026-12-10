import type { ReactNode } from 'react';
import type { ObsValue, ObservationSpec, DecisionContract, CandidateQuery } from './api';

// Status chips always pair a glyph and a word with the colour.
const STATUS_TEXT: Record<string, [string, string]> = {
  covered: ['✓', 'Covered'],
  gap: ['≠', 'Information gap'],
  infeasible: ['✕', 'No action works'],
  unknown: ['?', 'Unknown'],
  SUFFICIENT: ['✓', 'Enough information'],
  INFORMATION_GAP: ['≠', 'Information gap'],
  TASK_INFEASIBLE: ['✕', 'Task infeasible'],
  UNKNOWN: ['?', 'Unknown'],
  NOT_NEEDED: ['✓', 'No new API needed'],
  REPAIR_FOUND: ['+', 'Repair found'],
  NO_PERMITTED_REPAIR: ['✕', 'No permitted repair'],
  ok: ['✓', 'Pass'],
  fail: ['✕', 'Fail'],
};

export function Status({ s, children }: { s: string; children?: ReactNode }) {
  const [glyph, word] = STATUS_TEXT[s] ?? ['•', s.replace(/_/g, ' ').toLowerCase()];
  const tone = STATUS_TEXT[s] ? s : 'neutral';
  return (
    <span className="status" data-s={tone}>
      <span className="glyph" aria-hidden="true">{glyph}</span>
      {children ?? word}
    </span>
  );
}

export function humanKey(key: string): string {
  const words = key.replace(/^(nv|cq)_/, '').split('_').filter(Boolean);
  return words.map((w, i) => (i === 0 ? w.charAt(0).toUpperCase() + w.slice(1) : w.charAt(0).toUpperCase() + w.slice(1))).join(' ');
}

export function capital(s: string): string {
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : s;
}

export function formatValue(v: unknown): string {
  if (v === null || v === undefined) return '—';
  if (typeof v === 'boolean') return v ? 'yes' : 'no';
  if (typeof v === 'object') {
    return Object.entries(v as Record<string, unknown>)
      .map(([k, x]) => `${capital(k)}: ${formatValue(x)}`)
      .join(', ');
  }
  return String(v).replace(/_/g, ' ');
}

export function ObsLines({ value }: { value: ObsValue | undefined }) {
  if (value === undefined) return <span className="muted">not observed</span>;
  if (typeof value === 'object' && value !== null) {
    return (
      <>
        {Object.entries(value).map(([k, x]) => (
          <span key={k} style={{ display: 'block' }}>{capital(k)}: <b>{formatValue(x)}</b></span>
        ))}
      </>
    );
  }
  return <b>{formatValue(value)}</b>;
}

export function obsLabel(id: string, inventory: ObservationSpec[], candidates: CandidateQuery[] = []): string {
  return inventory.find((o) => o.id === id)?.label ?? candidates.find((c) => c.id === id)?.label ?? humanKey(id);
}

export function actionLabel(id: string, contract: DecisionContract | undefined): string {
  return contract?.actions.find((a) => a.id === id)?.label ?? humanKey(id);
}

export function shortDigest(d: string | undefined | null): string {
  if (!d) return '—';
  const h = d.replace(/^sha256:/, '');
  return `${h.slice(0, 10)}…${h.slice(-4)}`;
}

export function when(at: string | undefined): string {
  if (!at) return '';
  const d = new Date(at);
  return Number.isNaN(d.getTime()) ? at : d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

export const ROLE_LABEL: Record<string, string> = {
  investigator: 'Investigator (agent operator)',
  service_owner: 'Service owner',
  partner_steward: 'Partner data steward',
  qa: 'QA engineer',
};

export const ROLE_PRINCIPAL: Record<string, string> = {
  investigator: 'Agent operator (synthetic)',
  service_owner: 'Maya Chen, rebooking owner (synthetic)',
  partner_steward: 'Ravi Iyer, Coastline data steward (synthetic)',
  qa: 'QA reviewer (synthetic)',
};

export const MODE_TEXT: Record<string, string> = {
  live: 'Live model',
  replay: 'Replay of a recorded run',
  simulated: 'Simulated planner',
};
