# The Missing API

A workbench for auditing AI agent decisions, finding missing information, and replaying verified API repairs.

<img src="docs/assets/hero.webp" alt="The Missing API landing page. The headline 'Could the agent have known?' sits beside an orbit diagram; the pointer has focused the middle orbit, labelling Verifier, Z3 cross-check, Repair search and Rehearsal, and the caption explains how Repair search depends on Rehearsal." width="100%" />

Give it one decision a tool-using agent has to make, the lookups the agent is allowed to call, and the situations
reviewers consider possible. It shows whether those lookups can tell the situations apart. If they cannot, it
searches the permitted partner queries for the cheapest one that would, rehearses it against a synthetic partner,
and asks both data owners to approve the exact bundle. Every finding replays offline from a frozen file.

The demo case, Northvale Air's last seat on flight NV 417, is synthetic. The airline, partner, people and policy are
fictional.

## Why

An agent can follow every rule and still be wrong half the time when its tools return the same answer in two
situations that need different actions. Logs will not show it: each decision looks reasonable on its own. Asking the
model whether it had enough information does not settle it either, because the model only sees what the tools
returned.

Here, one seat is left and two disrupted passengers need it. Exactly one of them already holds a confirmed seat on
the partner airline, Coastline. Seat count, disruption status, loyalty tier and booking order are identical either
way, so no agent using those lookups can pick the right passenger every time. The fix is not a better prompt. It is
one more piece of information, and the question is which lookup may supply it.

## The product loop

1. **Frame the decision.** The contract names the actions, the policy, the agent's authorized lookups and the
   situations reviewers consider possible.
2. **Investigate.** An investigator works through the inventory with tools and asks an owner when a meaning is
   unclear. It can request a check but cannot write a verdict.
3. **Find the gap.** The verifier groups situations by what the agent's tools return. If one group needs different
   actions, the result is an information gap with the smallest conflicting example. Z3 checks the same finding
   independently.
4. **Compare repairs.** Existing lookups come first. Then the search tries permitted partner queries, cheapest first,
   and records why each rejected candidate was rejected.
5. **Rehearse and approve.** The cheapest set runs against a synthetic partner that can answer waitlisted, expired,
   denied or timed out. The service owner and the partner data steward approve one bundle digest; any later change
   to policy, inventory or availability voids the approval.
6. **Release or withdraw.** If the airline's existing interline lookup already tells the situations apart, the
   workbench withdraws its own proposal and marks an earlier release as superseded.
7. **Replay.** A downloaded bundle replays offline: exit 0 when it matches, exit 1 when anything in it was changed.

## Gallery

