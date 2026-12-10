# The Missing API
## System architecture · proposed v1.0 · 10 December 2026

### 1. Operating model

Use one local service with separate modules for investigation, verification, authorization and replay. A browser workbench talks to a Python/FastAPI application; SQLite stores run state and a filesystem evidence directory stores immutable, content-addressed artifacts. A TrueForge investigator calls explicit tools across an application boundary. This stack is a proposed reversible design choice. The verifier can run from a CLI on a frozen bundle without a model, network or browser. Agent-facing components receive scoped evidence views; expected holdout answers stay with the evaluator.

```mermaid
flowchart TD
  UI["Engineer and owner workbench"] --> API["Audit service and role checks"]
  API --> Runs["SQLite run state and immutable artifacts"]
  API --> Agent["TrueForge investigator"]
  Agent --> Registry["Authorized source and tool registry"]
  Agent --> Checks["Verification jobs"]
  Registry --> Checks
  Checks --> Solver["Finite checker and exact selector"]
  Solver --> Replay["Independent replay and signed-off report"]
  Replay --> API
```

### 2. Responsibility boundaries

| Component | Responsibility and inputs | Output / authority |
|---|---|---|
| Contract registry | Accept objective, valid actions, deadlines, scope and sources from service owner | Versioned contract and approved model assumptions |
| Inventory adapter | Normalize available read-only calls, parameter domains, joins, clarification rights and freshness from a reviewed catalog | Complete observation table or explicit unsupported portion |
| Investigator | Plan evidence collection; choose relevant tools; clarify missing semantics; propose source-backed predicates and summarize outcomes | Draft candidates and requests. No authority to certify a result or grant access |
| Verifier service | Consume a frozen model and verified allowed-observation projection | Verdict, observation classes, witness and explored bounds |
| Candidate evaluator | Check owner permission and source availability, then compare candidate subsets under a declared objective | All tied minima for complete searches, or qualified partial result |
| Sandbox adapter | Compile a restricted predicate definition to a synthetic read-only service and validate types and status handling | Test traces and proposed contract diff. Avoid arbitrary generated code execution in the MVP |
| Review and release | Authenticate steward and service owner, validate expected revision and release intent | Disposition, immutable evidence receipt and idempotent change request |
| Evaluator | Independently score unseen cases and verify replay output | Evaluation report with provenance isolated from proposal generation |

### 3. Model, algorithm and verdict semantics

Freeze a nonempty finite set of admissible worlds W, a nonempty action domain, and a ground-truth set A(w) of policy-compliant successful actions for each world. Derive A(w) from reviewed rules or a domain-owned oracle. Define observation O(w) as the complete tuple of authorized read-only results for all in-scope queries, including modeled follow-ups and derivable joins. Only a documented exhaustive scope supports conclusive claims. World identifiers, row order, private labels and hidden truth cannot be features.

Group worlds by equal O. A policy that succeeds in every world exists exactly when each group C has a nonempty intersection of A(w) for all w in C. Pick any action from that intersection for a constructive policy. Empty intersection gives a witness group. Reduce it by removing members only while the intersection stays empty. Label the result inclusion-minimal after checking every remaining deletion. Pairwise tests alone miss the three-world case {A,B}, {B,C}, {A,C}.

| Condition | Contract result |
|---|---|
| Empty world set, uncertain objective, unsupported material operation, unbounded missing route or stale required evidence | UNKNOWN with reason and affected scope. An empty world set cannot certify sufficiency |
| A fully evidenced world has zero acceptable actions even with full information | TASK_INFEASIBLE for that world. Report scope-specific blockers independently; changing observations cannot repair this world |
| Every reviewed world is individually feasible and every observation class has a common action | SUFFICIENT with replayable policy; close the new-interface request |
| Individually feasible worlds in a reviewed scope have an indistinguishable class with no common action | INFORMATION_GAP with witness and admissibility evidence |
| No approved subset makes all classes sufficient, with complete candidate inventory and search | NO_PERMITTED_REPAIR for that catalog; retain underlying gap |
| Some approved subset is sufficient | REPAIR_FOUND. Attach score, ties and minimum claim only after exact search or certified lower bound. Timed-out optimization can retain verified sufficiency while marking optimality unknown |

For a mixed case, preserve the per-world infeasible witnesses and gap findings from the individually feasible subset. The top-level universal objective is infeasible if a certified full-state infeasible world exists. Unknown findings may coexist. Do not promote a partial scope to a whole-contract conclusion.

### 4. Candidate search and semantic validation

Require a provider-owned source, purpose and permitted output for every candidate. Reject target labels, profile identifiers used as shortcuts, undocumented data or authority, and fields derivable from existing permitted evidence as reasons for adding an API. An already-derivable field may still be considered separately as an ergonomic improvement.

For each permitted subset, append its observations, regroup worlds and run the intersection test. Stage one uses explicit enumeration with cost computed under a frozen nonnegative cost function. Return all tied lowest-cost subsets. Permission is a hard constraint. Latency, disclosure and operational burden stay separate dimensions unless the owner supplies a scalar objective. With incomparable costs report Pareto alternatives. A query that is accurate under repeated or correlated calls can still reveal more than its nominal output, which requires a steward’s review.

