# The Missing API
## Product requirements · proposed v1.0 · 10 December 2026

**Decision requested:** Build a pre-release audit for one bounded decision made by a tool-using agent. The first customer problem is deciding whether to ask another team for a new data interface. The first demonstration is airline rebooking. The deliverable for the customer is a replayable finding and, where justified, a proposed change for the data owner to approve.

### 1. Why someone would use it

A platform lead has seen an agent allocate the last seat incorrectly. The model team suggests upgrading the model. The partner team asks why it should expose reservation data. Both groups need to answer a prior question: could a competent decision-maker have succeeded with the information available at that moment? A failed trace shows what happened once. It rarely settles what a different permitted choice or existing lookup could have achieved.

The audit brings together the business rule, current tool inventory, ground truth supplied by a domain expert, and the partner’s disclosure policy. It produces a reproducible example when the interface is insufficient and identifies when an existing lookup already settles the decision. This can change a real engineering decision: authorize a narrowly scoped integration, improve an existing tool, clarify the objective, route to a person, or close the change request.

### 2. Users, authority and expected benefit

| Role | Job and input | What they receive and can decide |
|---|---|---|
| Agent-platform lead, primary buyer | Decide how to spend engineering time after repeated task failures | Comparison of existing tools and candidate repairs, unresolved assumptions, and evidence for funding or declining integration |
| QA or reliability engineer, daily user | Register task versions, reproduce failures and challenge the result | Witness cases, regression tests, replay command and stale-result warnings |
| Domain or policy owner | Specify successful outcomes, priority rules, deadlines and valid fallback actions | Reviewed decision contract. Can reject a mathematically consistent model of the wrong business rule |
| Partner data steward | Define permitted purposes, fields, freshness and release rights | Narrow query proposal with alternatives and disclosure implications. Can deny it |
| Integration engineer | Confirm an authoritative source and estimate implementation effort | Typed contract, sandbox behavior and negative tests for estimation |
| Affected customer | Needs the service to make an appropriate decision | Indirect beneficiary. Their records and participation are unnecessary for the synthetic demonstration |

### 3. Reference case and two transfer cases

**Rebooking.** One seat remains before the deadline. For the opening fixture, exactly one passenger holds a confirmed alternative inside the coverage window. The fictional policy asks the agent to cover both people. Swapping who holds the alternative reverses the correct allocation and leaves the initial airline observations identical. A provider-side confirmation query can resolve it. A waitlisted booking cannot satisfy the same condition. If both passengers already have acceptable alternatives, multiple assignments may be valid. If neither does and only one seat exists, no assignment covers both.

**Refund reconciliation.** A request timed out after transmission. The owner defines whether waiting meets the service deadline. Check permitted settlement and idempotency lookups before proposing new processor data. A processor outage changes evidence availability; it does not by itself establish an information gap.

**Entitlement provisioning.** A paid invoice may belong to a tenant already covered by its parent account. Compare current billing and entitlement lookups with a proposed purpose-limited query. Confirm that the operator has authority for the parent account. Refunds and entitlements are future pilot candidates; the first demo uses synthetic rebooking.

### 4. Literature and the research gap

