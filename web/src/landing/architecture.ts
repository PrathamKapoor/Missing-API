// The service's components and the dependencies between them, with the file each one lives in.
// The components the hero reveals. Each one names the module that implements it; each dependency is a real call
// path in the service, described in one sentence.

export type NodeId =
  | 'inventory' | 'investigator' | 'verifier' | 'z3' | 'repair' | 'sandbox' | 'approvals' | 'store' | 'replay';

export interface ArchNode {
  id: NodeId;
  label: string;
  role: string;
  path: string;
  orbit: 0 | 1 | 2;
  /** Angle on its orbit at rest, in degrees. */
  angle: number;
  /** Position in the resolved diagram, as a fraction of the scene (wide, narrow). */
  wide: [number, number];
  narrow: [number, number];
}

export interface ArchEdge {
  from: NodeId;
  to: NodeId;
  sentence: string;
}

export const ORBITS = [
  { name: 'What the agent sees', lead: 'inventory' as NodeId },
  { name: 'What the checker proves', lead: 'verifier' as NodeId },
  { name: 'What people sign and replay', lead: 'approvals' as NodeId },
];

export const NODES: ArchNode[] = [
  { id: 'inventory', label: 'Inventory', role: 'Lookups the agent is allowed to call', path: 'missingapi/contract.py',
    orbit: 0, angle: 200, wide: [0.06, 0.5], narrow: [0.06, 0.1] },
  { id: 'investigator', label: 'Investigator', role: 'Gemini tool loop, or a recorded replay of one', path: 'missingapi/agent/loop.py',
    orbit: 0, angle: 20, wide: [0.06, 0.15], narrow: [0.94, 0.1] },
  { id: 'verifier', label: 'Verifier', role: 'Groups situations by what the agent sees', path: 'missingapi/verifier/core.py',
    orbit: 1, angle: 245, wide: [0.42, 0.5], narrow: [0.06, 0.32] },
  { id: 'z3', label: 'Z3 cross-check', role: 'Independent satisfiability check of the same finding', path: 'missingapi/verifier/smt.py',
    orbit: 1, angle: 125, wide: [0.42, 0.15], narrow: [0.94, 0.32] },
  { id: 'repair', label: 'Repair search', role: 'Cheapest permitted partner queries, ties and bounds', path: 'missingapi/verifier/repair.py',
    orbit: 1, angle: 5, wide: [0.66, 0.5], narrow: [0.06, 0.54] },
  { id: 'sandbox', label: 'Rehearsal', role: 'Synthetic partner with waitlisted and timed-out answers', path: 'missingapi/sandbox.py',
    orbit: 2, angle: 330, wide: [0.94, 0.5], narrow: [0.94, 0.54] },
  { id: 'approvals', label: 'Approvals', role: 'Two owners sign one bundle digest', path: 'missingapi/api/audit.py',
    orbit: 2, angle: 60, wide: [0.94, 0.85], narrow: [0.94, 0.76] },
  { id: 'store', label: 'Store', role: 'SQLite audit state and digest-named artifact files', path: 'missingapi/store.py',
    orbit: 2, angle: 150, wide: [0.66, 0.85], narrow: [0.06, 0.76] },
  { id: 'replay', label: 'Replay', role: 'Offline check of a frozen bundle', path: 'missingapi/replay.py',
    orbit: 2, angle: 235, wide: [0.42, 0.85], narrow: [0.06, 0.95] },
];

export const EDGES: ArchEdge[] = [
  { from: 'inventory', to: 'verifier',
    sentence: 'The verifier compares situations only through lookups in the inventory, so adding the existing interline lookup can turn a gap into enough information.' },
  { from: 'investigator', to: 'verifier',
    sentence: 'The investigator can ask the checker for a verdict but cannot write one: the finding comes from the verifier, never from the model.' },
  { from: 'verifier', to: 'z3',
    sentence: 'Each finding is rebuilt as a separate Z3 problem, and the workbench shows whether the two answers agree.' },
  { from: 'verifier', to: 'repair',
    sentence: 'The repair search adds permitted partner queries to the inventory and reruns the verifier on every subset, cheapest first.' },
  { from: 'repair', to: 'sandbox',
    sentence: 'The staged set is rehearsed against a synthetic partner that can answer waitlisted or time out, and approval stays closed unless the search lists that set as a cheapest one.' },
  { from: 'sandbox', to: 'approvals',
    sentence: 'Both owners approve the exact bundle digest; a change to policy, inventory or availability voids their approval.' },
  { from: 'approvals', to: 'store',
    sentence: 'Audit state and approvals live in SQLite; findings, rehearsals and bundles are saved as files named by their own digest.' },
  { from: 'store', to: 'replay',
    sentence: 'A downloaded bundle replays offline: exit 0 when it matches, exit 1 when anything in it was changed.' },
];

/** The dependency shown when a node is selected: its first outgoing edge, else its first incoming one. */
export function edgeFor(id: NodeId): ArchEdge {
  return EDGES.find((e) => e.from === id) ?? EDGES.find((e) => e.to === id)!;
}

/** Where the case sits once the diagram is shown (wide, narrow). */
export const DECISION_POS = { wide: [0.06, 0.85] as [number, number], narrow: [0.94, 0.95] as [number, number] };
