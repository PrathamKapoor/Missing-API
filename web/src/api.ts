// Typed client for the audit service. Mirrors missingapi/contract.py (schema 1.0.0)
// and the AuditView shape served by missingapi/api.

export type Scalar = string | number | boolean;
export type ObsValue = Scalar | Record<string, Scalar>;
export type VerifyVerdict = 'SUFFICIENT' | 'INFORMATION_GAP' | 'TASK_INFEASIBLE' | 'UNKNOWN';
export type RepairVerdict = 'NOT_NEEDED' | 'REPAIR_FOUND' | 'NO_PERMITTED_REPAIR' | 'UNKNOWN';
export type Mode = 'live' | 'replay' | 'simulated';
export type Role = 'investigator' | 'service_owner' | 'partner_steward' | 'qa' | 'evaluator';

export interface ActionSpec { id: string; label: string }
export interface PolicySpan { id: string; text: string; kind: 'rule' | 'fallback' | 'definition' }
export interface Assumption { id: string; text: string; status: 'approved' | 'unresolved' | 'rejected'; owner_role: Role }
export interface DecisionContract {
  contract_id: string; revision: string; title: string; question: string; objective: string;
  deadline: string; owner: string; actions: ActionSpec[]; fallback: string; policy: PolicySpan[];
  assumptions: Assumption[]; success_criteria: 'approved' | 'ambiguous';
}
export interface ObservationSpec {
  id: string; label: string; tool: string; source: string; provider: string; kind: string; purpose: string;
  status_vocabulary?: string[] | null; freshness_seconds?: number | null; in_inventory: boolean;
  enumerated: boolean; disputed: boolean; note: string;
  usable?: boolean; unusable_reason?: string | null;
}
export interface Cost { scalar: number | null; fields_disclosed: number; latency_ms: number; burden: string }
export interface CandidateEligibility {
  candidate_id: string; eligible: boolean;
  rejection: null | 'forbidden' | 'source_unavailable' | 'encodes_answer' | 'derivable_from_existing' | 'over_budget';
  reason: string;
}
export interface CandidateQuery {
  id: string; label: string; provider: string; source: string; derivation: string; output_type: string;
  permitted: boolean; permission_reason: string; source_available: boolean; encodes_answer: boolean;
  cost: Cost; eligibility?: CandidateEligibility | null;
}
export interface UnknownItem { scope: string[]; reason: string; detail: string; clarification_request?: string | null }
export interface ClassFinding {
  class_id: string; observation: Record<string, ObsValue>; world_ids: string[]; common_actions: string[];
  status: 'covered' | 'gap'; world_count?: number;
}
export interface Witness {
  world_ids: string[]; observation: Record<string, ObsValue>; valid_actions: Record<string, string[]>;
  minimality: 'inclusion_minimal' | 'not_verified'; deletions_checked: number;
}
export interface CrossCheck { engine: string; result: string; agrees: boolean | null; detail: string }
export interface Finding {
  model_digest: string; fixture_id: string; revision: string; scope: string[]; unavailable: string[];
  verdict: VerifyVerdict; headline: string; unknowns: UnknownItem[];
  infeasible: { world_id: string; reason: string }[]; classes: ClassFinding[]; witnesses: Witness[];
  policy: Record<string, string> | null; cross_check: CrossCheck; worlds_considered: number; elapsed_ms: number;
}
export interface SubsetResult { candidates: string[]; cost: number | null; sufficient: boolean; cross_check_agrees?: boolean | null }
export interface RepairReport {
  model_digest: string; base_scope: string[]; base_verdict: VerifyVerdict; verdict: RepairVerdict; headline: string;
  eligibility: CandidateEligibility[]; minimal: SubsetResult[]; min_cost: number | null;
  optimality: 'verified' | 'unresolved' | 'not_applicable'; sufficient_found: SubsetResult[]; pareto: SubsetResult[];
  forbidden_would_suffice: string[][]; catalog_complete: boolean;
  search: { eligible_candidates: number; subsets_total: number; subsets_evaluated: number; complete: boolean; elapsed_ms: number };
  unknowns: UnknownItem[];
}
export interface RehearsalRow {
  world_id?: string; label?: string; passenger_ref?: string; partner_status?: string; predicate_output?: string;
  expected?: string; ok?: boolean; note?: string; [k: string]: unknown;
}
export interface Rehearsal {
  candidate_ids: string[]; before_verdict?: string; after_verdict?: string; passed?: boolean;
  failures?: { candidate_id?: string; world_id?: string; semantics?: string; detail?: string; [k: string]: unknown }[];
  trace?: RehearsalRow[]; contract_draft?: Record<string, unknown> | null; [k: string]: unknown;
}
export interface Approval {
  principal: string; role: Role; decision: 'approve' | 'deny'; bundle_digest: string; at: string;
  valid: boolean; invalid_reason?: string | null; note?: string | null;
}
export interface TimelineEntry { seq: number; at: string; kind: string; actor: string; summary: string; detail?: unknown; mode?: Mode | string }
export interface Clarification {
  id: string; question: string; asked_by: string; addressed_to_role: Role; status: 'open' | 'answered';
  answer?: string | null; at?: string; options?: string[]; assumption_id?: string | null;
}
export interface Checkpoint { step: string; status: string; input_digest: string; attempt: number; output_ref?: string | null; at: string }
export interface NextAction { id: string; label: string; role: Role | string; hint?: string }
export interface AuditView {
  audit_id: string; fixture_id: string; title: string; summary: string; synthetic: boolean;
  mode: Mode; mode_detail: string; state: string; revision: number; bundle_digest: string;
  contract: DecisionContract; inventory: ObservationSpec[]; candidates: CandidateQuery[];
  finding: Finding | null; repair: RepairReport | null;
  proposal: { status: string; candidate_ids: string[]; reason: string; contract_draft?: Record<string, unknown> | null };
  rehearsal: Rehearsal | null; approvals: Approval[];
  release: { receipt_id: string; change_request_id: string; at: string; bundle_digest: string } | null;
  superseded_release?: { receipt_id: string; change_request_id: string; at: string; bundle_digest: string; status: 'superseded'; reason: string } | null;
  faults: Record<string, string>; unavailable: string[]; clarifications: Clarification[];
  checkpoints: Checkpoint[]; timeline: TimelineEntry[]; next_action: NextAction | null;
  run?: { status: 'idle' | 'running' | 'paused' | 'finished' | 'failed'; started_at?: string | null; step?: string | null; error?: string | null } | null;
}
export interface EvidenceWorld {
  id: string; label: string; truth: Record<string, unknown>; obs: Record<string, ObsValue>; valid_actions: string[];
}
export interface Report {
  headline: string; verdict: string; blocker: string; proof_scope: string; next_owner_action: string;
  decision: string; replay_command: string; bundle_digest: string; generated_at: string; mode: string; limits: string[];
  [k: string]: unknown;
}
export interface Health {
  ok: boolean; schema_version: string;
  routes: { investigator: { mode: string; provider: string; model?: string | null; available: boolean; detail: string };
            trueforge: { available: boolean; detail: string } };
}