Use Z3 as an independent cross-check: introduce an action variable per world, constrain it to valid actions and require equality within each observation class. Compare the SMT result to the explicit reference. On disagreement mark UNKNOWN with both artifacts. Static exhaustive enumeration costs up to 2^n subset evaluations, each visiting worlds and intersecting action sets. Cap candidates at 12 initially; instrument wall-clock time and data sizes, and return scope limits when budgets are exceeded.

### 5. Persisted records and interfaces

| Record | Minimum fields |
|---|---|
| DecisionContract | contract_id, revision, objective, deadlines, action domain, policy source anchors, owner, approved assumptions |
| ObservationSpec | tool and argument domain, source, allowed role and purpose, status vocabulary, freshness, timestamp and completeness |
| WorldModel | snapshot hash, admissibility rule, finite attributes, public projections, restricted truth references, valid-action oracle revision |
| CandidateQuery | candidate_id, provider, reviewed derivation, input/output schema, authority, disclosure and cost references, validity window |
| Finding | run_id, revision digests, verdict, feasible actions or witness, covered classes, search completeness, counterexample replay |
| Approval and release | principal, role, decision, exact bundle digest, time, idempotency key, destination, release receipt |
| Checkpoint | run_id, step, input digest, tool attempt, accepted output reference, terminal/retry status |

Proposed HTTP contracts: POST /audits creates a draft under an idempotency key; PUT /audits/{id}/contract stages a revision with optimistic concurrency; POST /audits/{id}/verify freezes inputs and schedules a job; GET /audits/{id}/findings returns verdicts with scope; POST /audits/{id}/candidates stages proposals; POST /audits/{id}/rehearsals returns replay and diff; POST /audits/{id}/approvals accepts an explicit digest and decision; POST /audits/{id}/release returns the existing receipt on duplicate submission. Use 409 for stale revisions, 403 for denied authority and 422 for invalid contracts. Shared status types and JSON-schema version are part of each artifact.

The sandbox partner query accepts passenger_ref, coverage_deadline, as_of and purpose. It returns status in {confirmed, unconfirmed, unknown}, source_revision, observed_at and expires_at. An expired or unavailable answer is unknown. Only a partner-approved semantic rule may classify waitlisted or canceled reservations. Business decisions belong to the policy; the partner predicate supplies an observation, never the recommended recipient of the last seat.

### 6. Agent execution, approvals and recovery

Use [TrueForge](https://github.com/truefoundry/trueforge/blob/main/docs/key-features/overview.mdx) for the live tool loop, clarification, context controls and human approval. Expose narrow operations to inspect the inventory, request an owner decision, run the checker, draft a query and rehearse it. Load only relevant source spans with IDs. Persist the canonical record outside model context. Select the model after testing structured proposals on held-out tasks. An optional [TrueFoundry AI Gateway](https://www.truefoundry.com/ai-gateway) can enforce model budgets and provider selection.

Lifecycle: draft → awaiting domain review → frozen → investigating → verified → rehearsed → awaiting release approval → released. Denial returns the draft to investigation or closes it with a scoped no-repair disposition. An unchanged input retry resumes the accepted checkpoint. Any change to policy, authority, source or data hash supersedes affected findings, rehearsals and approvals. Release and receipt creation use one transaction with a unique idempotency key. When an external send has an uncertain outcome, reconcile the destination receipt before retrying.

The runtime records tool outcome, attempt, duration and revision references. Raw hidden truth is kept out of model prompts and normal traces. An audit log alone is not proof of completeness; the certificate includes scope and an independent replay. Production access requires separate role integration, tenancy isolation, retention and repeated-query review. For the hackathon use local synthetic records, separate evaluator data, temporary role-specific sessions and no live partner writes.

### 7. Build order and exit evidence

| Increment | Build surface | Demonstrable exit |
|---|---|---|
| A. Reference boundary | Typed fixture and observation table, explicit checker, solver cross-check, golden cases | Deterministic replay detects disjoint pairs and the pairwise-compatible triple; handles empty domains, mixed outcomes and uncertainty |
| B. Agent investigation | Registry tools, source-linked candidate proposals, owner clarification, candidate search | Live investigator produces a candidate from an authorized catalog; existing-lookup reveal withdraws the proposal |
| C. Review and rehearsal | Sandbox predicate adapter, guard tests, review UI, checkpoints and release receipt | Wrong proxy fails, timeout resumes, denied/stale approval blocks release; retry produces one receipt |
| D. Independent challenge | Teammate-authored policy, hidden labels, separate evaluator and baseline | Replay on a fresh snapshot and report every prediction including unknown; include failures in the two-minute decision report |
| E. Pilot | Steward-reviewed connectors and staging observations | Compare end-to-end effort and accuracy with current QA before extending scope |

The first implementation decision is the boundary of the decision contract: who supplies authoritative success rules, which queries are legally and operationally available within the deadline, and who can attest completeness. If the team cannot answer these on a fixture, the correct architecture output is a clarification request.
