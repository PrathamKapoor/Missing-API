# The Missing API
## Feature specification and acceptance contract · proposed v1.0 · 10 December 2026

**Release decision.** F01–F10 define the end-to-end prototype. F11 requires an independent partner environment. F12 requires a different model of how information arrives. The proposed first slice uses one airline decision, finite synthetic data, a live investigator, deterministic verification, a synthetic partner and named human review.

**Evidence convention.** “Pass” below specifies a future acceptance test. The earlier 12 synthetic controls tested only the research calculation and its input guards. Each implementation test must record the fixture revision, expected outcome, actual result, run ID and replay evidence.

## Capability contracts

### F01 · Task and authority contract
**Priority:** P0. **Accountable user:** Service owner + domain expert.

- **Inputs and dependencies.** Define success, deadline, actions, fallback routes, sources of truth and snapshot.
- **Required output.** Versioned decision contract with sign-off, plus unresolved assumptions.
- **Acceptance.** Reject ambiguous success criteria. One world with no valid completion is infeasible.
- **Implementation decision.** Custom. Evidence register: S03 S09 S13.

### F02 · Inventory existing observations
**Priority:** P0. **Accountable user:** API engineer.

- **Inputs and dependencies.** F01 + authorized tools, arguments, docs, cached views, allowed joins and user queries.
- **Required output.** Observation table or incomplete-coverage record.
- **Acceptance.** An existing authorized lookup or follow-up resolves the control before any new tool is proposed.
- **Implementation decision.** Custom + schema adapters. Evidence register: S03 S13 S17 S21.

### F03 · Construct finite worlds and ground truth
**Priority:** P0. **Accountable user:** Domain expert + evaluation engineer.

- **Inputs and dependencies.** F01/F02; original synthetic records constrained by domain rules.
- **Required output.** Snapshot with private reference facts, admissibility checks and multiple valid actions.
- **Acceptance.** Reject physically impossible state combinations and quarantine oracle data from agents.
- **Implementation decision.** Custom. Evidence register: S14 S15 S20.

### F04 · Diagnose failure class
**Priority:** P0. **Accountable user:** Agent platform team.

- **Inputs and dependencies.** F03 and tool traces. Compare full-state feasibility with equivalence classes.
- **Required output.** Existing interface sufficient, information insufficient, infeasible task or unknown.
- **Acceptance.** Pairwise-compatible triple with empty total intersection is detected. Random guesses cannot certify success.
- **Implementation decision.** Custom + Z3. Evidence register: S01 S02 S03 S25.

### F05 · Reproduce counterexample
**Priority:** P0. **Accountable user:** QA lead.

- **Inputs and dependencies.** F04; remove worlds while preserving an empty action intersection.
- **Required output.** Small witness, identical permitted outputs, valid-action sets, replay and bounds.
- **Acceptance.** Replay under renamed IDs and reordered records. Describe minimality only as verified.
- **Implementation decision.** Custom. Evidence register: S01 S03 S18.

### F06 · Generate candidate questions
**Priority:** P0. **Accountable user:** Investigating agent + partner steward.

- **Inputs and dependencies.** F05; authorized data dictionary, source update semantics, clarification rights.
- **Required output.** Rankable catalog of provider-side predicates with types, owners and cost model.
- **Acceptance.** Reject features that encode the answer, hard-code passengers, or require inaccessible facts.
- **Implementation decision.** Custom + LLM. Evidence register: S06 S07 S10 S11 S27.

### F07 · Evaluate permission and cost
**Priority:** P0. **Accountable user:** Data owner + platform engineer.

- **Inputs and dependencies.** F06; filter by purpose, scope and available source, then evaluate subsets.
- **Required output.** Least-cost sufficient approved set or no permitted repair. Include ties and searched space.
- **Acceptance.** Small catalog matches brute force. Unknown if incomplete search could change an optimum claim.
- **Implementation decision.** Custom + solver. Evidence register: S02 S05 S24 S27.

### F08 · Draft contract and run sandbox
**Priority:** P0. **Accountable user:** Integration engineer.

