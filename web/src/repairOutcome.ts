import type { AuditView, RepairReport, SubsetResult } from './api';

/**
 * What the verifier says a repair would change, read only from verified results for the same model digest.
 * Nothing here assumes a repair succeeds: with no verified result for this revision the answer is "awaiting".
 */
export type RepairOutcome =
  | { kind: 'awaiting'; reason: string }
  | { kind: 'verified'; before: string; after: string; note: string };

export function repairOutcome(view: AuditView, r: RepairReport, m: SubsetResult): RepairOutcome {
  const f = view.finding;
  if (!f || r.model_digest !== f.model_digest) {
    return { kind: 'awaiting', reason: 'The repair search ran on an earlier revision of the evidence.' };
  }
  const before = r.base_verdict;
  const down = m.candidates.filter((id) => view.unavailable.includes(id));
  if (down.length) {
    return { kind: 'verified', before, after: 'UNKNOWN', note: `Unknown while ${down.join(', ')} is not answering.` };
  }
  if (m.cross_check_agrees === false) {
    return { kind: 'verified', before, after: 'UNKNOWN', note: 'The independent cross-check disagrees, so the result is held as Unknown.' };
  }
  if (!m.sufficient) {
    return { kind: 'verified', before, after: 'INFORMATION_GAP', note: 'With this query the agent still cannot tell every situation apart.' };
  }
  const infeasible = f.infeasible.length;
  return {
    kind: 'verified',
    before,
    after: 'SUFFICIENT',
    note: infeasible
      ? `It tells apart every situation where some action works; ${infeasible} ${infeasible === 1 ? 'situation still needs' : 'situations still need'} the fallback route.`
      : 'It tells apart every pair of situations that need different actions.',
  };
}

/** "Cheapest" is only claimed when the search finished and optimality was verified. */
export function cheapestHeading(r: RepairReport): { title: string; caveat: string | null; proven: boolean } {
  const n = r.minimal.length;
  const proven = r.optimality === 'verified' && r.search.complete;
  if (proven) return { title: n > 1 ? `${n} equally cheap repairs` : 'Cheapest sufficient repair', caveat: null, proven };
  return {
    title: n > 1 ? `${n} lowest-cost repairs found` : 'Lowest-cost sufficient repair found',
    caveat: r.search.complete
      ? 'Optimality is unresolved, so this is not called the cheapest.'
      : 'The search stopped at its budget, so a cheaper repair may exist.',
    proven,
  };
}
