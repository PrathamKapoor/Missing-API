// Copy for the landing page. Every fact comes from the README, the fixtures (lastSeatCase.json, written by
// `python -m missingapi.landing --write`) or architecture.ts. Nothing here is a customer, a price, a quote or a
// statistic that the product does not report itself.
import caseData from "./lastSeatCase.json";

export const CASE = caseData;

/** The workbench is served by the Missing API app at /workbench. It is NOT a route in this checkout. */
export const WORKBENCH = "/workbench";
export const JUDGE = "/judge";
export const REPO = "https://github.com/PrathamKapoor/Missing-API";
export const README = `${REPO}#readme`;
export const readme = (anchor: string) => `${REPO}#${anchor}`;

/** README "The product loop", condensed into the five-state showcase (steps 1–5). */
export const LOOP = [
  {
    label: "Frame the decision",
    lead: "Frame the decision.",
    text: "The contract names the actions, the policy, the authorized lookups and the possible situations.",
  },
  {
    label: "Investigate",
    lead: "Investigate.",
    text: "It asks an owner when a meaning is unclear. It can request a check but cannot write a verdict.",
  },
  {
    label: "Find the gap",
    lead: "Find the gap.",
    text: "The verifier groups situations by what the tools return. Z3 checks the same finding independently.",
  },
  {
    label: "Compare repairs",
    lead: "Compare repairs.",
    text: "Existing lookups first, then permitted partner queries, cheapest first, with every rejection recorded.",
  },
  {
    label: "Rehearse and approve",
    lead: "Rehearse and approve.",
    text: "The cheapest set runs against a synthetic partner; two owners approve one bundle digest.",
  },
] as const;

/** Replay CLI (README "Reproduce the results"). Output lines are the documented expected output. */
export const REPLAY = {
  verify: ".\\.venv\\Scripts\\python -m missingapi.replay verify fixtures/airline_last_seat.json",
  repairs: ".\\.venv\\Scripts\\python -m missingapi.replay repairs fixtures/airline_last_seat.json",
  check: ".\\.venv\\Scripts\\python -m missingapi.replay check replay-check/bundle.json",
  verifyOut: "INFORMATION_GAP The agent's tools return the same results in 2 situations that need different actions.",
  repairsOut: ["REPAIR_FOUND Additional permitted observations settle every feasible case.", "cq_backup_confirmed 3.0 verified"],
  checkOk: ["finding match", "repair match"],
  checkTampered: "finding mismatch verdict",
  serve: "python -m missingapi.serve",
  runWin: ".\\scripts\\run.ps1 -Reset",
  runPosix: "./scripts/run.sh --reset-demo",
};

/** Results the checker, repair search and replay report (README + lastSeatCase.json). */
export const VERDICTS = [
  {
    name: "INFORMATION_GAP",
    by: "verifier",
    role: "The agent's tools cannot tell the situations apart",
    feature: "Information gap",
    featureText: "Comes with the smallest conflicting example.",
    output: "replay verify",
    outputText: CASE.verdicts.agent_tools_headline,
    quote: ["The agent's tools return ", "the same results in 2 situations", " that need different actions."],
  },
  {
    name: "SUFFICIENT",
    by: "verifier",
    role: "Each situation looks different to the agent",
    feature: "Enough information",
    featureText: "Holds once the interline lookup is added.",
    output: "Checker with the interline view",
    outputText: "Each situation now looks different to the agent. The new partner query is withdrawn.",
    quote: ["Each situation now ", "looks different to the agent", ". The new partner query is withdrawn."],
  },
  {
    name: "REPAIR_FOUND",
    by: "repair search",
    role: "A permitted query settles every case",
    feature: "Repair search",
    featureText: "Cheapest first, with ties and optimality.",
    output: "replay repairs",
    outputText: "cq_backup_confirmed 3.0 verified",
    quote: ["Additional ", "permitted observations settle", " every feasible case."],
  },
  {
    name: "Unknown",
    by: "contract",
    role: "A timed-out or expired answer is never guessed",
    feature: "Unknown stays Unknown",
    featureText: "A silent source is never \u201cno repair\u201d.",
    output: "missingapi/contract.py",
    outputText: "Shared schemas (version 1.0.0) and the meaning of unknown values.",
    quote: ["A timed-out or expired answer is ", "never replaced by a guess", "."],
  },
  {
    name: "Withdrawn",
    by: "workbench",
    role: "Its own proposal, once the interline lookup settles it",
    feature: "Release or withdraw",
    featureText: "The earlier release is marked superseded.",
    output: CASE.as5.id,
    outputText: CASE.as5.text,
    quote: ["The withdrawal ", "depends on assumption AS-5", "."],
  },
  {
    name: "exit 0",
    by: "replay check",
    role: "A downloaded bundle matches",
    feature: "Offline replay",
    featureText: "Every finding replays from a frozen file.",
    output: "replay check",
    outputText: "finding match · repair match",
    quote: ["A downloaded bundle ", "replays offline", ": exit 0 when it matches."],
  },
  {
    name: "exit 1",
    by: "replay check",
    role: "Anything in the bundle was changed",
    feature: "Tamper rejection",
    featureText: "The check fails on any changed field.",
    output: "replay check tampered.json",
    outputText: "finding mismatch verdict",
    quote: ["Exit 1 when ", "anything in it was changed", "."],
  },
];

/** README "What the result means, and where it stops". */
export const LIMITS = [
  "A verdict holds for the declared situations, the listed lookups and the candidate catalog.",
  "\u201cCheapest\u201d means cheapest among the authorized candidates that were searched, under costs the owner declared.",
  "It says nothing about partner services outside the catalog.",
  "The withdrawal depends on assumption AS-5; fixtures/airline_interline_lag.json shows the gap returning when the view lags.",
  "TrueForge is not installed here, so the workbench reports it as unavailable and never claims to use it.",
  "The 12 research controls and 26 subset checks in the planning documents are earlier research, not results of this build.",
];
