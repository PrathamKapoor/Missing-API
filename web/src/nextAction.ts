import type { AuditView, Role } from './api';

export type Stage = 'case' | 'investigation' | 'finding' | 'repairs' | 'approval' | 'report';
export type NextAction = NonNullable<AuditView['next_action']>;
export type NextRun = 'investigate' | 'repairs' | 'rehearse' | 'release' | 'verify';
export interface NextCta { label: string; kind: 'switch-role' | 'run' | 'open'; stage: Stage; runs?: NextRun; role?: Role }

const ROLES: Role[] = ['investigator', 'service_owner', 'partner_steward', 'qa'];
const SHORT_ROLE: Record<Role, string> = {
  investigator: 'investigator',
  service_owner: 'service owner',
  partner_steward: 'partner data steward',
  qa: 'QA engineer',
  evaluator: 'evaluator',
};

export function stageForAction(id: string): Stage {
  if (/answer|clarif|investigat|resume|recover/.test(id)) return 'investigation';
  if (/verify|finding|checker/.test(id)) return 'finding';
  if (/repair|reveal|inventory|compare|withdraw/.test(id)) return 'repairs';
  if (/rehears|approv|release|deny/.test(id)) return 'approval';
  if (/report/.test(id)) return 'report';
  return 'case';
}

const OPEN_LABEL: Record<Stage, string> = {
  case: 'Open the decision',
  investigation: 'Open the investigation',
  finding: 'Open the evidence',
  repairs: 'Open the repairs',
  approval: 'Review change request',
  report: 'Open the report',
};

/**
 * What the next-step button does, in the same order as its click handler, so the label always names the action.
 * "Approve this bundle" is never produced here: only the control that records an approval says that.
 */
export function nextStepCta(next: NextAction, role: Role, view: AuditView): NextCta {
  const stage = stageForAction(next.id);
  const needs = ROLES.includes(next.role as Role) && next.role !== role ? (next.role as Role) : null;
  if (needs) return { kind: 'switch-role', label: `Act as ${SHORT_ROLE[needs]}`, stage, role: needs };
  if (/investigat|resume/.test(next.id)) {
    const started = view.timeline.some((t) => t.kind.includes('agent') || t.kind.includes('tool'));
    return { kind: 'run', runs: 'investigate', stage: 'investigation', label: started ? 'Resume the investigation' : 'Run the investigation' };
  }
  if (/repair|compare/.test(next.id) && !view.repair) return { kind: 'run', runs: 'repairs', stage: 'repairs', label: 'Compare the repairs' };
  if (/rehears/.test(next.id) && view.repair?.minimal?.[0]) return { kind: 'run', runs: 'rehearse', stage: 'approval', label: 'Rehearse the cheapest repair' };
  if (/^release/.test(next.id) && !view.release) return { kind: 'run', runs: 'release', stage: 'approval', label: 'Send the release request' };
  if (/verify|checker/.test(next.id) && !view.finding) return { kind: 'run', runs: 'verify', stage: 'finding', label: 'Run the checker' };
  const label = next.id === 'answer_clarification' ? 'Open the question' : OPEN_LABEL[stage];
  return { kind: 'open', label, stage };
}
