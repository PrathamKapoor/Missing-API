# The Missing API

An evidence workbench for one question: did a tool-using agent have enough authorized information to make
one reviewed decision? If it did not, what is the smallest permitted query that would fix it, and who has to
approve it?

The demo case is synthetic. Northvale Air has one seat left on NV 417 and two disrupted passengers. Exactly one
of them holds a confirmed seat with the partner, Coastline Air, and the airline's own tools look the same either
way. The workbench shows why no agent could choose correctly every time. It compares permitted partner queries,
rehearses the cheapest one against a synthetic partner and asks both owners to approve it. It also shows the
opposite outcome: when the service owner adds the airline's existing interline lookup to the inventory, the
workbench withdraws its own proposal.

The airline, partner, people and policy are fictional.

## Run it

Windows (PowerShell):

```powershell
.\scripts\run.ps1 -Reset            # add -Live to use the Gemini investigator, -Port to change the port
```

macOS or Linux:

```sh
./scripts/run.sh --reset-demo         # add --live for the Gemini investigator, --port to change the port
```

Then open http://127.0.0.1:8000. The first run creates `.venv`, installs the service and builds the UI
(Python 3.11+ and Node 20+). `-Reset` / `--reset-demo` starts from a clean demo case. The **Reset demo** button
in the top bar does the same thing while the app is running.

What to click first: **Investigate this decision**. The bar above each screen always names the one next step and
the role that takes it. Switch roles with **Acting as** in the top bar. Partway through, the investigator stops to
ask the partner data steward to confirm how Coastline reports waitlisted bookings (assumption AS-4). Answer it as
that role, then continue the run.

## Modes

The top bar and every investigation step show how the investigator ran:

- **Live model**: the investigator calls a model through its provider API (needs `GEMINI_API_KEY`; see
  `.env.example`).
- **Replay of a recorded run** (the default): model turns come from `recordings/airline-last-seat.json`, a live
  `gemini-3.5-flash-lite` run recorded on 10 December 2026 with its provenance. Tool calls, the checker and the
  rehearsal still run for real. The hand-written script in `recordings/scripted/` is only ever labelled simulated.
- **Simulated planner**: a scripted planner, used when neither of the above is available.

Verification never depends on the mode. The checker, the repair search and the replay command are deterministic
and run offline.

## Replay a finding

```sh
python -m missingapi.replay verify fixtures/airline_last_seat.json
python -m missingapi.replay repairs fixtures/airline_last_seat.json
python -m missingapi.replay check path/to/bundle.json      # bundle from the Report screen
```

`check` recomputes the verdict, situation groups, witnesses, policy and cheapest repairs from the frozen bundle.
It exits 0 on a match and 1 on any difference.

## Tests

```sh
python -m pytest tests -q            # verifier, service, agent
python -m pytest e2e -q              # from the repo root, with the app running on port 8000 (needs pytest-playwright)
cd web && npm run build              # type check and production build of the UI
```

## Layout

| Path | What it holds |
|---|---|
| `missingapi/contract.py` | Shared schemas (version 1.0.0) and the meaning of unknown values |
| `missingapi/verifier/` | Finite-world checker, witnesses, repair search, Z3 cross-check |
| `missingapi/replay.py` | Offline replay CLI |
| `missingapi/api/`, `store.py`, `sandbox.py`, `agent/` | Audit service, SQLite store, synthetic partner, investigator |
| `fixtures/` | Frozen synthetic fixtures; `fixtures/independent/` was written by the QA lane without the verifier code |
| `web/` | React workbench |
| `e2e/` | Browser and API checks against the running app |

## What the result means, and where it stops

A verdict holds for the declared situations, the listed lookups and the candidate catalog. "Cheapest" means
cheapest among the authorized candidates that were searched, under costs the owner declared. It says nothing
about partner services outside the catalog. Unknown stays Unknown: a timed-out or expired answer is never
replaced by a guess.

The withdrawal on the opposite path depends on assumption AS-5: the airline's GDS interline view shows Coastline's
current status at decision time. `fixtures/airline_interline_lag.json` shows the result when it can lag.

TrueForge is not installed here, so the workbench reports it as unavailable and never claims to use it. The earlier
12 controls and 26 subset checks mentioned in the planning documents are earlier research, not results of this build.

## Third-party notices

- `web/src/vendor/reactbits/AnimatedContent.tsx` is from [React Bits](https://reactbits.dev) by David Haz,
  MIT + Commons Clause (`web/src/vendor/reactbits/LICENSE.md`). It reveals the situation strips one at a time and
  shows them at once when the system asks for reduced motion.
- GSAP (Standard "no charge" license), Archivo and Atkinson Hyperlegible (SIL Open Font License) via Fontsource.