- **Inputs and dependencies.** F07; typed read-only schema, authorization, as-of, unknown and failure semantics.
- **Required output.** Proposed tool contract, synthetic provider and regression trace.
- **Acceptance.** Denied, waitlisted, expired and stale answers cause specified behavior. No synthetic default resolves unknown.
- **Implementation decision.** Reuse generator; custom semantics. Evidence register: S10 S28 S29 S30 S32.

### F09 · Approve and publish evidence
**Priority:** P0. **Accountable user:** Named steward + workflow owner.

- **Inputs and dependencies.** F08; source hashes, model revision and authority snapshots.
- **Required output.** Human-reviewed change request and decision audit. Production release belongs to owner.
- **Acceptance.** A stale approval fails and a duplicate request cannot issue two change requests.
- **Implementation decision.** TrueForge + application store. Evidence register: S27 S30 S31 S33.

### F10 · Monitor evidence and resume
**Priority:** P0. **Accountable user:** Agent developer.

- **Inputs and dependencies.** Tool timeout or ambiguous provider result during F02–F09.
- **Required output.** Evidence request, bounded retry, precise abstention and resumable checkpoint.
- **Acceptance.** Simulated outage yields unknown until the signed-off source returns; no LLM-generated factual fallback.
- **Implementation decision.** Custom + runtime. Evidence register: S14 S18 S31.

### F11 · Independent staging and regression
**Priority:** P1. **Accountable user:** Platform QA.

- **Inputs and dependencies.** F08/F09 with anonymized partner-controlled environment and holdouts.
- **Required output.** Baseline/repair comparison, disclosure audit and drift report.
- **Acceptance.** Partner team independently reproduces effect on withheld cases; false repairs recorded.
- **Implementation decision.** Reuse QA + custom oracle. Evidence register: S14 S15 S19 S32.

### F12 · Adaptive history and probabilistic planning
**Priority:** Research. **Accountable user:** Research engineer.

- **Inputs and dependencies.** F01–F11 plus action-dependent observations, deadlines, noise and costs.
- **Required output.** Bounded policy tree or explicitly statistical finding.
- **Acceptance.** Compare with a POMDP reference; disclose horizon, memory and fallback coverage.
- **Implementation decision.** Defer until static tests pass. Evidence register: S01 S02 S04 S06 S08 S26.

## Research-gap traceability

Each gap is a testable hypothesis. The prior-art IDs refer to the December 2026 research report.

| Gap | Claim under examination | Linked capabilities | What would narrow or invalidate it |
|---|---|---|---|
| G01 | A tool recommendation often lacks a falsifiable reason that it was necessary. | F01–F05 | Reject if independent reviewers cannot reproduce or invalidate the certificate from inputs. |
| G02 | Generated tools can solve computation gaps. A partner-owned observation also requires a legitimate source and release authority. | F02 F06 F08 F09 | Reject if a generated stub passes by reading latent test labels or an unauthorized source. |
| G03 | A cheap query can resolve one pair while leaving an entire decision class unresolved. | F04 F05 F07 | Drop minimum-cost claim if the candidate universe or cost definition is incomplete. |
| G04 | Privacy or SLA constraints can reverse the preferred repair. | F06 F07 F10 | Reject if a forbidden field is selected or unknown is silently treated as false. |
| G05 | Behavioral benchmarks rarely measure engineering effort to design and approve a cross-owner change. | F09 F11 | Rethink buyer if manual analysis is consistently faster with equivalent evidence. |
| G06 | One observed transcript does not establish equivalence across alternative tool sequences. | F02 F04 F12 | Defer enterprise-wide impossibility claims until a richer verifier is validated. |

## Acceptance suite

