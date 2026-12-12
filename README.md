<div align="center">

# The Missing API

### *Could the agent have known?*

The Missing API checks whether an AI agent had enough information to make a decision and shows which lookup would
resolve the uncertainty.

<br />

[![Unit and service tests](https://img.shields.io/badge/unit%20%26%20service%20tests-76%20passing-10b981?style=flat-square)](#reproduce-the-reported-results)
[![Browser checks](https://img.shields.io/badge/browser%20checks-29%20passing-10b981?style=flat-square)](#reproduce-the-reported-results)

<br />

<img src="docs/assets/hero.webp" alt="The Missing API landing page: the headline 'Could the agent have known?' over diagonal red light ribbons, with an 'Open the workbench' button and a note that recorded mode needs no API key." width="100%" />

</div>

<br />

---

## The problem, told through the last seat

Two disrupted passengers need the last seat on flight NV 417. Exactly one of them already holds a confirmed backup
seat on the partner airline, Coastline. Swap who holds that backup and the correct seat assignment flips, yet
everything the agent can look up stays identical: the seat count, both disruption statuses, both loyalty tiers and
who booked first. No prompt can fix that; the agent is missing a fact. *This is a synthetic scenario: the airlines,
passengers and policy are fictional.*

---

## What the workbench does

One investigation runs like this. You open the decision and **inspect what the agent can see**: the workbench groups
the possible situations by what the agent's lookups return and shows that two of them look the same but need
different actions. Partway through, the investigator stops to **ask the partner data steward** how Coastline
represents waitlisted bookings, and continues once that role answers. The workbench then **compares permitted
repairs**, the airline's existing lookups first and then candidate partner queries, cheapest first, each with the
reason it was kept or rejected. You **review the proposed change** after it is rehearsed against a synthetic partner,
and both data owners approve the exact bundle. Finally you can **replay the finding** offline from a downloaded file.

The workbench can also argue against itself. When an existing, already authorized interline lookup reports the
partner's current status, it settles the decision, so the workbench withdraws its own proposal and marks any earlier
release as superseded. When that lookup lags behind the partner, the information gap can remain and the proposal
stands.

---

## Screenshots

<div align="center">

### 1. Two decisions the agent cannot tell apart
*The agent's tools return the same four results in every situation; only the backup booking hidden from the agent differs, and with it the action that works.*

<img src="docs/assets/conflicting-decisions.webp" alt="The 'What the agent could see' screen. An information-gap banner says the agent's tools return the same results in 2 situations that need different actions. A table lists the four tool results, identical in all four situations, then one row per situation with each passenger's Coastline backup, hidden from the agent, and the action that works. The first two rows are marked as the smallest example." width="90%" />

<br /><br />

### 2. Repairs compared
*The airline's existing tools come first, then the already licensed interline lookup, then every candidate partner query with its cost and verified effect.*

<img src="docs/assets/repair-comparison.webp" alt="The 'Repairs' screen. A banner says a repair was found. A table lists the airline's current tools with an information gap, the already licensed interline lookup with a button to add it to the agent's inventory, the cheapest partner query at 3 units that turns the information gap into enough information, a 1-unit query that is not enough on its own, one query not allowed by the data owner and one rejected because it returns the decision itself." width="90%" />

<br /><br />

### 3. A withdrawn proposal and a superseded release
*Once the existing interline lookup settles the decision, the earlier release must not be acted on and both approvals stop counting.*

<img src="docs/assets/withdrawn-release.webp" alt="The 'Rehearse and approve' screen after withdrawal: a 'Do not act on the earlier release' notice for the superseded change request, a note that the interline lookup already tells the situations apart and there is nothing to approve, and a list of the two approvals that no longer count." width="90%" />

</div>

---

## System architecture

```mermaid
flowchart TD
  WB["Workbench in the browser<br/>web/src"] -->|"HTTP, one role per request"| API["Audit API<br/>missingapi/api/routes.py, audit.py"]
  API --> INV["Investigator<br/>missingapi/agent/loop.py"]
  INV -->|"default"| REC["Recorded Gemini run<br/>recordings/airline-last-seat.json"]
  INV -. "optional: --live and GEMINI_API_KEY" .-> GEM["Live Gemini"]
  INV -->|"calls only listed lookups"| TOOLS["Authorized tool inventory<br/>fixture + missingapi/contract.py"]
  INV -->|"requests a check"| VER["Deterministic verifier<br/>missingapi/verifier/core.py"]
  VER --> Z3["Independent Z3 cross-check<br/>missingapi/verifier/smt.py"]
  VER --> REP["Repair search<br/>missingapi/verifier/repair.py"]
  REP --> SBX["Rehearsal against a synthetic partner<br/>missingapi/sandbox.py"]
  subgraph BOUNDARY ["Approval boundary"]
    APR["Service owner and partner data steward<br/>approve one bundle digest"]
  end
  SBX --> APR
  APR --> STORE[("SQLite and digest-named files<br/>missingapi/store.py")]
  API -->|"GET /api/audits/{id}/bundle"| BUNDLE["bundle.json"]
  BUNDLE --> RPL["Offline replay<br/>python -m missingapi.replay check"]
  RPL -. "recomputes with" .-> VER
```

**Who does what.** The investigator chooses which lookups to call and can ask an owner a question, but it cannot
write a verdict. The deterministic verifier decides whether the lookups tell the situations apart, and Z3 checks the
same finding independently. Repair search proposes the cheapest permitted partner query, and only from the
authorized candidate catalog. The rehearsal tests that query against a synthetic partner, including waitlisted,
expired, denied and timed-out answers. Nothing is released until the service owner and the partner data steward
both approve the exact bundle digest; any later change to the policy, permissions or inventory voids the approval.

**Recorded by default, live on request.** Without flags the investigator replays a recorded `gemini-3.5-flash-lite`
run, so the demo needs no API key and sends nothing to a model provider. Tool calls, the verifier and the rehearsal
still run for real. With `--live` and `GEMINI_API_KEY` set, the investigator calls Gemini instead. The top bar and
every investigation step say which mode ran, and verification never depends on the mode.

**TrueForge** is not installed in this revision. The service reports it as unavailable and never uses it.

The product requirements, feature specification and system design are in [`docs/design/`](docs/design/).

---

## Run it locally

You need Git, Python 3.11 or newer, and Node 20 or newer with npm. From a fresh clone, the launcher creates a
virtual environment, installs the service, builds the UI and starts the app.

```sh
git clone https://github.com/PrathamKapoor/Missing-API.git
cd Missing-API
```

Windows PowerShell, from the repository root:

```powershell
.\scripts\run.ps1 -Reset
```

macOS or Linux, from the repository root:

```sh
./scripts/run.sh --reset-demo
```

Open **http://127.0.0.1:8000**, click **Open the workbench**, then **Investigate this decision**. For a two-minute
version, open **http://127.0.0.1:8000/judge**: pick a passenger, see the two situations the agent cannot tell apart,
add the existing interline lookup, then test it stale. Every verdict there comes from the verifier on that request. The bar above each
screen names the next step and the role that takes it; switch roles with **Acting as** in the top bar. **Reset demo**
starts the case again while the app runs.

**Optional live mode.** Copy `.env.example` to `.env` and set `GEMINI_API_KEY`, then start with `-Live` on Windows or
`--live` on macOS and Linux. Without a key the app falls back to the recorded run.

These steps were exercised on Windows 11 with PowerShell 7, Python 3.13 and Node 24. The macOS and Linux launcher
was not run for this revision.

**The hosted demo** is on [Vercel](https://missingapi.vercel.app). From the repository root, `vercel.json` builds
the web client, serves `web/dist` and maps the workbench, judge and API routes. The Python entry point stores synthetic
demo audits on the function instance's temporary disk. Use the local launcher for reproducible investigations.
See the [build evidence](docs/design/remediation-evidence.md) for the rollout status and the refund drill.

---

## Reproduce the reported results

See the [latest candidate checks](docs/design/remediation-evidence.md#follow-up-verification) for the 92 unit and service tests, 33 browser and API checks, CSV case import and optional Gemini comparisons.

The Linux candidate at `c51afa7` passed 79 unit and service tests, 33 browser and API tests, and all three
public controls. The build passed and lint reported zero errors and 25 existing warnings. The documented Unix launcher
installed and started the app from a clean checkout. See the [build evidence](docs/design/remediation-evidence.md).
The Windows run below records the earlier private-fixture reproduction.

Tested from a clean clone of commit [`3f13d3d`](https://github.com/PrathamKapoor/Missing-API/commit/3f13d3d2b749e01088ba716f3f4996fbdedfd5e5)
on Windows 11 (PowerShell 7, Python 3.13, Node 24), in recorded mode with no API key. Every command runs from the
repository root. On macOS or Linux, use `.venv/bin/python` in place of `.\.venv\Scripts\python`.

**Set up once:**

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
cd web; npm ci; npm run build; cd ..
.\.venv\Scripts\python -m playwright install chromium
```

**Start the app** in a second terminal and keep it running for the browser and bundle checks:

```powershell
.\scripts\run.ps1 -Reset
```

**Bundle download** (writes `replay-check/bundle.json` from the running app, using a reviewer role):

```powershell
mkdir replay-check
.\.venv\Scripts\python -c "import httpx; h = {'X-Principal': 'reviewer', 'X-Role': 'service_owner'}; a = httpx.get('http://127.0.0.1:8000/api/audits', headers=h).json()[0]['audit_id']; open('replay-check/bundle.json', 'w').write(httpx.get(f'http://127.0.0.1:8000/api/audits/{a}/bundle', headers=h).text)"
```

| Check | Command | Verified result |
|---|---|---|
| Unit and service tests | `.\.venv\Scripts\python -m pytest tests -q` | `76 passed` |
| Chromium browser and API checks | `.\.venv\Scripts\python -m pytest e2e -q -rs` | `29 passed`, none skipped |
| Public fixtures with published answers | `.\.venv\Scripts\python e2e/evaluate_independent.py --offline --fixtures fixtures --labels e2e/public_control_labels.json` | `Evaluated 3 of 3`, `mismatches=0/3`, exit code 0 |
| An empty fixture folder is refused | `mkdir empty-check` then `.\.venv\Scripts\python e2e/evaluate_independent.py --offline --fixtures empty-check --labels e2e/public_control_labels.json` | `Refusing to evaluate 0 fixture file(s) against 3 label(s)`, exit code 2 |
| Offline replay of the API-downloaded bundle | `.\.venv\Scripts\python -m missingapi.replay check replay-check/bundle.json` | `finding match`, exit code 0 |
| Rejection of a tampered copy | `.\.venv\Scripts\python -c "import json; b = json.load(open('replay-check/bundle.json')); b['finding']['verdict'] = 'SUFFICIENT'; json.dump(b, open('replay-check/tampered.json', 'w'))"` then `.\.venv\Scripts\python -m missingapi.replay check replay-check/tampered.json` | `finding mismatch verdict`, exit code 1 |

Read the exit code with `$LASTEXITCODE` in PowerShell or `$?` in a POSIX shell.

**Nothing is skipped.** The duplicate-release check builds its own case: the recorded investigation, the partner's
answer, the resumed run's passing rehearsal and both approvals. It then releases twice with one key and gets one
receipt.

**What the evaluator accepts.** It runs only when the fixture ids in the folder and the labels match one for one,
with no repeats, and it prints the denominator. In API mode it also refuses a server whose model differs from the
local file. API mode reports the last-seat repair as Unknown until the partner confirms AS-4, because the service
holds back that query until then; the published labels describe the offline result, so use `--offline` to compare
with them.

**Scope and actions.** The command-line verifier, repair search, saved bundles and the service use one default
scope: inventoried lookups the investigator role may call. A scope that adds anything the investigator cannot use is
labelled a reviewer what-if in the result. A model whose situations list an action the decision contract does not
declare is rejected before either checker runs.

**Independent fixtures.** The eleven fixtures in `fixtures/independent/` were written without access to the
verifier code. Their expected answers are kept private so they never reach the agent or this repository. With those
answers, all 11 were evaluated and all 11 match at this revision (`Evaluated 11 of 11`, 0 mismatches; 3 of the
results are Unknown, as expected). A public clone can
run every one of those fixtures through the verifier, but it cannot compare them with the expected answers; the
public fixtures above are the reproducible control.

**Earlier baselines.** At commit `05704b9` the suites gave 57 unit and service passes and 22 browser passes with one
skip; at `e13704b`, 49 unit and service passes, 11 browser passes with one skip, and 11 matching independent
fixtures. The 12 research controls and 26 candidate subsets in the
[product requirements](docs/design/product-requirements.md) come from earlier research, not from this build.

---

## Scope and limitations

- **Synthetic data.** The airline, the partner, the passengers and the policy are fictional, and the partner service
  is a local simulation. No real partner integration has been verified.
- **Finite cases.** A verdict holds for the situations, lookups and candidate queries that were modelled. "Cheapest"
  means cheapest among the authorized candidates searched, under costs the owner declared.
- **Freshness.** The withdrawal depends on assumption AS-5: the interline lookup shows the partner's current status
  at decision time, with results at most 120 seconds old. `fixtures/airline_interline_lag.json` shows what happens
when it lags; the judge walkthrough's last step runs it.
- **Unknown stays Unknown.** A timed-out or expired answer is never replaced by a guess, and a repair that depends on
  a source that is not answering is reported as Unknown.
- **Live mode.** Live mode depends on Gemini's availability and an API key; the recorded run does not.

Third-party code and fonts: React Bits `AnimatedContent`, `Grainient` and `Threads` (MIT + Commons Clause, see
`web/src/vendor/reactbits/LICENSE.md`), GSAP (Standard "no charge" license), and Inter, Geist Mono, JetBrains Mono,
and Archivo (SIL Open Font License) via Fontsource.
