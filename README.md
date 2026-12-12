# The Missing API

**When an AI agent makes a mistake, could it have known better?**

The Missing API helps engineers investigate a disputed AI decision. It finds situations where the agent saw the same
evidence but needed to take different actions. It then tests which permitted lookup would have resolved the
uncertainty.

**In the airline example, the team can withdraw a proposed integration because an existing lookup settles all four
reviewed situations while its data is current.**

[Try the walkthrough](https://missingapi.mpst.me/judge) · [Run it locally](#run-it-locally) ·
[Reproduce the results](#reproduce-the-reported-results) · [Open the workbench](https://missingapi.mpst.me/workbench)

<img src="docs/assets/home-hero.webp" alt="The Missing API homepage. The headline 'Could the agent have known?' sits over seven crimson diagonal strokes on black, with a 'Try the walkthrough' button, an 'Open workbench' link and the note 'Recorded mode by default · no API key'." width="100%" />

The hosted demo at [missingapi.mpst.me](https://missingapi.mpst.me) runs in recorded mode and never calls a paid model.
Every case is synthetic: the airlines, passengers, payments and policies are fictional. The walkthrough is stateless.
The workbench uses private, short-lived snapshots so that a different function instance can continue the same
investigation. Use the same browser and domain. Export the evidence bundle before leaving the demo.

## The incident

An airline's rebooking agent has one seat left on flight NV 417 and two disrupted passengers who both need it. The
right choice depends on which passenger already holds a confirmed seat on a partner airline, and the agent's tools
cannot see partner bookings. It guesses, and in one of the two possible situations it guesses wrong. The team's first
instinct is to request a new partner API. The question this project answers is whether that is necessary, or whether
a lookup the airline already licenses would have been enough.

The Missing API is built for the people who have to settle that kind of dispute:

- **the engineer** who investigates why an agent decided as it did and opens the audit;
- **the data owner** who confirms what a source means or answers the investigator's question;
- **the service owner and partner data steward** who approve, or refuse, any change to what the agent may use.

The project was built for the Engineering & Incident Response sub-track of Code Relay 5.0, AI & Automation, in
association with TrueFoundry, by Pratham Kapoor (NMIMS Mumbai) and Prashasti Singh (IIT (BHU) Varanasi).

## Why this is useful

Three questions come up after an agent makes a bad call, and each needs a different tool:

| Question | Typical approach |
|---|---|
| What happened in this run? | Trace reconstruction of prompts, tool calls and responses, as in [Langfuse observability](https://langfuse.com/docs/observability/overview). |
| Does the agent do well on examples? | Example-based evaluation of outputs and tool calls against references or criteria, as in [LangSmith evaluation](https://docs.langchain.com/langsmith/evaluation-types). |
| Could any agent have decided correctly with the evidence it was allowed to see? | Decision sufficiency: compare every modelled situation that produces the same tool results and check whether one action is right in all of them. This repository. |

The three are complementary. When two situations return identical permitted evidence but need opposite actions, a
better prompt cannot separate them in the reviewed cases; only new, permitted evidence can. The Missing API finds those
situations and tests the least costly permitted way to tell them apart.

## Try the airline case

Two disrupted passengers, Ines Moreau and Tomas Reyes, need the last seat on flight NV 417. Each must hold a seat
departing before the 18:00 coverage deadline, and a confirmed seat on the partner airline, Coastline Air, counts. Swap who holds that backup and the
correct assignment flips, yet everything the agent can look up stays the same: the seat count, both disruption
statuses, both loyalty tiers and who booked first.

The two-minute walkthrough at [`/judge`](https://missingapi.mpst.me/judge) computes every verdict on request:

1. **Choose a passenger.** Click **Give it to Ines Moreau** or **Give it to Tomas Reyes**. Your choice works in one
   situation and fails in another that looks identical to the agent.
2. **See the conflict.** The verifier reports an *information gap*: two situations (the smallest conflicting example)
   among the four modelled ones return the same results and need different actions.
3. **Add the existing lookup.** Click **Add the existing lookup**. The airline already licenses an interline booking
   lookup, its GDS view of partner segments. With it, every one of the four situations has one right answer and the
   proposed new partner API is withdrawn.
4. **Test a stale lookup.** Click **Test a stale lookup**. When the interline view lags behind the partner, a
   cancelled booking can still look confirmed and the gap returns.

<img src="docs/assets/judge-current.webp" alt="Walkthrough step 2, 'With the existing lookup, every situation has one right answer'. An 'Enough information' verdict, computed now, says the agent's tools identify a successful action in 4 reviewed situations, Z3 agrees. A table shows each of the four situations, what the lookup shows and the correct seat assignment. Below, 'No new API needed: the change request is withdrawn', with the reviewed assumption AS-5 that each result is at most 120 seconds old." width="100%" />

*With the existing interline lookup the verifier finds one correct action in all four situations and withdraws the
request for a new partner API.*

The withdrawal rests on assumption **AS-5**: Northvale's GDS interline view shows Coastline's current confirmed,
waitlisted and cancelled status at decision time. That is a reviewed assumption recorded in the case file, not
something the verifier computes. The lookup itself declares that its answers may be up to 120 seconds old, so a
result inside that limit is not automatically current: in the stale test the view is 90 seconds behind and already
wrong. A lookup existing is also not the same as
permission to use it: the walkthrough adds a lookup the airline already licenses, and the workbench asks the data
owners to approve any change to the agent's inventory.

<img src="docs/assets/judge-stale.webp" alt="Walkthrough step 3, 'When the lookup is stale, the gap comes back'. An 'Information gap' verdict says the agent's tools return the same results in 2 situations that need different actions. In one situation the interline view is 90 seconds behind and still shows a cancelled booking as confirmed. The withdrawal no longer holds and assumption AS-5 is rejected." width="100%" />

*A stale lookup reverses the result: 90 seconds behind, the view still shows a cancelled partner booking as confirmed
and the information gap returns.*

<details>
<summary>The same walkthrough on a 390-pixel phone</summary>

<img src="docs/assets/judge-mobile.webp" alt="The walkthrough on a phone, 390 pixels wide: the card 'But Northvale already has a lookup for this' with its button now reading Lookup added, followed by step 2, 'With the existing lookup, every situation has one right answer', and an Enough information verdict for 4 reviewed situations, Z3 agrees." width="320" />

</details>

The full investigation runs in the **workbench** at `/workbench`; [run it locally](#run-it-locally) for a reliable
session. Choose a role
under **Acting as**, then follow the **Next step** bar: the investigator starts the case, the partner data steward
answers one question, the service owner compares repairs, and both owners approve or refuse the result.

<img src="docs/assets/workbench-situations.webp" alt="The workbench 'What the agent could see' screen. An information-gap banner says the agent's tools return the same results in 2 situations that need different actions. The four tool results are identical in all four situations; a table lists each situation's Coastline backups, hidden from the agent, and the action that works. Situations 1 and 2 are marked as the smallest example." width="100%" />

*The workbench lists what the agent's tools return, identical in all four situations, beside the hidden fact that
decides the right action.*

**Other cases.** A refund request to a payment processor times out. The refund may already have settled, or the
request may never have arrived; retrying could pay twice and doing nothing could leave the customer unpaid. The
homepage refund example calls the same service on the synthetic
[`refund_reconciliation`](fixtures/independent/refund_reconciliation.json) case through `GET /api/judge/refund`:
a hidden ledger leaves an information gap, an authorised ledger lookup is sufficient, and a modelled ledger outage
returns Unknown. A release case is imported offline from a policy file and a spreadsheet of situations
(`examples/release`). The parcel and access stories on the homepage are illustrations only; the verifier does not run
on them.

<img src="docs/assets/home-refund-fork.webp" alt="The homepage refund example, 'Would you retry the refund?'. A line from 'Refund sent to the processor' meets a Timeout node and forks into 'Already paid: retrying could pay twice' and 'Never received: doing nothing could leave the customer unpaid'. After 'Check settlement', a dotted settlement-ledger line crosses both branches and the result reads: computed by the verifier on this synthetic case, without the ledger information gap, with the authorised ledger lookup sufficient, Z3 agrees; modelled ledger outage unknown." width="100%" />

*On the homepage, the refund fork shows the verifier's computed results for a hidden ledger, an authorised lookup and
a modelled outage.*

## How the investigation works

One investigator chooses tools; deterministic code checks every finding. The workbench follows six stages:

| Stage | What a person does | What the system does |
|---|---|---|
| 1. Open the case | An engineer, acting as investigator, opens a synthetic decision and clicks **Start investigation**. Cases come from the published fixtures or an offline CSV import; there is no free-form incident editor. | Loads the decision contract: the question, the allowed actions, the policy and the authorised tool inventory. |
| 2. Inspect the tools | The partner data steward answers the investigator's question, for example by clicking **Confirmed**. | The investigator calls only listed lookups. When a result is ambiguous it pauses and asks the owner; the answer is saved with the audit and the run resumes from its checkpoint. |
| 3. Verify the evidence | The service owner reads **What the agent could see**. | The verifier groups situations by what the agent observes and checks each group for a common valid action. Z3 checks the same finding independently. |
| 4. Test a fix | The service owner clicks **Compare the permitted repairs**. | Repair search tries existing tools first, then permitted partner queries in order of declared cost, and rehearses the best one against a synthetic partner. |
| 5. Request approval if needed | The service owner and the partner data steward each click **Approve this bundle**, or decline. | A simulated release needs both approvals of the same bundle digest. If an existing lookup settles the case, the request is withdrawn instead and any earlier release is marked superseded. |
| 6. Deliver the report | A reviewer downloads the bundle. | The report names the conflicting situations, the missing fact, the cheapest permitted fix, and the condition that would reverse it. The bundle replays offline. |

The walkthrough is designed to take about two minutes; that has not been measured with first-time reviewers.

## Agent behaviour and safeguards

| Pattern | Implementation | Failure it prevents | Evidence |
|---|---|---|---|
| Tool use | The investigator may call only lookups in the authorised inventory for its role ([`contract.py`](missingapi/contract.py), [`agent/loop.py`](missingapi/agent/loop.py)). | Requesting data the agent is not permitted to see. | [`tests/agent`](tests/agent) |
| Saved clarification | An owner's answer is stored with the audit; a resumed run reuses it instead of asking again. This memory is per audit, not learning across investigations. | Asking the same question twice, or guessing a field's meaning. | [`tests/api`](tests/api) |
| Long-running execution | A run pauses at a checkpoint when a source times out and records Unknown. After the source returns, the investigation is resumed and the same run continues. | Treating silence as a fact. | [`scripts/refund_drill.py`](scripts/refund_drill.py) |
| Human approval | The service owner and partner data steward must both approve the same bundle digest before a simulated release. A change to policy, permissions or inventory voids earlier approvals. | The agent releasing its own change request. | [`e2e/test_journey.py`](e2e/test_journey.py) |
| Context management | Before each model call the request is measured as compact UTF-8 JSON and capped at 65,536 bytes. Older read-only tool exchanges are omitted in whole pairs with an explicit notice; the contract, human answers, the latest two exchanges and consequential operations are protected; a request that cannot fit is refused. | Silent truncation of evidence the model relies on. | [`agent/providers.py`](missingapi/agent/providers.py), [`tests/agent/test_context.py`](tests/agent/test_context.py) |

**Investigator modes.** By default the investigator replays a recorded live run of `gemini-3.5-flash-lite`
([`recordings/airline-last-seat.json`](recordings/airline-last-seat.json)), so the demo needs no API key and sends
nothing to a model provider. Tool calls, the verifier, Z3, repair search and the rehearsal still run on every request.
With a key and the live flag, the investigator calls Gemini directly (`MISSINGAPI_MODEL`, default
`gemini-3.5-flash-lite`); without a recording it falls back to a scripted planner. The top bar and every step name
the mode that ran, and no verdict depends on it. Live mode costs model fees, sends case data to Google and depends on
the provider's availability; replay avoids all three. The hosted demo refuses live requests.

The investigator is a single agent. The product does not use sub-agents, MCP servers or custom Skills.

## System architecture

```mermaid
flowchart TD
  B["Browser: homepage, /judge, /workbench<br/>web/src"] -->|"HTTP with one role per request"| API["FastAPI service and role checks<br/>missingapi/api"]
  API --> INV["Investigator<br/>missingapi/agent"]
  INV -->|"default"| REC["Recorded Gemini choices"]
  INV -.->|"optional live mode"| GEM["Gemini API"]
  INV -->|"listed lookups only"| TOOLS["Authorised tools<br/>fixtures + contract.py"]
  INV --> VER["Python verifier<br/>missingapi/verifier"]
  VER --> Z3["Z3 cross-check"]
  VER --> REP["Permitted repair search"]
  REP -->|"an existing lookup settles it"| WD["Withdraw the request<br/>mark earlier release superseded"]
  REP -->|"a new query is needed"| SBX["Rehearsal against a synthetic partner<br/>missingapi/sandbox.py"]
  SBX --> APR{"Service owner and partner steward<br/>approve one bundle digest"}
  APR --> STORE[("SQLite + digest-named evidence files")]
  WD --> STORE
  STORE --> RPT["Report and bundle.json"]
  RPT --> RPL["Offline replay<br/>python -m missingapi.replay check"]
```

**How a verdict is reached.** Each situation in a case lists what every lookup returns and which actions are valid.
The verifier groups situations whose permitted lookups return identical results, because the agent cannot tell them
apart. A group is decidable only if at least one action is valid in every situation in it. The result is:

- **Sufficient** when every group has a common valid action;
- **Information gap** when some group has none, reported with the smallest conflicting set of situations;
- **Task infeasible** when some situation has no valid action at all, so no evidence could help;
- **Unknown** when required evidence is unavailable, for example a timed-out or expired source. Unknown is never
  replaced by a guess.

Z3 encodes the same question independently and must agree. A proof covers only the supplied model: the listed
situations, lookups and candidate queries. "Cheapest" means cheapest among the permitted candidates after a completed
search, under costs the owners declared; ties are shown.

The design documents are in [`docs/design/`](docs/design/).

## Technology

| Layer | Technology | Purpose | Source |
|---|---|---|---|
| Interface | React 19, TypeScript 7, Vite 8 | Homepage, walkthrough and workbench | [`web/`](web/) |
| Typography and motion | Manrope Variable and Geist Mono (Fontsource), Canvas 2D, WebGL shaders, CSS and Web Animations | Homepage voice, code, hero artwork and transitions | [`web/src/landing`](web/src/landing) |
| Service | Python 3.11+, FastAPI, Uvicorn, Pydantic, HTTPX | API, role checks and state transitions | [`missingapi/api`](missingapi/api) |
| Investigator | Gemini (live or recorded) and a scripted planner | Choosing lookups and asking owners | [`missingapi/agent`](missingapi/agent) |
| Verification | Deterministic Python verifier and Z3 | Grouping, sufficiency, witnesses and repairs | [`missingapi/verifier`](missingapi/verifier) |
| Storage | SQLite and digest-named JSON artifacts | Audits, evidence and replayable bundles | [`missingapi/store.py`](missingapi/store.py) |
| Quality | pytest, Playwright with Chromium, Oxlint | Unit, service, browser and API checks | [`tests/`](tests/), [`e2e/`](e2e/) |
| Hosting | Vercel static build and Python function | Public recorded demo | [`vercel.json`](vercel.json), [`api/index.py`](api/index.py) |

Minimum versions are declared in [`pyproject.toml`](pyproject.toml) and [`web/package.json`](web/package.json). The
tested run below used Python 3.13.2, Node 24.19, FastAPI 0.168, Pydantic 2.14, Uvicorn 0.56, HTTPX 0.29, z3-solver
5.5, React 19.3, Vite 8.4, TypeScript 7.0, Oxlint 1.97 and Playwright 1.66.

Evidence and authorisation checks stay outside the model on purpose: a model can choose which lookup to try, but
whether the evidence suffices, which data it may see and who may approve a change are decided by code and people.

## Failure drill and human control

| Condition | What happens | Recovery |
|---|---|---|
| Stale partner data | The interline view is older than AS-5 allows; the information gap reopens and the report names the freshness assumption. | Refresh the source and check again. |
| Source outage | A timed-out lookup is recorded as Unknown and the run pauses. Nothing is inferred from silence. | Once the source returns, resume the investigation; the same run continues. Nothing is retried automatically. |
| Changed policy or permissions | Earlier approvals stop counting. | Both owners review the new request and evidence. |
| Incomplete catalog | Repair search reports only what the permitted catalog can settle; it never invents a query. | Owners add or authorise candidates. |
| Rejected approval | The bundle is not released. | The investigator revises or withdraws the request. |
| Superseded release | When an existing lookup settles the case, the earlier release is marked "Do not act on the earlier release" and its approvals no longer count. | None needed; the withdrawal is the outcome. |

<img src="docs/assets/workbench-withdrawn.webp" alt="The workbench 'Rehearse and approve' screen after withdrawal: a notice to not act on the earlier release because the change request was superseded, a note that the interline lookup already tells the situations apart so there is nothing to approve, and a list of the two approvals that no longer count." width="100%" />

*After the existing lookup settles the case, the earlier release is superseded and both approvals stop counting.*

The demo never books a seat or sends a refund. Roles are simulated with a picker; they are not production identity.
The hosted workbench uses a private Vercel Blob store linked to the project through the server-only
`BLOB_READ_WRITE_TOKEN`. Each request works on a temporary SQLite copy. A changed workspace is saved before
the response is returned. Concurrent edits can require a refresh. The demo requests a one-day expiry on
writes and limits each unpacked snapshot to 8 MiB. For longer investigations, use the local launcher.

<details>
<summary>Repair comparison screen</summary>

<img src="docs/assets/workbench-repairs.webp" alt="The workbench 'Repairs' screen: the airline's current tools leave an information gap; the already licensed interline lookup can be added to the agent's inventory; the cheapest permitted partner query costs 3 units and gives enough information; a 1-unit query is not enough on its own; one query is not allowed by the data owner and one is rejected because it returns the decision itself." width="100%" />

</details>

## Run it locally

You need Git, Python 3.11 or newer, and Node 20.19 or newer on the 20 line, or 22.12 or newer, with npm.

```sh
git clone https://github.com/PrathamKapoor/Missing-API.git
cd Missing-API
```

From the repository root, start the app with a fresh synthetic demo. The reset flag deletes every audit in the local
store (`MISSINGAPI_HOME`, or `var` by default) and opens a new demo case.

```powershell
# Windows PowerShell
.\scripts\run.ps1 -Reset
```

```sh
# macOS or Linux
./scripts/run.sh --reset-demo
```

The launcher creates a virtual environment, installs the service, builds the interface and serves it at
**http://127.0.0.1:8000**. Open `/judge` for the walkthrough or `/workbench` for the full investigation. Press
`Ctrl+C` to stop the server. No API key is needed: the investigator replays the recorded run.

**Optional live mode.** Copy `.env.example` to `.env`, set `GEMINI_API_KEY`, and start with `-Live` on Windows or
`--live` on macOS and Linux. Without a key the app falls back to the recorded run.

**Import a case from a spreadsheet.**

```sh
python -m missingapi.import_case examples/release/policy.json examples/release/situations.csv release.json
```

The importer prints the verdict and writes the case to `release.json`; it will not overwrite an existing file.

For this release the Windows launcher was run from a clean clone (`-Port` chooses another port). The Unix launcher was
last run from a clean Linux checkout at `c51afa7`.

## Reproduce the reported results

Tested on 13 December 2026 from a clean clone of commit `86fe674` (later commits change documentation and stop the Windows launcher on a failed install or build), on Windows 11 with Python 3.13.2 and Node 24.19,
in recorded mode with no API key and a fresh `MISSINGAPI_HOME`. Commands run from the repository root; on macOS or
Linux use `.venv/bin/python` in place of `.\.venv\Scripts\python`.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m playwright install chromium
npm ci --prefix web
npm run build --prefix web
npm run lint --prefix web
```

Start the app in a second terminal (`.\scripts\run.ps1 -Reset`) and keep it running on port 8000, then:

| Check | Command | Result at `86fe674` |
|---|---|---|
| Lint | `npm run lint --prefix web` | 0 errors, 24 warnings |
| Unit and service tests | `.\.venv\Scripts\python -m pytest tests -q` | 116 passed |
| Browser and API checks (Chromium) | `.\.venv\Scripts\python -m pytest e2e -q -rs` | 39 passed, 0 skipped |
| Public fixtures with published answers | `.\.venv\Scripts\python e2e/evaluate_independent.py --offline --fixtures fixtures --labels e2e/public_control_labels.json` | 3 of 3 evaluated, 0 mismatches |
| Deployment routes | `.\.venv\Scripts\python scripts/check_deployment.py http://127.0.0.1:8000` | 10 of 10 route checks passed |
| Refund failure drill | `.\.venv\Scripts\python scripts/refund_drill.py --port 8000 --mode simulated --output drill.json` | timeout: Unknown, paused; recovery: Sufficient, finished in the same run |
| Offline bundle replay | download a bundle (below), then `.\.venv\Scripts\python -m missingapi.replay check replay-check/bundle.json` | finding match, exit code 0 |
| Altered copy | change the stored verdict, then `.\.venv\Scripts\python -m missingapi.replay check replay-check/tampered.json` | finding mismatch on verdict, exit code 1 |

<details>
<summary>Bundle download and altered copy</summary>

```powershell
mkdir replay-check
.\.venv\Scripts\python -c "import httpx; h = {'X-Principal': 'reviewer', 'X-Role': 'service_owner'}; a = httpx.get('http://127.0.0.1:8000/api/audits', headers=h).json()[0]['audit_id']; open('replay-check/bundle.json', 'w').write(httpx.get(f'http://127.0.0.1:8000/api/audits/{a}/bundle', headers=h).text)"
.\.venv\Scripts\python -c "import json; b = json.load(open('replay-check/bundle.json')); b['finding']['verdict'] = 'SUFFICIENT'; json.dump(b, open('replay-check/tampered.json', 'w'))"
```

Read the exit code with `$LASTEXITCODE` in PowerShell or `$?` in a POSIX shell.

</details>

**Six public conditions.** On the same revision, the walkthrough and refund endpoints return:

| Request | Verdict | Z3 result | Agrees |
|---|---|---|---|
| `/api/judge/check?lookup=none` | Information gap | unsat | yes |
| `/api/judge/check?lookup=current` | Sufficient | sat | yes |
| `/api/judge/check?lookup=stale` | Information gap | unsat | yes |
| `/api/judge/refund?evidence=hidden` | Information gap | unsat | yes |
| `/api/judge/refund?evidence=current` | Sufficient | sat | yes |
| `/api/judge/refund?evidence=timeout` | Unknown | sat | yes |

Z3 answers one question: can the agent pick one valid action for every group of situations it cannot tell apart?
*sat* means yes, which matches Sufficient; *unsat* means no, which matches an information gap. On the refund timeout
the modelled case is still solvable, so Z3 returns sat, while the service returns Unknown because the evidence the
agent needs is unavailable. The solver
does not observe a live ledger. These six checks verify the logic within these synthetic cases, not real-world
accuracy.

<details>
<summary>Evaluator rules, private fixtures and earlier baselines</summary>

The evaluator runs only when the fixture ids and labels match one for one, and it prints the denominator; an empty
fixture folder is refused with exit code 2. In API mode it refuses a server whose model differs from the local file,
and it reports the last-seat repair as Unknown until the partner confirms AS-4, because the service holds that query
back until then. The published labels describe the offline result, so compare with `--offline`.

The eleven fixtures in `fixtures/independent/` were written without access to the verifier code. Their expected
answers are kept private and are not publicly reproducible; a public clone can run every fixture through the verifier
but cannot score it. The three public fixtures above are the reproducible control.

Earlier runs were on different trees and are not combined with the results above: the candidate at `174b130` (92 unit
and service, 33 browser and API checks), the Linux candidate at `c51afa7` (79 and 33), and commit `3f13d3d` (76 and 29).

</details>

## Applications and limits

**Proposed pilot.** Start with support teams that handle refund disputes and measure review time and duplicate
retries. A paid team plan would follow only if those measurements justify it. No savings have been measured yet.

**Costs.** Replay costs nothing in model fees. Hosting, policy authoring and live Gemini calls can cost money.

**Limits.**

- Every case is synthetic, and the partner is a local simulation. No real integration has been verified.
- A verdict holds only for the modelled situations, lookups and candidates. If engineers miss a situation, the finding
  can change.
- The withdrawal depends on AS-5, a current partner view with results no older than 120 seconds.
- Sessions are temporary and tied to the browser cookie. Switching domains or clearing cookies starts a separate
  workspace. A storage failure can interrupt the workbench. The public verdict routes remain independent.
- The approach has not been validated independently in the field.

## Acknowledgements and licences

Built for Code Relay 5.0 (AI & Automation, in association with TrueFoundry). Third-party components: React Bits
`AnimatedContent`, `Grainient` and `Threads` (MIT with Commons Clause, see
[`web/src/vendor/reactbits/LICENSE.md`](web/src/vendor/reactbits/LICENSE.md)), GSAP (Standard "no charge" licence),
and Manrope, Inter, Geist Mono, JetBrains Mono and Archivo (SIL Open Font License) via Fontsource. The repository does
not yet include a licence for the project's own code.
