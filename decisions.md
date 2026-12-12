# Decisions

Why things were done. Append new entries at the end; never edit or delete old ones. Number in order (D-NNN).

This file was rebuilt on 2026-12-12 to cover the whole project, at the owner's request. The sources for D-001 to
D-038 are the commit history (48384cf to 4df8bf9), `docs/design/`, the README, and the task notes and test evidence
kept outside the repository (the private workspace's `evidence`, `packets`, `coverage.md`). Where a fact could
not be confirmed, the entry says "unknown". The first version of this file (d665a17) began at the acceptance audit.
Its entries are kept here as D-039 to D-051.

## Design (10–11 December 2026)

### D-001: Build a pre-release audit for one bounded agent decision, demonstrated on synthetic airline rebooking
- Date / phase / commit: 2026-12-11, design, 48384cf (docs moved in 8ded6f9)
- Context: When an agent makes a wrong call, teams argue between "upgrade the model" and "ask the partner for a new data interface". Neither answers the prior question: could a competent decision-maker have succeeded with the information that was available?
- Decision: The product audits one finite, reviewed decision. It reports whether the authorized lookups can tell apart situations that need different actions, and proposes the cheapest permitted repair only when they cannot. The first demonstration is a synthetic last-seat rebooking case. Refunds and entitlements are listed as later transfer cases.
- Why: `docs/design/product-requirements.md`. The deliverable is a replayable finding, plus a proposed change for the data owner to approve when one is justified.
- Alternatives considered: Generating new tools from failure traces (named in the PRD's literature table as existing work, not the product).
- Consequences: Everything is scoped to declared situations, lookups and candidates. Claims never extend to unseen partner services. All data is fictional.
- Files: docs/design/product-requirements.md, docs/design/feature-specification.md, docs/design/system-architecture.md

### D-002: One local Python service; the verifier also runs from a CLI with no model, network or browser
- Date / phase / commit: 2026-12-11, design, 48384cf
- Context: Findings must be independently replayable.
- Decision: FastAPI service, SQLite run state, an immutable content-addressed artifact directory and a browser workbench. The verifier runs on a frozen bundle from the command line.
- Why: `docs/design/system-architecture.md` §1 calls this stack "a proposed reversible design choice". Offline replay requires the verifier to work without a model.
- Alternatives considered: unknown (not recorded).
- Consequences: The verifier must stay pure and deterministic (`missingapi/verifier`). The service only orchestrates.
- Files: docs/design/system-architecture.md

### D-003: Verdicts come from grouping worlds by observation and intersecting valid actions, with an inclusion-minimal witness
- Date / phase / commit: 2026-12-11, design, 48384cf; implemented 5463d5e
- Context: A sound and complete test is needed for "no single policy works in every world".
- Decision: Group worlds whose authorized observations are equal. A group with an empty intersection of valid actions is an information gap. Shrink the witness only while its intersection stays empty, checking every remaining deletion. The verdicts are SUFFICIENT, INFORMATION_GAP, TASK_INFEASIBLE and UNKNOWN; repair results are REPAIR_FOUND, NO_PERMITTED_REPAIR and UNKNOWN.
- Why: Pairwise tests miss the three-world case {A,B}, {B,C}, {A,C} (architecture §3). The `three_world_trap` fixture and `test_three_world_trap` cover it.
- Alternatives considered: Pairwise distinguishability. Rejected because it misses the three-world case.
- Consequences: Never reduce the check to pairwise comparisons.
- Files: missingapi/verifier/core.py, tests/verifier/test_verifier.py, fixtures/independent/three_world_trap.json

### D-004: Z3 is an independent cross-check, not the primary checker
- Date / phase / commit: 2026-12-11, design, 48384cf; implemented 5463d5e
- Context: A single checker could contain a bug that no one notices.
- Decision: `missingapi/verifier/smt.py::cross_check` encodes one action variable per world, constrains it to the valid actions, and requires equality within each observation class. Its result must agree with the explicit check; a disagreement is reported as UNKNOWN.
- Why: Architecture §4.
- Alternatives considered: Z3 alone. Rejected because it gives no human-readable witness.
- Consequences: Every finding, repair subset and judge result carries `cross_check`. Package: z3-solver>=4.12. Why this package: SMT cross-check. Packages compared: unknown.
- Files: missingapi/verifier/smt.py, pyproject.toml

### D-005: Repair candidates must be owner-permitted; search is cheapest-first with ties; a minimum is claimed only after an exact search
- Date / phase / commit: 2026-12-11, design, 48384cf; implemented 5463d5e
- Context: A repair could just leak the answer, or use data the owner never allowed.
- Decision: Every candidate names a provider, purpose and permitted output. Queries that return the decision itself, and queries the owner refuses, are rejected with a recorded reason (`repair.rejection`, `refused_by_partner`). `ordered_subsets` enumerates subsets cheapest first and returns all tied minima. Optimality is "verified" only after a complete search, and "unresolved" when the budget runs out. Permission is a hard constraint. The design caps candidates at 12 (at most 4,096 subsets).
- Why: Architecture §4; acceptance cases T07, T09, T10 and T15 in `coverage.md`.
- Alternatives considered: A weighted score mixing cost and disclosure. The design rejects it unless the owner supplies a scalar objective.
- Consequences: Never call a repair "cheapest" unless optimality is verified (see D-031).
- Files: missingapi/verifier/repair.py

## Core build (11 December 2026)

### D-006: Shared pydantic contract and synthetic airline fixtures
- Date / phase / commit: 2026-12-11, core build, 5db7788
- Context: The verifier, service, agent and evaluator need one schema.
- Decision: `missingapi/contract.py` defines `FrozenModel` (contract, observations, candidates, worlds, assumptions) together with Finding and RepairReport. The fixtures are `fixtures/airline_last_seat.json`, `airline_interline_lag.json` and `airline_mixed_feasibility.json`. `missingapi/fixtures.py` loads them by id.
- Why: One schema version (SCHEMA_VERSION) is stored with every artifact (architecture §5).
- Alternatives considered: none recorded
- Consequences: Schema changes affect every component and the replay bundles. Package: pydantic>=2.6.
- Files: missingapi/contract.py, missingapi/fixtures.py, fixtures/*.json, pyproject.toml

### D-007: An incomplete candidate catalog yields UNKNOWN, not "no permitted repair"
- Date / phase / commit: 2026-12-11, core build, 7c20a41
- Context: An exhaustive search over a catalog that might be incomplete cannot prove that no repair exists.
- Decision: Return UNKNOWN with optimality "unresolved", keep the underlying gap, and ask the data owner to confirm the catalog is complete. A complete catalog still returns NO_PERMITTED_REPAIR.
- Why: A repair may exist outside the reviewed catalog.
- Alternatives considered: none
- Consequences: The fixtures `forbidden_only` and `forbidden_only_incomplete_catalog` distinguish the two outcomes.
- Files: missingapi/verifier/repair.py, tests/verifier/test_verifier.py
- Symptom: NO_PERMITTED_REPAIR was claimed for a catalog that was incomplete.
- Root cause: Catalog completeness was not consulted.
- Regression test: tests/verifier/test_verifier.py (T10 cases)

### D-008: Independent fixtures with private expected labels
- Date / phase / commit: 2026-12-11, core build, 5614c6d, 91c7e01
- Context: Fixtures written alongside the verifier cannot test it independently.
- Decision: The 11 fixtures in `fixtures/independent/` were written without access to the verifier code. Their expected labels are kept outside the repository. `e2e/evaluate_independent.py` compares the two. Fixtures are found in subfolders, so each one can be opened as an audit.
- Why: Expected answers must never reach the agent or this repository (README, "Independent fixtures").
- Alternatives considered: Committing the labels. Rejected because it would break independence.
- Consequences: A public clone can run every fixture but cannot score them; `e2e/public_control_labels.json` is the public control (D-020).
- Files: fixtures/independent/*.json, e2e/evaluate_independent.py, missingapi/fixtures.py

### D-009: Audit service: FastAPI, SQLite, header roles, sandbox rehearsal, idempotent release
- Date / phase / commit: 2026-12-11, core build, 14f9766
- Context: The workflow needs roles, persistence, rehearsal and a safe release.
- Decision: `create_app` in `missingapi/api/routes.py`. Each audit is one JSON document in the `audits` table. Tables `receipts` and `release_keys` make release idempotent per key. The `X-Principal` and `X-Role` headers select a demo role. `missingapi/sandbox.py` simulates the partner (confirmed, waitlisted, expired, denied and timeout answers). Two approvers (service_owner and partner_steward) sign the exact `bundle_digest`.
- Why: Architecture §5–6: release and receipt creation share one transaction with a unique idempotency key. For the demo, temporary role-specific sessions stand in for real authentication.
- Alternatives considered: unknown
- Consequences: There is no real authentication; production would need it (architecture §6). Packages: fastapi>=0.110, uvicorn>=0.27, httpx>=0.27.
- Files: missingapi/api/*.py, missingapi/store.py, missingapi/sandbox.py, missingapi/serve.py, tests/api/*

### D-010: The evidence workbench is a React app with aligned situation strips
- Date / phase / commit: 2026-12-11, core build, 58a63dc (narrow screens 6f29c98)
- Context: Reviewers need to see why situations conflict.
- Decision: The steps are case, investigation, evidence (finding), repairs, approval and report, kept in the URL hash. Situations are shown as aligned rows: the same tool results, the hidden fact that differs, and the action that works.
- Why: Makes the information gap visible at a glance.
- Alternatives considered: none recorded
- Consequences: The step names in the hash are also used by old-link forwarding (D-023).
- Files: web/src/App.tsx, web/src/components/*

### D-011: One-command launchers; .env loaded; default live model is the one that completed a live run
- Date / phase / commit: 2026-12-11, core build, 57f83d9, c56745b
- Context: A fresh clone should start with one command.
- Decision: `scripts/run.ps1` and `scripts/run.sh` create a virtualenv, install the service, build the UI and start the app. `-Reset`/`--reset-demo` resets the demo, `-Live`/`--live` enables live mode, and `.env` is loaded. `.env.example` holds placeholders only (GEMINI_API_KEY, MISSINGAPI_MODEL, MISSINGAPI_HOME). The default model is `gemini-3.5-flash-lite`.
- Why: That model completed the recorded live run.
- Alternatives considered: unknown
- Consequences: Users bring their own key; the key is never committed. The macOS/Linux launcher was not run for the tested revision (README).
- Files: scripts/run.ps1, scripts/run.sh, .env.example

### D-012: The withdrawal depends on assumption AS-5 (interline lookup is current); a lag fixture shows the gap returning
- Date / phase / commit: 2026-12-11, core build, c53025f, 72d5f6c, 180c666
- Context: The airline already licenses an interline lookup that settles the case, but only while its copy of the partner's data is fresh.
- Decision: Record AS-5 (results at most 120 seconds old) as a reviewed assumption. A withdrawn proposal states the assumptions it depends on. `fixtures/airline_interline_lag.json` adds world `w-lag-tomas-new`, where the view is 90 seconds behind, so the gap remains.
- Why: A freshness limit is not proof that the data is current.
- Alternatives considered: Treat the lookup as always current. Rejected because the result would be unsound.
- Consequences: The judge walkthrough's stale step and the FAQ rely on this fixture.
- Files: fixtures/airline_last_seat.json, fixtures/airline_interline_lag.json, missingapi/api/audit.py

### D-013: Investigations run in the background; the partner confirms the waitlist mapping (AS-4); scripted runs are labelled simulated
- Date / phase / commit: 2026-12-11, core build, 97a2f78
- Context: Live model calls are slow, and Coastline's meaning of "waitlisted" was disputed.
- Decision: `POST /api/audits/{id}/investigate` returns 202 and starts `run_worker` in a thread. The UI polls the audit. Accepted turns and checkpoints are saved atomically, and start-up pauses an interrupted run. The investigator asks the partner steward to review AS-4. Confirming it creates an approved contract revision; declining it removes the dependent candidate. Hand-written turns live in `recordings/scripted/` and are labelled simulated. Live Gemini calls use a 60-second timeout and up to three attempts with 2- and 4-second backoff, and the health probe result is cached for 10 minutes. (The exact commit for the retry settings is unknown; they were in place by c56745b.)
- Why: Unknown meanings must be clarified by their owner, not guessed (acceptance case T06).
- Alternatives considered: Synchronous runs. Rejected because live latency is too high.
- Consequences: In API mode the last-seat repair stays UNKNOWN until AS-4 is confirmed (see D-043).
- Files: missingapi/agent/loop.py, missingapi/agent/providers.py, missingapi/api/routes.py, recordings/scripted/airline-last-seat.json

### D-014: The default investigator replays a recorded live run with provenance
- Date / phase / commit: 2026-12-11, core build, 6a16926
- Context: The demo must run without an API key and send nothing to a model provider.
- Decision: `recordings/airline-last-seat.json` holds one live run (model text, tool calls and fixture revision). `select_route` prefers live (with a key and live enabled), then replay, then simulated. Every step and the top bar show the mode.
- Why: Reproducible without credentials. Tool calls, the verifier and the rehearsal still run for real.
- Alternatives considered: The simulated planner as the default. Rejected because it is not a real model run.
- Consequences: If a reviewer answers AS-4 differently from the recording, the run continues under the labelled scripted planner.
- Files: recordings/airline-last-seat.json, missingapi/agent/providers.py

### D-015: A pending partner confirmation is distinguished from a source outage; the failure drill restores the source that is actually down
- Date / phase / commit: 2026-12-11, core build, f571156, ed9e1b6
- Context: Both states made a lookup unavailable but needed different owner actions.
- Decision: The two states are reported separately. The failure drill (`POST …/faults`) restores the faulted source. Rehearsals name situations and passengers.
- Why: An outage changes what evidence is available; by itself it does not establish an information gap (PRD §3).
- Alternatives considered: none
- Consequences: Unknown is never replaced by a guess.
- Files: missingapi/api/audit.py, missingapi/api/routes.py, web/src/components/*
- Symptom: The drill restored a different source than the one it had taken down.
- Root cause: unknown (not recorded beyond the commit message).
- Regression test: e2e/test_journey.py (failure drill steps)

### D-016: Browser journeys, layout and reduced-motion checks, and negative API cases
- Date / phase / commit: 2026-12-11, core build, 72bab0a (liveness budget f380269)
- Context: The UI flow needed regression coverage at desktop and phone sizes.
- Decision: Playwright Chromium tests run against a server on 127.0.0.1:8000 (`e2e/test_journey.py`, `test_a11y_layout.py`, `test_api_negative.py` with 401/403/409/422). The investigation wait has a liveness budget sized for a cold, loaded machine.
- Why: Earlier waits timed out on slow machines (f380269).
- Alternatives considered: none
- Consequences: The e2e suite needs the app running from this tree. Packages: playwright>=1.45, pytest-playwright>=0.5 (dev).
- Files: e2e/*, pyproject.toml

### D-017: Approval requires a certified repair search; withdrawal names the lookup; released receipts can be superseded
- Date / phase / commit: 2026-12-11, core build, fa6cf7f, e13704b
- Context: Owners could have approved a proposal that no search had verified, and a release made before a withdrawal could still have been acted on.
- Decision: Approval requires a verified minimal repair (or a tie) for the current bundle; a missing search appears as a service step. The service refuses the booking-existence proxy (`cq_any_booking`), which mistakes a waitlisted booking for confirmed coverage. A withdrawal names the interline lookup that settled the decision. A release made before the withdrawal is marked superseded, and the approval screen warns "Do not act on the earlier release".
- Why: Acceptance cases T05, T07 and T12.
- Alternatives considered: none
- Consequences: A release retried with the same key after a withdrawal returns a SupersededReceipt.
- Files: missingapi/api/audit.py, missingapi/api/routes.py, missingapi/api/report.py, missingapi/api/views.py, missingapi/agent/loop.py, web/src/components/*

### D-018: A repair that depends on a source that is not answering is UNKNOWN
- Date / phase / commit: 2026-12-11, core build, 80a4370
- Context: When the only sufficient candidate depended on an unavailable source, the search returned NO_PERMITTED_REPAIR marked "verified".
- Decision: Return UNKNOWN with unresolved optimality, and name the source.
- Why: The verdict would be wrong once the source answers again.
- Alternatives considered: none
- Consequences: The workbench shows the repair as Unknown during a fault.
- Files: missingapi/verifier/repair.py, tests/verifier/test_verifier.py
- Symptom: NO_PERMITTED_REPAIR "verified" while the source was down.
- Root cause: Unavailable candidates were treated as ineffective.
- Regression test: tests/verifier/test_verifier.py (unavailable cq_backup_confirmed, ineffective unavailable, forbidden unavailable)

### D-019: The landing page's case data is projected from the fixtures, not hand-written
- Date / phase / commit: 2026-12-11, core build, 1e300f1
- Context: Landing copy must not state facts the product does not report.
- Decision: `python -m missingapi.landing --write` writes `web/src/landing/lastSeatCase.json` from the fixtures and the verifier.
- Why: The header comment in `web/src/landing/content.ts` says every fact comes from the README, the fixtures or architecture.ts.
- Alternatives considered: Hand-written copy. Rejected because it can drift from the fixtures.
- Consequences: Regenerate the file instead of editing it. `tests/test_landing_projection.py` checks it.
- Files: missingapi/landing.py, web/src/landing/lastSeatCase.json, tests/test_landing_projection.py

### D-020: The evaluator runs offline on any folder; public expected answers serve as a control
- Date / phase / commit: 2026-12-11, core build, ee36ca6
- Context: In API mode the evaluator compared against a live audit with AS-4 pending, and the private labels cannot be published.
- Decision: The `--offline` and `--fixtures` options, plus `e2e/public_control_labels.json` for the three public fixtures.
- Why: A public clone needs a reproducible control. The mixed-fixture label was revised twice after it was checked against the architecture text, so its independence is limited (work notes).
- Alternatives considered: none
- Consequences: The README tells readers to use `--offline` when comparing with the published labels.
- Files: e2e/evaluate_independent.py, e2e/public_control_labels.json

### D-021: A replay command freezes a fixture into a bundle, so the tamper check runs without the app
- Date / phase / commit: 2026-12-11, core build, f8d20db
- Context: The tamper check previously needed a running service to produce a bundle.
- Decision: `python -m missingapi.replay bundle` writes model, scope, unavailable, finding and repair. `replay check` recomputes them and exits 0 on a match, 1 on any change and 2 on invalid input.
- Why: The replay claim holds offline.
- Alternatives considered: none
- Consequences: The bundle fields were extended in a4d7ffe (D-041).
- Files: missingapi/replay.py, pyproject.toml (script `missingapi-replay`)

### D-022: TrueForge is detected at runtime and reported as unavailable; it is never claimed
- Date / phase / commit: 2026-12-11, core build, 14f9766
- Context: The design names TrueForge as the agent runtime (architecture §6), but no TrueForge package is installed.
- Decision: `missingapi/agent/trueforge.py::health` checks `find_spec("trueforge")` and reports "TrueForge runtime is not installed." in health output. The investigator uses its own tool loop (`missingapi/agent/loop.py`).
- Why: Honesty: the service does not use TrueForge, so it says so.
- Alternatives considered: none
- Consequences: Any claim of TrueForge use would be false; the README says it is not installed.
- Files: missingapi/agent/trueforge.py, README.md

## Landing page and site (11 December 2026)

### D-023: A landing page at /, the workbench at /workbench, old /#step links forwarded
- Date / phase / commit: 2026-12-11, landing, 46f63ca (tests 04644d5)
- Context: The site opened straight onto the workbench, with no introduction.
- Decision: `web/src/route.ts::resolveView` maps `/` to the landing page, `/workbench` to the workbench and `/judge` to the walkthrough (added later). `/` with a workbench step hash is forwarded to `/workbench#step` by `replaceState`.
- Why: Visitors need context first, and saved links must keep working.
- Alternatives considered: A router library. Not used; the routing is a few lines.
- Consequences: Homepage anchors that reuse a step name (case, investigation, finding, repairs, approval, report) open the workbench on a direct visit. `/#case` is a known instance.
- Files: web/src/route.ts, web/src/main.tsx, web/src/landing/*

### D-024: Aurora background: given a fallback for software renderers, then removed
- Date / phase / commit: 2026-12-11, landing, 4ef530c, 761ddb9
- Context: The React Bits Aurora shader was slow on software WebGL renderers.
- Decision: Software renderers first got a static gradient. When the landing page was rebuilt (D-026), Aurora was no longer used and was deleted.
- Why: Performance; unused code.
- Alternatives considered: none
- Consequences: The shaders still in use (Grainient, Threads) check for WebGL2 and reduced motion (D-033).
- Files: web/src/vendor/reactbits/Aurora.*, web/src/landing/OrbitHero.tsx (later removed)

### D-025: Fonts: Inter, Geist Mono and JetBrains Mono (Archivo for workbench headings); earlier fonts removed
- Date / phase / commit: 2026-12-11, landing, 4a765ef, f3c2b82
- Context: The first landing page used Bricolage Grotesque and IBM Plex Mono, and the workbench used Atkinson Hyperlegible.
- Decision: Switch the landing page to Inter, Geist Mono and JetBrains Mono (`@fontsource-variable/*` 5.3.1). Archivo (`@fontsource/archivo` ^5.3.1) stays for headings. Remove Atkinson once nothing imported it.
- Why: Match the approved landing visual system; drop an unused dependency.
- Alternatives considered: unknown
- Consequences: Fonts are declared once in `web/src/theme/tokens.css` (D-028). Package: @fontsource-variable/inter, geist-mono and jetbrains-mono 5.3.1 (OFL).
- Files: web/package.json, web/package-lock.json, README.md

### D-026: The landing page is a full product tour in a dark visual system approved by the owner
- Date / phase / commit: 2026-12-11, landing, d1f22c6 (tests 05704b9)
- Context: The first landing page did not explain the product loop.
- Decision: A dark, full-width page: hero, feature showcase, principles, module carousel, investigator modes, verdicts, replay, evidence and withdrawal, architecture grid, closing call to action and footer. The owner approved it as the visual reference for the rest of the site.
- Why: Owner direction.
- Alternatives considered: unknown
- Consequences: The workbench was later restyled to match (D-028). GSAP (^3.15.1, Standard no-charge licence) is used for motion.
- Files: web/src/landing/*, web/package.json

### D-027: README rewritten around the product loop, with screenshots and reproduction steps
- Date / phase / commit: 2026-12-11, docs, 96f6d6c, 3b4abf0, 02a443d
- Context: A reviewer must be able to reproduce every reported number.
- Decision: The README covers the problem, what the workbench does, screenshots, an architecture diagram, local run steps, a reproduction table with real counts and the tested revision, and limitations. Design documents live in `docs/design/` with their planning sections removed (8ded6f9).
- Why: Fresh-clone reproducibility.
- Alternatives considered: none
- Consequences: Counts must be refreshed from a clean clone whenever the tests change (D-046, D-047).
- Files: README.md, docs/assets/*, docs/design/*

## Workbench redesign (11 December 2026)

### D-028: Shared theme tokens, a new mark and favicon, and a workbench restyle to match the landing page
- Date / phase / commit: 2026-12-11, redesign, 1c69f3d, 2fd107d, a5cfe55, d79044d
- Context: Clicking "Open the workbench" dropped visitors into a light UI with different fonts and colours, which felt like a different product.
- Decision: `web/src/theme/tokens.css` holds the fonts and the `--ma-*` colour, radius and focus values, and both `landing.css` and `index.css` read them. `web/src/brand/Logo.tsx` holds the mark (red left path #FF6363, white right path) and the `Logo` home link. The favicon is derived from the mark (`web/public/favicon.svg`, plus PNG and touch-icon fallbacks). Workbench styles are scoped under `.wb`. Status colours: ok #5fd39a, gap #f2c14e, bad #ff9157, unknown #b4a9ff. The coral accent is used only for the next step, the current rail step and focus.
- Why: Owner requirement: the workbench must look like the product the visitor came from.
- Alternatives considered: none
- Consequences: New UI must use the tokens, not new hard-coded values. e2e tests click `a.brand` to return home.
- Files: web/src/theme/tokens.css, web/src/landing/landing.css, web/src/index.css, web/src/brand/Logo.tsx, web/public/*, web/index.html, web/src/App.tsx

### D-029: Show which evidence changed after a lookup enters or leaves the inventory
- Date / phase / commit: 2026-12-11, redesign, 7e310b5
- Context: After the interline lookup was added, the verdict changed with no visible reason.
- Decision: The finding screen marks newly added lookups as "New" and shows an "Evidence changed" box naming them.
- Why: The reviewer must see the cause of a verdict change.
- Alternatives considered: none
- Consequences: The App passes a `scopeChange` prop to FindingScreen.
- Files: web/src/App.tsx, web/src/components/FindingScreen.tsx, web/src/components/WorldStrips.tsx

### D-030: The next-step button is named after the action it performs
- Date / phase / commit: 2026-12-11, redesign, a065c61
- Context: A single "Go" button hid what the click would do.
- Decision: `web/src/nextAction.ts` derives the label from `next_action` and the current role. The click behaviour is unchanged.
- Why: Clarity.
- Alternatives considered: none
- Consequences: Tested by `e2e/test_next_step.py`.
- Files: web/src/nextAction.ts, web/src/App.tsx, e2e/test_next_step.py

### D-031: Repair rows show the verified verdict change; "cheapest" appears only when proven
- Date / phase / commit: 2026-12-11, redesign, 8df320e
- Context: The repair screen claimed "cheapest" whether or not the search had proved it.
- Decision: `web/src/repairOutcome.ts` shows "before → after". A different model digest shows "Awaiting verification". A candidate that is unavailable, or a cross-check that disagrees, gives UNKNOWN. A subset that is not sufficient gives INFORMATION_GAP. "Cheapest" is shown only when `optimality == "verified"` and `search.complete`.
- Why: The UI must not claim more than the search proved. The rules were checked against the backend semantics (`tests/api/test_repair_outcome.py`).
- Alternatives considered: none
- Consequences: Keep the UI rules consistent with `missingapi/verifier/repair.py`.
- Files: web/src/repairOutcome.ts, web/src/components/RepairScreen.tsx, tests/api/test_repair_outcome.py

### D-032: Workbench made readable at a glance; introduction before the case
- Date / phase / commit: 2026-12-11, redesign, 3644a3a, 2fa70d9
- Context: The entry screen and evidence lists were dense.
- Decision: The entry screen asks the flight question, states the 18:00 constraint, names both passengers once and offers one action, with the rules and contract behind disclosures. Evidence and repairs use aligned lists. The step rail uses short labels and completion marks. A short introduction precedes the case.
- Why: Stated in the commit messages.
- Alternatives considered: none
- Consequences: The README screenshots were re-shot later (D-047).
- Files: web/src/App.tsx, web/src/components/*, web/src/index.css

### D-033: Landing leads with the last-seat case; shaders mount near the viewport with a static fallback
- Date / phase / commit: 2026-12-11, landing, 176840a
- Context: The case was buried far down the page.
- Decision: True black below the hero. The last-seat case comes right after the hero, with a React Bits Grainient field. The evidence section becomes a ruled table. React Bits Threads lead into the closing button. Shaders mount near the viewport, ignore the pointer, and fall back to a static texture under reduced motion or without WebGL2 (`ShaderField.tsx::canAnimate`).
- Why: Stated in the commit message.
- Alternatives considered: none
- Consequences: Vendor code is under web/src/vendor/reactbits (MIT + Commons Clause, LICENSE.md).
- Files: web/src/landing/*, web/src/vendor/reactbits/*

### D-034: The hero artwork spans the viewport, and its height follows the screen
- Date / phase / commit: 2026-12-11, landing, 4f5e582
- Context: The hero was a fixed 1200×954 box, which showed gutters on wide screens and hid the CTA on phones.
- Decision: Full-bleed section; the ribbon canvas is sized from its rendered bounds; `--hh: clamp(600px, 100svh, 954px)`.
- Why: "Open the workbench" must be on the first screen at every size.
- Alternatives considered: none
- Consequences: `e2e/test_landing.py::test_hero_is_full_bleed_with_the_cta_on_first_paint` enforces it at 1920, 1366, 390 and 320.
- Files: web/src/landing/HeroCanvas.tsx, web/src/landing/landing.css, e2e/test_landing.py

### D-035: Module carousel as a native scroller; component flow canvas; the live preview embeds the real workbench
- Date / phase / commit: 2026-12-11, landing, 4df8bf9
- Context: The module cards were static, and the modes section showed a mock-up.
- Decision: A horizontal scroller with snap points. Each card has its call-path diagram. The closing card is a canvas animation of all nine components (`ComponentFlow.tsx`). `LivePreview.tsx` embeds the running workbench in an iframe. Faint Grainient washes. All motion pauses offscreen and stops under reduced motion.
- Why: Show the real product rather than pictures of it.
- Alternatives considered: none
- Consequences: e2e checks the scroller and the iframe heading.
- Files: web/src/landing/ComponentsCarousel.tsx, ComponentFlow.tsx, LivePreview.tsx, ModuleIcons.tsx, landing.css

### D-036: Hosted demo on Vercel, configured outside the repository
- Date / phase / commit: date unknown, hosting, no repository commit
- Context: Judges need a URL.
- Decision: https://missingapi.vercel.app is deployed automatically from GitHub `main`. The build, Python function and rewrites are set in the Vercel project settings; the repository has no `vercel.json`.
- Why: unknown (set up outside this repository).
- Alternatives considered: unknown
- Consequences: Hosted storage is temporary per instance (README). On 2026-12-12 one deployment served only static files until the project settings were corrected. Deploys can lag the push by several minutes.
- Superseded in part by D-067: the repository now carries `vercel.json`, and the canonical address is https://missingapi.mpst.me.
- Files: README.md (hosted-demo paragraph)

### D-037: Work logs, review notes, raw recordings and labels stay outside the repository
- Date / phase / commit: 2026-12-11, project rule, n/a
- Context: Owner rule.
- Decision: Private material lives in a private workspace and a private submission folder. Only source, tests, fixtures, docs and the replay recording are committed.
- Why: Owner instruction; independent labels must stay private (D-008).
- Alternatives considered: none
- Consequences: Never commit `var/`, `.env`, screenshots from QA, review logs or label files.
- Files: .gitignore

### D-038: Commits are authored only by PrathamKapoor, with no attribution lines
- Date / phase / commit: project rule, all commits
- Context: Owner rule.
- Decision: Every commit is by PrathamKapoor <prathamkapoor027@gmail.com>, with no Co-Authored-By or tool attribution. Pushes go to PrathamKapoor/Missing-API main only when asked, and never force.
- Why: Owner instruction.
- Alternatives considered: none
- Consequences: Check `git config user.name` and `user.email` before committing.
- Files: none

## Acceptance audit, judge walkthrough and homepage (11–12 December 2026)

### D-039: The agent's default scope is the investigator role's inventoried lookups, everywhere
- Date / phase / commit: 2026-12-11, acceptance audit, 3f1bd8a
- Context: The audit found that `python -m missingapi.replay verify` (offline) used every lookup in the fixture, while the service used only the lookups the investigator role may call. The same fixture gave SUFFICIENT offline and INFORMATION_GAP in the service.
- Decision: Add `AGENT_ROLE = "investigator"`, `agent_scope(model)` and `reviewer_only(model, scope)` to `missingapi/contract.py`. `verify()` defaults to `agent_scope(model)`, and `Audit.scope`, `replay.bundle` and `landing._scope` all use it. When a caller passes a wider scope, the Finding carries `reviewer_only` and its headline starts "Reviewer what-if, not the agent's view (adds …):".
- Why: The verdict must describe what the agent can actually see, whichever entry point is used.
- Alternatives considered: Keep the all-lookups default and only document it. Rejected because the offline verdict would contradict the service.
- Consequences: Any new entry point must use `agent_scope` unless it deliberately shows a reviewer what-if.
- Files: missingapi/contract.py, missingapi/verifier/core.py, missingapi/verifier/__init__.py, missingapi/api/audit.py, missingapi/replay.py, missingapi/landing.py, tests/test_audit_findings.py
- Symptom: The default CLI said SUFFICIENT; the service said INFORMATION_GAP for the same fixture.
- Root cause: Two different default scopes.
- Regression test: tests/test_audit_findings.py (scope parity across CLI, service, repairs and bundle; what-if label)

### D-040: Actions outside the decision contract are rejected by the model, not tolerated
- Date / phase / commit: 2026-12-11, acceptance audit, 3f1bd8a
- Context: A world's `valid_actions` could name an action missing from `contract.actions`. The verifier returned SUFFICIENT with that action as the policy, and Z3 agreed.
- Decision: The `FrozenModel` model validator `_actions_are_declared` rejects undeclared actions and duplicate action ids. `verifier/core.verify` repeats the guard at runtime. The service returns 422 for an invalid fixture (`load_model`) and leaves it out of `/api/fixtures` (`fixtures.valid_models()`). The CLI exits 2 with "outside the decision contract".
- Why: A verdict over an action the contract does not allow is meaningless.
- Alternatives considered: Silently drop undeclared actions. Rejected because it would hide a broken fixture.
- Consequences: Fixtures must declare every action they use; the three-world trap test now declares A, B and C.
- Files: missingapi/contract.py, missingapi/verifier/core.py, missingapi/api/audit.py, missingapi/fixtures.py, missingapi/api/routes.py, tests/verifier/test_verifier.py, tests/test_audit_findings.py
- Symptom: The undeclared `allocate_bus_seat` was accepted as the policy with verdict SUFFICIENT.
- Root cause: No check that world actions are a subset of contract actions.
- Regression test: tests/test_audit_findings.py (undeclared action rejected by the model, CLI, service and replay)

### D-041: Gaps found by an independent review of the audit fixes are closed
- Date / phase / commit: 2026-12-11, acceptance audit, a4d7ffe
- Context: A separate review of 3f1bd8a found that a doctored bundle could still pass and that ids could collide.
- Decision: Bundle checks also compare the finding's scope, its unavailable sources and its what-if label, plus the repair's base scope. Lookups and candidates share one id space and must be unique, as must world ids. A candidate the owner has not permitted counts as a reviewer what-if in an explicit scope. The runtime guard refuses a duplicated action. A stored audit that no longer validates gets 409 and is skipped in the list (`valid_audits`).
- Why: Each item was reproduced before it was fixed.
- Alternatives considered: none
- Consequences: Old stored audits may become invisible if they no longer validate.
- Files: missingapi/contract.py, missingapi/verifier/core.py, missingapi/replay.py, missingapi/api/routes.py, e2e/evaluate_independent.py, tests/test_audit_findings.py
- Regression test: tests/test_audit_findings.py (six cases added in a4d7ffe)

### D-042: The independent evaluator refuses an empty or mismatched evaluation
- Date / phase / commit: 2026-12-11, acceptance audit, 3f1bd8a, a4d7ffe
- Context: `e2e/evaluate_independent.py` exited 0 after evaluating zero fixtures.
- Decision: Require a nonempty, unique, one-to-one match between fixture ids and labels. Reject duplicate JSON keys. Treat a `_` key as a comment only when its value is text. In API mode, compare the server's `model_digest` with the local file. Print "Evaluated N of M" and "mismatches=x/N". Exit 2 on a refusal and 1 on any mismatch.
- Why: "0 mismatches" over 0 fixtures is not a pass.
- Alternatives considered: Warn only. Rejected.
- Consequences: Label files must match the fixture folder exactly.
- Files: e2e/evaluate_independent.py, tests/test_audit_findings.py
- Symptom: An empty folder was evaluated with exit 0.
- Root cause: No denominator check.
- Regression test: tests/test_audit_findings.py (empty, missing, extra and duplicate cases)

### D-043: In API mode the last-seat repair stays UNKNOWN until AS-4 is confirmed (accepted, documented)
- Date / phase / commit: 2026-12-11, acceptance audit, documented in fd9821b
- Context: The API-mode evaluator shows one mismatch on the last-seat repair.
- Decision: Keep the behaviour. The service holds back the dependent candidate until the partner confirms AS-4 (D-013). The README explains it, and the published labels describe the offline result.
- Why: The behaviour is correct, and it predates the audit fixes (the pre-fix evaluator showed the same mismatch).
- Alternatives considered: Changing the labels. Rejected because they describe the offline answer.
- Consequences: Use `--offline` to compare with the public labels.
- Files: README.md

### D-044: The duplicate-release test builds its own releasable audit
- Date / phase / commit: 2026-12-11, acceptance audit, 28f0fc9
- Context: The test was skipped whenever the shared demo was not ready.
- Decision: The test investigates in replay mode, answers the partner question as partner_steward ("Confirmed"), resumes to `awaiting_release_approval` with a passing rehearsal, records both approvals, then releases twice with one key and expects one receipt and state `released`.
- Why: A skipped test proves nothing; the e2e suite now has no skips.
- Alternatives considered: none
- Consequences: The test needs the server on 127.0.0.1:8000 and resets the demo.
- Files: e2e/test_api_negative.py
- Regression test: e2e/test_api_negative.py (the test itself)

### D-045: A public judge walkthrough at /judge, computed on every request
- Date / phase / commit: 2026-12-11, judge walkthrough, ccfd933 (header fix 3f13d3d)
- Context: A first-time judge needs to see the core claim in about a minute without the full workbench.
- Decision: `GET /api/judge/check?lookup=none|current|stale` (public, no role headers) in `missingapi/api/judge.py` runs `verify()`, `search_repairs()` and Z3 on each request. The page is `web/src/judge/Judge.tsx`, and values are labelled "Your choice", "Computed now" or "Recorded run". `main.tsx` uses a single lazy Page, because a second lazy component pushed lint above its baseline. On phones the workbench header shows the mode pill on its own row (3f13d3d), because the review found it hidden.
- Why: Use the real verifier rather than a canned animation.
- Alternatives considered: A static story on the landing page (used only for illustrations, D-049).
- Consequences: Expected results: none → INFORMATION_GAP and REPAIR_FOUND [cq_backup_confirmed]; current → SUFFICIENT and NOT_NEEDED; stale → INFORMATION_GAP and REPAIR_FOUND [cq_any_booking]. Z3 agrees in all three; an invalid value is 422.
- Files: missingapi/api/judge.py, missingapi/api/routes.py, web/src/judge/*, web/src/route.ts, web/src/main.tsx, web/src/index.css, web/src/landing/content.ts, web/src/landing/Sections.tsx, web/src/landing/SiteNav.tsx, web/src/landing/landing.css, e2e/test_judge.py

### D-046: The README states the tested revision and the actual counts
- Date / phase / commit: 2026-12-11, docs, fd9821b
- Context: The counts had to come from a clean clone, not the working tree.
- Decision: The tested revision is 3f13d3d: 76 unit and service tests, 29 browser and API tests with none skipped, public evaluation 3 of 3, empty folder exit 2, independent fixtures 11 of 11. The README also gains the hosted-demo limits and the evaluator and scope rules.
- Why: Reproducibility.
- Alternatives considered: none
- Consequences: Since 70ebba8 the e2e suite has 33 tests, so the README count is out of date until it is refreshed from a clean clone.
- Files: README.md

### D-047: README screenshots re-shot from the running build
- Date / phase / commit: 2026-12-12, docs, 267e300
- Context: The three workbench images still showed the light UI from before the redesign.
- Decision: Re-shoot them from a scripted replay journey at 1440 px, clipped to `main` plus 32 px, as WebP at quality 82. Captions and alt text are rewritten. The script stays outside the repository; `hero.webp` is unchanged.
- Why: Screenshots must match the shipped UI.
- Alternatives considered: Full-page shots. Rejected because they include the navigation and footer.
- Consequences: Re-shoot after any visible change to the workbench.
- Files: README.md, docs/assets/conflicting-decisions.webp, repair-comparison.webp, withdrawn-release.webp

### D-048: The homepage explains the product before the workbench
- Date / phase / commit: 2026-12-12, homepage, 1c06255
- Context: First-time visitors could not tell what the product does, where it would be used or why it matters.
- Decision: The hero keeps "Could the agent have known?". Its supporting line becomes "Missing API checks whether an AI agent had the information it needed to make a decision and shows what could resolve the gap.", with the links "See an example" (`#example`) and "Try the interactive walkthrough" (`/judge`). `web/src/landing/Story.tsx` adds `RefundExample`, `UseCases`, `HowItWorks` and `Faq`, styled in `story.css`.
- Why: Owner brief.
- Alternatives considered: Replacing the hero. Rejected because the brief required keeping it.
- Consequences: The hero no longer has the "See the last-seat case" link; it remains in the closing call-to-action block.
- Files: web/src/landing/Story.tsx, web/src/landing/story.css, web/src/landing/Landing.tsx, web/src/landing/Hero.tsx

### D-049: The refund, parcel and access stories are illustrations and are labelled so
- Date / phase / commit: 2026-12-12, homepage, 1c06255
- Context: The verifier never ran on these stories.
- Decision: Each one is visibly labelled as an illustration. Only the airline case and `/judge` are computed. The FAQ says time and cost savings were not measured.
- Why: The repository contains no measured evidence of savings, and presenting the stories as computed would be false.
- Alternatives considered: Making the refund case a real fixture. Not done in this phase.
- Consequences: Do not describe these stories as verified unless fixtures and tests are added.
- Files: web/src/landing/Story.tsx

### D-050: The FAQ uses a heading with a disclosure button, the first answer starts open, and a direct /#faq visit scrolls after render
- Date / phase / commit: 2026-12-12, homepage, 1c06255
- Context: A heading inside `<summary>` gives poor heading semantics. A direct visit to `/#faq` arrived before React had rendered the section.
- Decision: Each question is `<h3><button aria-expanded aria-controls>` with a `role="region"` answer hidden when closed; open state starts as `{0}`. `Landing.tsx` scrolls to and focuses `location.hash` on mount.
- Why: This follows the WAI-ARIA accordion pattern, and the deep link has to work.
- Alternatives considered: Native `<details>`. Rejected because of the heading semantics.
- Consequences: A new in-page section needs `tabIndex={-1}` to take focus.
- Files: web/src/landing/Story.tsx, web/src/landing/Landing.tsx
- Symptom: `/#faq` loaded at the top of the page.
- Root cause: The section did not exist yet when the browser processed the URL fragment.
- Regression test: e2e/test_landing.py::test_faq_direct_link_first_answer_open_and_keyboard_toggle

### D-051: The top nav is trimmed to six destinations plus Walkthrough, with narrow-desktop rules
- Date / phase / commit: 2026-12-12, homepage, bae617c (tests 70ebba8)
- Context: At 1440 px the links wrapped, and at 961 px the Workbench button was clipped.
- Decision: The nav is Example, Use cases, How it works, Airline case, Replay and FAQ, with Walkthrough (`/judge`) beside GitHub. The other sections are reachable from the footer. Labels never wrap. From 961 to 1240 px the gaps tighten; from 961 to 1099 px the GitHub link is hidden; from 961 to 1060 px Replay is hidden. The footer and phone menu link to the FAQ and the walkthrough.
- Why: Measured with no clipping or overlap at 961, 1024, 1100, 1180, 1280, 1366, 1440 and 1920 px.
- Alternatives considered: Moving the burger-menu breakpoint. Rejected because it would change the shared landing.css breakpoints.
- Consequences: Re-run the width check after adding a nav link.
- Files: web/src/landing/SiteNav.tsx, web/src/landing/Sections.tsx, web/src/landing/story.css, e2e/test_landing.py

### D-052: decisions.md, flow.md and handoff.md are kept in the repository root, covering the whole project
- Date / phase / commit: 2026-12-12, documentation, d665a17 (first version), 87dae4a (full-history rebuild)
- Context: The documentation rules require these files, and the owner asked that they cover everything done and why.
- Decision: Create the three files, then rebuild them from the full history.
- Why: Owner instruction.
- Alternatives considered: none
- Consequences: Future sessions append decisions here and update flow.md in the same commit as the code change.
- Files: decisions.md, flow.md, handoff.md


### D-053 — Ship the Vercel entry point and rewrites with the source
- The static GitHub build lacked the Python function and rewrites included in the working manual deployment.
- The root configuration builds the existing web client and maps direct workbench, judge and API requests. The Python entry point completes each investigator step before returning its response. The local launcher keeps its existing background execution mode.
- The integration test verifies rewrite parameters, per-browser isolation and the recorded clarification checkpoint. Hosted rollout remains separate.
- Implementation: 5912e44 and eebacfc. This supersedes the deployment configuration in D-036.

### D-054 — Verify the refund decision in the backend while the UI awaits approval
- Reuse the synthetic refund fixture. A hidden ledger causes an information gap. An unavailable ledger returns Unknown and withholds recommendations. A usable ledger distinguishes the allowed decisions.
- The refund drill records a pause, restoration and recheck. The owner-facing report names the fallback while evidence is unavailable.
- The candidate uses the exact published frontend and its existing browser expectations. The earlier draft that connects the homepage to the new endpoint remains separate pending owner validation.
- Implementation: 35f972d, b11731a and 4b605c3.


### D-055 — Keep the documented Unix launcher executable
- The documented `./scripts/run.sh` command requires Git to mark the launcher as executable in fresh checkouts.
- The change restores that mode. A clean Linux checkout installed the dependencies, built the frontend and served all three pages.
- Implementation: c51afa7.

## D-056 — Keep hosted model spending disabled
The hosted adapter refuses explicit live probes and live investigation requests. The public role picker simulates actors and is unsuitable for identity verification. No real credentials or customer records belong in this demo.

## D-057 — Bound history without changing the audit
Measure compact UTF-8 JSON before provider generation options. Cap it at 65,536 bytes. Omit older read-only exchanges in whole pairs with an explicit notice. Keep the latest two exchanges, contract, human answers and consequential operations. Refuse oversized required context. This is a request size limit, not token accounting.

## D-058 — Keep spreadsheet imports offline
Accept reviewed synthetic cases in a strict text CSV alongside an explicit JSON policy. The author supplies valid actions for each situation. A consistent model can still encode a mistaken policy. Keep new cases outside the public demo by default.

## D-059 — Separate decision-table accuracy from investigation performance
Reviewers can inspect synthetic valid-action sets. Runtime investigators cannot. Compare a direct reviewer with the verifier on fixed tables separately from scripted versus live tool selection on an outage. Count malformed answers and provider failures. Never infer agent superiority from checker results.

## D-060 — Homepage visual pass stays local on its own branch
The art-direction pass changes only the homepage, on branch `ui/homepage-07` from the release candidate `5ee8474`. /judge and /workbench stay frozen. Nothing is pushed or deployed until the owner validates it visually.

## D-061 — Manrope is the homepage's single voice
Manrope Variable (OFL, self-hosted through Fontsource) sets every heading, paragraph and control on the homepage under `.ma-root.ma-landing`. Geist Mono is kept for literal code and identifiers only. One type scale (hero, title, subhead, lead, body, control, caption, code) replaces per-section sizes. Implementation: 93ea68f.

## D-062 — One centred hero silhouette and one primary action
The hero artwork is seven granular strokes of one thickness, mirrored through a shared optical centre and scaled uniformly from its visible bounds; phones get a steeper portrait variant. A fan and a cut ribbon were rendered and measured as alternatives. All three kept the red centre within 0.4% of the width of the title centre; the strokes were kept for their even rhythm. The primary action is "Try the walkthrough"; the workbench becomes a quiet link. Test change: the hero tests expect the new actions and reach the example from the navigation; a new test keeps the red centre within 3% of the width of the title centre. Implementation: cb308e9.

## D-063 — Core destinations in the nav, the rest under More
Example, Use cases, How it works and FAQ stay in the bar; Airline case, Replay and GitHub move into a keyboard-operable More disclosure. The phone menu keeps every destination. The bar condenses into a centred pill on scroll (c57c748). Test added: the More menu opens, moves focus in order, closes on Escape and follows a link. Implementation: bdd690c.

## D-064 — Results strip: every card legible, selection by light not dimming
The "Every result has a name" strip faded 30% of its width at each side, and secondary text in its cards sat at 2.1:1 contrast. The owner's screenshot showed neighbours practically invisible and the subtitle off centre. Fixes:
- A global 72ch paragraph measure left centred subtitles pinned left by up to 247px. Centred headings now centre the paragraph box (df38dc2).
- Cards sit on their own dark plates with text at 4.5:1 or better. The selected card gets a warm border, a glow and a heavier name. Section spacing drops by about 290px at desktop widths. Under reduced motion the strip has no transitions (e8a29a7).
- Keyboard focus scrolled the clipped strip on top of its transform and moved the selected card 962px off centre. The strip now uses `overflow: clip` plus a scroll guard (e8a29a7).
- After an independent review, the edge fade scales with width (9%, 48–160px), so it covers only the clipped tails of the outermost cards (fd064c6). A second review found the opening quote mark touching the text on phones and tablets; the quote is indented there (0a0391d).
- A homepage-wide audit for masks, dimming, blur, contrast and alignment also found two other off-centre subtitles (fixed by the same rule) and the command window's placeholder and hint text below 4.5:1 (8acc349).
Test added (equal or stronger): subtitle centring, fade width no more than max(64px, 12%), contrast on every card centred outside the fade, and keyboard selection centring at 1440, 2560 and 390px.

## D-065 — The refund example is one fork checked by the verifier
The homepage refund example draws a single timeout that forks into "Already paid" and "Never received". "Check settlement" calls `/api/judge/refund` for the hidden-ledger and authorised-lookup cases and prints the computed verdicts with the Z3 result; "What if the ledger is down?" fetches the modelled outage and shows Unknown with the fallback. A failed request shows an error with "Try again"; nothing is hard-coded. Phones get a vertical drawing. Tests: the fork checks settlement with the verifier, and reports a service failure then retries. Implementation: fbd14c9.

## D-066 — Illustrative use cases ask what you would check first
The applications section is a two-tab selector (Delivery, Access) with arrow, Home and End keys, and a reveal button for the check that settles each case. It is labelled "Illustrative use cases"; the verifier does not run on these stories. Section titles that are left-aligned get a 26ch measure, and the architecture grid's padding drops from 196px to 140px (a0999ca). Test: the selector switches by keyboard and reveals the check. Implementation: 74d7afe.

## D-067 — Hosted dependencies in the repository and missingapi.mpst.me as the canonical address
Production returned Vercel 404 for every `/api/*` route while the static site served. `requirements.txt` now lists the hosted function's dependencies, and a test keeps it in step with `pyproject.toml` (04d3dbf). Pages name https://missingapi.mpst.me as canonical, with Open Graph and Twitter tags and a 1200×630 preview captured from the hero (e14351e). Historical evidence that mentions the Vercel address is unchanged; DNS and the Vercel domain were not touched.

## D-068 — The walkthrough describes the 120-second limit as the lookup's, not as a guarantee
The walkthrough said each result "must be at most 120 seconds old", while its stale step shows a view only 90 seconds behind that is already wrong. It now says the lookup's answers may be up to 120 seconds old and that an answer inside that limit can still miss a recent change, matching the homepage FAQ. AS-5 (current status at decision time) is unchanged. The browser check asserts the new sentence. Found by the independent README review. Implementation: 3f245ba.

## D-069 — README rebuilt for first-time judges
The README leads with the question and the airline result, then the walkthrough with its exact button labels, the six investigation stages, safeguards, architecture, failure handling, local setup and reproduction. Counts come from one clean clone at 86fe674; earlier totals are labelled with their own commits. The shields badges with stale totals were removed. Screenshots were recaptured from the production build at 2× (1440px, plus one 390px view) and the four old images deleted. Headings "System architecture", "Run it locally" and "Reproduce the reported results" are kept because the deck links to their anchors.

## D-070 — Share temporary workbench state across Vercel instances

Keep local SQLite semantics and store a private compressed snapshot per browser in Vercel Blob. Never send a success response for a changed workspace before saving it. If the delivery ETag differs from the API version, retry once only after reading the API version and comparing the stored bytes with the original. Reject conflicting writes. Public checks need no cookie or storage. This is a bounded synthetic demo, with extra network latency and no promise of permanent retention.