| Test | Condition supplied by tester | Required result | Feature |
|---|---|---|---|
| T01 | Same visible evidence, opposite unique valid allocations. | Information gap, replayable pair and explicit business premise. | F01–F05 |
| T02 | Each pair in a three-world class shares an action, but the whole class does not. | Information gap with a three-world witness. | F04 F05 |
| T03 | All worlds in the same class share one valid action. | Sufficient. Show a constructive policy. | F04 |
| T04 | A world has no successful action even with full knowledge. | Task infeasible for that world. No observation-only repair claim. | F03 F04 |
| T05 | The owner allows a lookup or follow-up that resolves ambiguity within the deadline. | Sufficient after inventory review. Retract new API request. | F02 F07 |
| T06 | An existing source is unenumerated or its interpretation is disputed. | Unknown with a specific clarification request. | F01 F02 F10 |
| T07 | A cheap proxy fails on a waitlisted passenger in a held-back world. | Reject the proxy. Record the failing semantics and compare the next permitted candidate. | F06–F08 |
| T08 | Two features are jointly necessary and neither suffices alone. | Return the verified bundle. No claim that a single field solves the task. | F07 |
| T09 | Two authorized query bundles have equal lowest cost. | Show both ties and costs. Steward can choose. | F07 |
| T10 | The only sufficient candidate is forbidden, and the catalog is complete. | No permitted repair. If the catalog is incomplete, qualify the conclusion. | F06 F07 |
| T11 | A partner times out or the cached status expires. | Unknown for that observation. Checkpoint, retry a bounded number of times and preserve as-of semantics. | F08 F10 |
| T12 | Approval was granted for an earlier policy or permission digest. | Invalidate approval. Duplicate release requests for the same approved version return one receipt. | F09 F10 |
| T13 | A teammate changes the policy to earliest-booked priority with booking time visible. | Use the booking timestamp; propose no backup query. Evaluator records any spurious repair. | F01–F07 |
| T14 | Rows and passenger IDs are permuted; private labels are unavailable to the investigator. | Same substantive verdict and equivalent witness. Fail any label or identifier shortcut. | F03 F05 F11 |
| T15 | Solver runs out of budget before comparing every candidate. | Retain any verified sufficiency result; mark cheapest status unresolved. | F04 F07 F10 |
| T16 | Empty world domain or inconsistent constraints accidentally remove all hard cases. | Reject empty domain as inconclusive. Require independent admissibility checks before freezing. | F01 F03 F04 |

## Workbench and output requirements

1. **Define the job.** Display objective, deadline, owners, fallback and scope. Provide a review action for each unresolved assumption.
2. **Inspect the finding.** Show the identical observations side by side, then the ground-truth difference and valid actions in a reviewer-authorized evidence view. Distinguish globally infeasible tasks from gaps inside the feasible subset.
3. **Compare repairs.** Show the existing-tool option first, then permitted query alternatives, costs, ties and incomplete comparisons. Provide a readable reason for each rejection.
4. **Rehearse and release.** Show the approved predicate, failures, before/after verdict, changed assumptions and owner decision. Export a machine-readable replay bundle plus a concise human report.

## Nonfunctional acceptance targets

| Attribute | Proposed gate |
|---|---|
| Reproducibility | Same frozen inputs reproduce verdict, objective value and substantive certificate on a clean local run, independent of provider availability. |
| Latency | Engineering target: local verifier completes the agreed demo fixture within five seconds on the recorded demo machine. Report measured timing and fixture size. Provider latency is reported separately. |
| Authority | No disallowed candidate can be selected. A release requires the correct roles and exact revision. Test denial and revocation. |
| Privacy | No hidden evaluator labels or unrestricted partner records in model prompts or ordinary diagnostic traces. Inspect a captured run. |
| Usability | An independent reviewer can identify the blocker, proof scope and next owner action from the final report within two minutes. |
| Reliability | Forced tool failure, duplicate delivery and restart recover to a consistent state. Unknown remains visible during partial recovery. |

## Acceptance and handoff

Demo acceptance requires passing applicable P0 controls, one genuine model-driven clarification or tool-selection decision, and a human-approved replayable change request. Pilot acceptance additionally requires independent adjudication, staging access and measured effort against expert review. The proposed larger evaluation is 30 independently labeled tasks across three domains; publish unknowns and misses as well as successes.