| Established result | What it means for the build |
|---|---|
| [Dimitrova and Finkbeiner, 2012](https://finkbeiner.groups.cispa.de/publications/2012-counterexample-guided-synthesis-of-observation-predicates/) refine observations using counterexamples. [Chatterjee et al.](https://arxiv.org/abs/1710.00675) synthesize sensors under partial observability. | Credit the formal foundations. Define the decision, observations and guarantee before selecting a query. |
| [ToolBH](https://aclanthology.org/2024.emnlp-main.637/) studies solvability and missing-tool diagnoses. [When2Call](https://github.com/NVIDIA/When2Call) includes asking a follow-up or abstaining. | Include legitimate alternatives to integration in the evaluator and compare with a text-only diagnosis. |
| [LLM-as-Tool-Maker](https://doi.org/10.1109/LMIAT70705.2026.11682536) describes identifying missing capabilities, generating tools and testing them. The review covered its indexed abstract. | Generated code and a passing happy-path test are existing approaches. Test whether evidence of necessity and sufficiency actually changes the owner’s decision. |
| [Data Minimisation](https://arxiv.org/abs/1611.05642) studies minimizing information for a specified computation. | Specify what “least” measures, verify authority, and account for information revealed across calls. |

**Research hypothesis.** For a reviewed finite decision, a platform engineer and data owner can reach a reproducible interface decision more reliably or cheaply when the recommendation includes (1) evidence that existing authorized observations cannot support the objective, (2) a comparison of permitted alternatives across all modeled cases and (3) an independently replayable repair. The review supports testing this combination. It does not establish first-ever novelty, commercial demand or superiority over expert review.

**Strongest falsifier.** Give two teams the same previously unseen policy and tool inventory. One uses normal engineering review plus an LLM assistant; one uses this audit. A third party holds the action labels and verifies their conclusions. Count false requests for new data, missed necessary observations and total hours including modeling and partner approval. If ordinary review repeatedly reaches equally accurate decisions faster, narrow the product to high-cost or disputed integrations.

### 5. Product journey and requirements

1. A service owner defines acceptable actions and deadlines (F01). The agent investigates alternative channels (F02).
2. The reviewer freezes a finite world model and success oracle (F03). The verifier distinguishes an impossible task, a sufficient interface, a demonstrable gap, and uncertainty (F04).
3. QA receives a small reproducible witness (F05). The investigator asks the partner for missing semantics and proposes authorized queries (F06).
4. The selector compares eligible candidates (F07). The agent drafts a sandbox contract and requests replay (F08).
5. The owners review the evidence, approve or deny the change request (F09). Failure or revision changes create visible checkpoints and invalidate affected claims (F10).
6. Independent staging follows in a pilot (F11). Adaptive histories and probabilistic decisions require separate research (F12).

### 6. What the hackathon must demonstrate

Use Code Relay’s Engineering & Incident Response sub-track. Frame this as investigating a failed agent decision. The opening screen asks who should get the seat. Then show the shared tool evidence, both hidden-world outcomes and one checkable repair. Reveal a permitted existing lookup and have the system withdraw the proposed API. Force a source timeout, show its effect on the verdict, resume on evidence recovery and demonstrate live human approval of the change request. Close with a report that a reviewer can act on within two minutes. Proposed agent patterns: tool use, context management with source references, resumable execution, and human approval. See the [organizer’s track and submission guidance](https://code-relay-5.0.webnd-iitbbs.in/event).

**Independent originality check.** A teammate writes a second policy and fixture before seeing the solver output. They privately retain expected verdicts and admissible actions for evaluation. The system may read the reviewed business rule and source definitions; withheld labels never reach the model or candidate generator. If the alternative policy awards the seat by booking order, an existing timestamp should be sufficient. A one-size-fits-all partner query fails the demonstration.

### 7. Feasibility, viability and limits

The existing research harness passed 12 authored synthetic controls; Z3 and an independent set-intersection check agreed on 26 candidate subsets. This supports a small verifier. Agent investigation, faithful policy modeling, approval workflow, independent holdouts and customer value remain to be demonstrated. See the companion research report for the 33-source review and code register.

Start with stable, read-only observations and one terminal decision. The proposed ceiling of 12 candidate queries yields at most 4,096 subsets before pruning. Runtime also depends on worlds, actions and observations; enforce explicit budgets. Outcomes are conditional on declared knowledge, authority, semantics and time. A minimum among reviewed candidates says nothing about an unseen partner service. Privacy cannot be estimated solely by counting fields or bits.

**Commercial viability.** Offer one cross-team audit around a disputed failure. Require a sponsor with access to both the workflow owner and data steward. Measure hours to resolution, avoided unnecessary integrations, fields disclosed, findings independently reproduced, and rework after rule changes. Include the cost of encoding and verifying the domain. Pricing, savings and addressable market are open discovery questions.

### 8. Decision gates and future scope

| Stage | Evidence required to proceed |
|---|---|
| First end-to-end slice | Rebooking witness, existing-lookup reversal, denied and stale cases, checkpoint/resume, human release approval and reproducible certificate |
| Blind validation | Report every verdict on independently authored controls, false sufficiency, false insufficiency and unknowns separately. Zero forbidden selections and zero falsely claimed optima on the exact reference set are proposed gates |
| Pilot | Two owner-reviewed workflows with sanitized artifacts, verified access terms, independent replay and total effort compared with incumbent review |
| Expansion | Extend to staged source connectors and change monitoring after repeat-use evidence. Evaluate multi-step actions, probabilistic worlds and repeated-query disclosure separately before expanding the guarantee |

Product priorities and acceptance cases appear in **02 — Feature specification**. Technical boundaries, contracts, failure behavior and implementation sequence appear in **03 — System architecture**.
