// Entry routing without a router library. "/" is the landing page; "/workbench" is the audit workbench, whose
// steps stay in the hash (#case … #report). Links saved before the landing page existed ("/#approval") still open
// the same workbench step.
export const WORKBENCH_PATH = '/workbench';
export const JUDGE_PATH = '/judge';
const STEPS = ['case', 'investigation', 'finding', 'repairs', 'approval', 'report'];

export type View = 'landing' | 'workbench' | 'judge';

export function resolveView(location: Pick<Location, 'pathname' | 'hash'> = window.location): View {
  const path = location.pathname.replace(/\/+$/, '') || '/';
  if (path === WORKBENCH_PATH || path.startsWith(`${WORKBENCH_PATH}/`)) return 'workbench';
  if (path === JUDGE_PATH) return 'judge';
  if (path === '/' && STEPS.includes(location.hash.replace('#', ''))) {
    window.history.replaceState(null, '', `${WORKBENCH_PATH}${location.hash}`);
    return 'workbench';
  }
  return 'landing';
}