export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(status: number, message: string, detail?: unknown) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

export interface Session { principal: string; role: Role }

async function request<T>(session: Session, method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers: {
        'Content-Type': 'application/json',
        'X-Principal': session.principal,
        'X-Role': session.role,
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, 'The audit service is not reachable at this address.');
  }
  const text = await res.text();
  let data: unknown = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const detail = (data && typeof data === 'object' && 'detail' in (data as Record<string, unknown>))
      ? (data as Record<string, unknown>).detail : data;
    const msg = typeof detail === 'string' ? detail
      : (detail && typeof detail === 'object' && 'message' in (detail as Record<string, unknown>))
        ? String((detail as Record<string, unknown>).message) : `Request failed (${res.status})`;
    throw new ApiError(res.status, msg, detail);
  }
  return data as T;
}

export const api = {
  health: (s: Session) => request<Health>(s, 'GET', '/health'),
  listAudits: (s: Session) => request<AuditView[] | { audits: AuditView[] }>(s, 'GET', '/audits'),
  resetDemo: (s: Session) => request<AuditView>(s, 'POST', '/demo/reset'),
  audit: (s: Session, id: string) => request<AuditView>(s, 'GET', `/audits/${id}`),
  verify: (s: Session, id: string) => request<unknown>(s, 'POST', `/audits/${id}/verify`),
  investigate: (s: Session, id: string, mode?: Mode) => request<unknown>(s, 'POST', `/audits/${id}/investigate`, mode ? { mode } : {}),
  answer: (s: Session, id: string, cid: string, answer: string) =>
    request<unknown>(s, 'POST', `/audits/${id}/clarifications/${cid}/answer`, { answer }),
  setInventory: (s: Session, id: string, expected_revision: number, observation_id: string, in_inventory: boolean) =>
    request<unknown>(s, 'POST', `/audits/${id}/inventory`, { expected_revision, observation_id, in_inventory }),
  repairs: (s: Session, id: string) => request<RepairReport>(s, 'POST', `/audits/${id}/repairs`),
  rehearse: (s: Session, id: string, candidate_ids: string[]) =>
    request<Rehearsal>(s, 'POST', `/audits/${id}/rehearsals`, { candidate_ids }),
  fault: (s: Session, id: string, source_id: string, mode: 'timeout' | 'recover') =>
    request<unknown>(s, 'POST', `/audits/${id}/faults`, { source_id, mode }),
  approve: (s: Session, id: string, decision: 'approve' | 'deny', bundle_digest: string, note = '') =>
    request<unknown>(s, 'POST', `/audits/${id}/approvals`, { decision, bundle_digest, note }),
  release: (s: Session, id: string, idempotency_key: string) =>
    request<unknown>(s, 'POST', `/audits/${id}/release`, { idempotency_key }),
  evidence: (s: Session, id: string) => request<{ worlds: EvidenceWorld[] } | EvidenceWorld[]>(s, 'GET', `/audits/${id}/evidence`),
  report: (s: Session, id: string) => request<Report>(s, 'GET', `/audits/${id}/report`),
  bundle: async (s: Session, id: string): Promise<Blob> => {
    const data = await request<unknown>(s, 'GET', `/audits/${id}/bundle`);
    return new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  },
};