<table>
<tr>
<td width="50%"><img src="docs/assets/landing-architecture.webp" alt="The landing hero with Show architecture pressed: nine components laid out as a diagram from Inventory and Investigator through Verifier, Z3 cross-check, Repair search, Rehearsal, Approvals, Store and Replay." /></td>
<td width="50%"><img src="docs/assets/sample-case.webp" alt="The landing page's sample case: a switch for who holds the confirmed Coastline seat above two passenger records. What the agent sees is identical for both; the hidden backup and the correct allocation differ." /></td>
</tr>
<tr>
<td><b>Architecture, revealed.</b> Pointer, tap or keyboard focus resolves the orbits into the service's real components and explains one dependency in a sentence.</td>
<td><b>The sample case.</b> Switch who holds the backup: the agent's view stays fixed while the correct allocation flips. Data comes from the fixtures, never the live audit.</td>
</tr>
<tr>
<td colspan="2"><img src="docs/assets/conflicting-decisions.webp" alt="The workbench's What the agent can see screen. An information-gap banner states the agent's tools return the same results in 2 situations that need different actions; four situation strips show identical tool results, differing hidden backup status, and different actions that work." /></td>
</tr>
<tr>
<td colspan="2"><b>Conflicting decisions.</b> Each strip is one situation. Strips in the same bay look identical through every authorized lookup; the highlighted column is what only reviewers can see. The two outlined strips are the smallest conflicting example, confirmed by Z3.</td>
</tr>
<tr>
<td colspan="2"><img src="docs/assets/repair-comparison.webp" alt="The Repairs compared screen. Option 1, the airline's existing tools, shows an information gap and offers to add the licensed interline lookup. Option 2 finds the cheapest sufficient partner query, cost 3, and a table lists every candidate with its permission decision." /></td>
</tr>
<tr>
<td colspan="2"><b>Repair comparison.</b> Existing tools first, then every candidate partner query with its cost, the fields it shares and why it was kept or rejected: not enough on its own, not allowed by the data owner, or returning the decision itself.</td>
</tr>
<tr>
<td width="50%"><img src="docs/assets/withdrawn-release.webp" alt="The Rehearse and approve screen after withdrawal: a warning not to act on the earlier release, a notice that the interline lookup already tells the situations apart, and a list of approvals that no longer count." /></td>
<td width="50%"><img src="docs/assets/withdrawn-release-mobile.webp" alt="The same withdrawal screen at phone width." /></td>
</tr>
<tr>
<td colspan="2"><b>Withdrawn proposal, superseded release.</b> Adding the existing interline lookup settles the decision, so the proposed partner query is withdrawn, the earlier release is marked superseded and both approvals stop counting. Desktop and phone.</td>
</tr>
<tr>
<td width="50%"><img src="docs/assets/landing-mobile.webp" alt="The landing page at phone width: headline, the Open the workbench button and the sample-case link, then the orbit figure." /></td>
<td width="50%"><img src="docs/assets/conflicting-decisions-mobile.webp" alt="The conflicting-decisions bay at phone width, with the first two strips stacked." /></td>
</tr>
<tr>
<td colspan="2"><b>At phone width.</b> Headline, action, then evidence. Strips stack into cards and keep the same order of fields.</td>
</tr>
</table>

More at phone width: [repair comparison](docs/assets/repair-comparison-mobile.webp). The landing page at rest:
[idle hero](docs/assets/landing-idle.webp).

## Architecture

```mermaid
flowchart LR
  UI["Browser<br/>web/src: landing at /, workbench at /workbench"] -->|HTTP + role headers| API["FastAPI service<br/>missingapi/serve.py → api/routes.py"]
  API --> AUDIT["Audit state machine<br/>api/audit.py"]
  AUDIT --> INV["Investigator<br/>agent/loop.py"]
  INV -->|default| REC["Recorded replay<br/>recordings/airline-last-seat.json"]
  INV -. "--live + GEMINI_API_KEY" .-> GEM["Live Gemini<br/>agent/providers.py"]
  INV -. tools only .-> AUDIT
  AUDIT --> VER["Deterministic verifier<br/>verifier/core.py"]
  VER --> Z3["Independent Z3 cross-check<br/>verifier/smt.py"]
  AUDIT --> REP["Repair search<br/>verifier/repair.py"]
  REP --> VER
  AUDIT --> SBX["Synthetic partner rehearsal<br/>sandbox.py"]
  AUDIT --> APR["Approvals on one bundle digest<br/>api/audit.py"]
  AUDIT --> DB[("SQLite + digest-named artifacts<br/>store.py, var/")]
  API -->|"GET /api/audits/{id}/bundle"| BUNDLE["bundle.json"]
  BUNDLE --> RPL["Offline replay<br/>replay.py check: exit 0 match, 1 changed"]
  RPL --> VER
```

| Entry point | What it does |
|---|---|
| `python -m missingapi.serve` | Starts the service and serves the built UI. `--reset-demo` starts a clean demo case, `--live` enables the Gemini route. |
| `missingapi/agent/loop.py` | Runs the investigator's tool loop. The model chooses tools; tool calls, the checker and the rehearsal run for real in every mode. |
| `missingapi/verifier/core.py`, `smt.py` | The finite-world checker and its independent Z3 encoding. The workbench shows whether they agree. |
| `missingapi/verifier/repair.py` | Searches permitted candidate queries in cost order, with eligibility reasons, ties and an optimality status. |
| `missingapi/replay.py` | `verify`, `repairs`, `bundle` and `check`, all offline. |

