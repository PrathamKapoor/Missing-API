/* Line icons for the component cards: 24px grid, 1.75 stroke, round joins, drawn for this page. */
import type { ReactNode } from "react";

export type ModuleIcon =
  | "inventory"
  | "investigator"
  | "recorded"
  | "live"
  | "verifier"
  | "z3"
  | "repair"
  | "sandbox"
  | "approvals"
  | "store"
  | "replay"
  | "browser"
  | "server"
  | "statemachine";

const PATHS: Record<ModuleIcon, ReactNode> = {
  // a list of permitted lookups: rows with key dots
  inventory: (
    <>
      <rect x="3.5" y="4" width="17" height="16" rx="3" />
      <path d="M7.5 9h.01M11 9h5.5M7.5 12h.01M11 12h5.5M7.5 15h.01M11 15h3.5" />
    </>
  ),
  // a magnifier over a small decision fork
  investigator: (
    <>
      <circle cx="10.5" cy="10.5" r="6" />
      <path d="M15 15l5 5M8.5 12.5l2-2.5 2 2.5M10.5 10V8" />
    </>
  ),
  // a tape reel: a recorded run
  recorded: (
    <>
      <circle cx="7.5" cy="12" r="3.5" />
      <circle cx="16.5" cy="12" r="3.5" />
      <path d="M7.5 15.5h9M7.5 12h.01M16.5 12h.01" />
    </>
  ),
  // a spark: a live model call
  live: (
    <>
      <path d="M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9L12 17.5l-1.9-5.1L5 10.5l5.1-1.9z" />
      <path d="M18.5 16.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z" />
    </>
  ),
  // a shield with a check
  verifier: (
    <>
      <path d="M12 3.5l7 2.6v5.4c0 4.3-2.9 7.6-7 9-4.1-1.4-7-4.7-7-9V6.1z" />
      <path d="M8.8 12.2l2.2 2.2 4.4-4.6" />
    </>
  ),
  // two overlapping sets: an independent satisfiability check
  z3: (
    <>
      <circle cx="9" cy="12" r="5.5" />
      <circle cx="15" cy="12" r="5.5" />
      <path d="M12 7.6v8.8" />
    </>
  ),
  // a wrench over a cost mark
  repair: (
    <>
      <path d="M14.7 6.3a4 4 0 0 0-5.2 5.2L4 17l3 3 5.5-5.5a4 4 0 0 0 5.2-5.2l-2.4 2.4-2.6-.4-.4-2.6z" />
    </>
  ),
  // a flask: a rehearsal against a synthetic partner
  sandbox: (
    <>
      <path d="M9.5 3.5h5M10.5 3.5v5.2L5.4 17.6A2 2 0 0 0 7.1 20.5h9.8a2 2 0 0 0 1.7-2.9L13.5 8.7V3.5" />
      <path d="M7.6 14.5h8.8" />
    </>
  ),
  // a document with two signature strokes
  approvals: (
    <>
      <path d="M6.5 3.5h8l3.5 3.5v13.5h-11.5z" />
      <path d="M14.5 3.5V7H18M9 13.5c1-1.2 1.8-1.2 2.4 0s1.4 1.2 2.4 0M9 17h6" />
    </>
  ),
  // a database cylinder
  store: (
    <>
      <ellipse cx="12" cy="6" rx="7" ry="2.5" />
      <path d="M5 6v12c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5V6M5 12c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5" />
    </>
  ),
  // a counter-clockwise arrow around a dot
  replay: (
    <>
      <path d="M4.5 12a7.5 7.5 0 1 0 2.2-5.3L4.5 9" />
      <path d="M4.5 4.5V9H9M12 12h.01" />
    </>
  ),
  // a browser window
  browser: (
    <>
      <rect x="3.5" y="4.5" width="17" height="15" rx="2.5" />
      <path d="M3.5 9h17M6.5 6.8h.01M8.8 6.8h.01" />
    </>
  ),
  // stacked servers
  server: (
    <>
      <rect x="4" y="4" width="16" height="7" rx="2" />
      <rect x="4" y="13" width="16" height="7" rx="2" />
      <path d="M7.5 7.5h.01M7.5 16.5h.01M11 7.5h5M11 16.5h5" />
    </>
  ),
  // three states and their transitions
  statemachine: (
    <>
      <circle cx="6" cy="6.5" r="2.5" />
      <circle cx="18" cy="6.5" r="2.5" />
      <circle cx="12" cy="17.5" r="2.5" />
      <path d="M8.5 6.5h7M16.8 8.7l-3.6 6.5M10.8 15.2L7.2 8.7" />
    </>
  ),
};

export function ModuleGlyph({ name }: { name: ModuleIcon }) {
  return (
    <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      {PATHS[name]}
    </svg>
  );
}