**Recorded by default, live on request.** Without flags the investigator replays `recordings/airline-last-seat.json`,
a live `gemini-3.5-flash-lite` run recorded on 10 December 2026 with its provenance. The top bar and every
investigation step say which mode ran. `--live` (or `-Live` on Windows) with `GEMINI_API_KEY` set calls Gemini
instead; see `.env.example`. A scripted planner exists only as a labelled fallback. Verification never depends on
the mode.

## Quickstart

Windows (PowerShell), from the repository root:

```powershell
.\scripts\run.ps1 -Reset            # add -Live for the Gemini investigator, -Port to change the port
```

macOS or Linux:

```sh
./scripts/run.sh --reset-demo         # add --live for the Gemini investigator, --port to change the port
```

Open http://127.0.0.1:8000 for the landing page, or http://127.0.0.1:8000/workbench for the workbench. The first
run creates `.venv`, installs the service and builds the UI. **Reset demo** in the workbench's top bar starts the
case again while the app runs.

In the workbench, click **Investigate this decision**. The bar above each screen names the next step and the role
that takes it; switch roles with **Acting as**. Partway through, the investigator asks the partner data steward
how Coastline reports waitlisted bookings (assumption AS-4). Answer it as that role, then continue the run.

## Reproduce the results

Last exercised in a fresh clone on Windows 11 with PowerShell 7, Python 3.13 and Node 24, at code revision
`723ac04`. macOS and Linux use the same Python and npm commands with `.venv/bin/python` in place of
`.\.venv\Scripts\python`; they were not run on those systems for this revision. Everything below runs in
recorded mode, needs no API key and sends nothing to a model provider.

**Prerequisites.** Git, Python 3.11 or newer, Node 20 or newer with npm.

**1. Clone and install** (any folder):

```powershell
git clone https://github.com/PrathamKapoor/Missing-API.git missing-api
cd missing-api
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
cd web; npm ci; npm run build; cd ..
```

The build ends with `✓ built in …`.

**2. Service, verifier and agent tests** (repository root):

```powershell
.\.venv\Scripts\python -m pytest tests -q
```

Expected: `57 passed`.

**3. Offline replay of the demo fixture** (repository root):

```powershell
.\.venv\Scripts\python -m missingapi.replay verify fixtures/airline_last_seat.json
.\.venv\Scripts\python -m missingapi.replay repairs fixtures/airline_last_seat.json
```

Expected:

```text
INFORMATION_GAP The agent's tools return the same results in 2 situations that need different actions.
REPAIR_FOUND Additional permitted observations settle every feasible case.
cq_backup_confirmed 3.0 verified
```

**4. Replay and tamper rejection** in a folder of its own, so nothing touches the app's state:

```powershell
mkdir replay-check
.\.venv\Scripts\python -m missingapi.replay bundle fixtures/airline_last_seat.json --out replay-check/bundle.json
.\.venv\Scripts\python -m missingapi.replay check replay-check/bundle.json
.\.venv\Scripts\python -c "import json, pathlib; b = json.loads(pathlib.Path('replay-check/bundle.json').read_text()); b['finding']['verdict'] = 'SUFFICIENT'; pathlib.Path('replay-check/tampered.json').write_text(json.dumps(b))"
.\.venv\Scripts\python -m missingapi.replay check replay-check/tampered.json
```

The first `check` prints `finding match` and `repair match` and exits 0. The second prints
`finding mismatch verdict` and exits 1 (`echo $LASTEXITCODE` in PowerShell, `echo $?` in a POSIX shell). A bundle
downloaded from the workbench's Report screen checks the same way.

**5. Fixture evaluation.** The eleven fixtures in `fixtures/independent/` were written by a separate QA lane
without the verifier code. Their expected answers are kept private so they never reach the agent or the
repository's history, so that evaluation is limited-access: it reported 11 of 11 matching for this build. The
public control below runs the same evaluator on the three public fixtures with expected answers anyone can read
in `e2e/public_control_labels.json`:

```powershell
.\.venv\Scripts\python e2e/evaluate_independent.py --offline --fixtures fixtures --labels e2e/public_control_labels.json
```

Expected last line: `Summary: mismatches=0, UNKNOWN=0, false_sufficiency=0, false_insufficiency=0`.

**6. Browser tests.** Start the app from a clean demo case in one terminal (repository root), and keep it running:

```powershell
.\scripts\run.ps1 -Reset
```

The demo state lives in `var/` inside the clone, separate from step 4. In a second terminal (repository root):

```powershell
.\.venv\Scripts\python -m playwright install chromium
.\.venv\Scripts\python -m pytest e2e -q
```

Expected: `21 passed, 1 skipped`. The skipped test checks that a second release request reuses the first change
request. After the other tests have run, the demo case no longer has a passing rehearsal with both approvals, so the
server answers 409 and the test skips with that reason instead of failing.

## What the result means, and where it stops

A verdict holds for the declared situations, the listed lookups and the candidate catalog. "Cheapest" means
cheapest among the authorized candidates that were searched, under costs the owner declared. It says nothing
about partner services outside the catalog. Unknown stays Unknown: a timed-out or expired answer is never replaced
by a guess, and a repair that depends on a source that is not answering is reported as Unknown, not as "no repair".

The withdrawal depends on assumption AS-5: the airline's GDS interline view shows Coastline's current status at
decision time. `fixtures/airline_interline_lag.json` shows the result when the view lags: the gap returns and the
proposal stands.

TrueForge is not installed here, so the workbench reports it as unavailable and never claims to use it. The 12
research controls and 26 subset checks in the [product requirements](docs/design/product-requirements.md) are earlier
research, not results of this build.

## Layout

| Path | What it holds |
|---|---|
| `missingapi/contract.py` | Shared schemas (version 1.0.0) and the meaning of unknown values |
| `missingapi/verifier/` | Finite-world checker, witnesses, repair search, Z3 cross-check |
| `missingapi/replay.py` | Offline replay CLI |
| `missingapi/api/`, `store.py`, `sandbox.py`, `agent/` | Audit service, SQLite store, synthetic partner, investigator |
| `missingapi/landing.py` | Projects the fixtures into the landing page's read-only sample (`python -m missingapi.landing --write`) |
| `fixtures/` | Frozen synthetic fixtures; `fixtures/independent/` was written by the QA lane without the verifier code |
| `web/src/landing/` | Landing page: orbit hero, architecture data, sample case |
| `web/src/` (other) | React workbench |
| `e2e/` | Browser and API checks against the running app, and the fixture evaluator |
| `docs/design/` | Product requirements, feature specification and system architecture |
| `docs/assets/` | Screenshots used in this README |

## Third-party notices

- `web/src/vendor/reactbits/Aurora.tsx` and `AnimatedContent.tsx` are from [React Bits](https://reactbits.dev)
  by David Haz, TypeScript + CSS variants, used unmodified under MIT + Commons Clause
  (`web/src/vendor/reactbits/LICENSE.md`). Aurora is the landing hero's background; it is skipped under reduced
  motion, without WebGL2 or on a software renderer, where a static gradient shows instead. AnimatedContent reveals the sample case on the
  landing page and the situation strips in the workbench, and shows them at once under reduced motion.
- GSAP (Standard "no charge" license). Bricolage Grotesque, IBM Plex Mono, Archivo and Atkinson Hyperlegible
  (SIL Open Font License) via Fontsource.
