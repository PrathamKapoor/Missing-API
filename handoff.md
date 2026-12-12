# Project Handoff

## Hosted session repair

Production uses the private missingapi-sessions store. The workbench restores the SQLite file and JSON evidence on each request, then conditionally saves changes. Keep the token server-side. Test with the same browser and hostname through the AS-4 question, steward answer, resume and reload. Run `python -m pytest tests/test_shared_demo.py -q` for cross-instance recovery, failure and conflicting writes. The earlier instance-local defect below describes the previous release.

## Homepage visual pass (historical)

Branch `ui/homepage-07`, on top of candidate `5ee8474`. Done: compact nav, Manrope type, hero recomposition, More menu, and the results strip and alignment fixes (D-060 to D-064). 36 browser checks passed; lint is at the 24-warning baseline. Before/after captures, audits and the independent reviews are kept in the private workspace outside the repo. Since then: the refund fork (fbd14c9), the use-case selector (74d7afe), the section-title consistency pass (a0999ca), the hosted dependency list (04d3dbf), the canonical domain and social preview (e14351e), the freshness wording on the walkthrough (3f245ba) and new README screenshots (86fe674). Clean-clone gates at 86fe674: 116 unit and service tests, 39 browser checks, 24 lint warnings, 10/10 local route checks, 3/3 public fixtures, refund drill passed, replay match and tamper rejection. The README was rewritten for the release. Not done: a screen recording. Historical production defect (13 Dec 2026, release 660d95c): the hosted workbench keeps sessions in each function instance's `/tmp`, so after an investigation starts a later request can reach another instance and answer 404 "Audit not found" (reproduced 3 of 3 times at the clarification step). The walkthrough and the public verdict routes are stateless and pass. Fixing it needs shared session storage configured in Vercel.

## Current release candidate

Latest local follow-up through 7e339ab supersedes historical deployment and test notes below. Use the [evidence and commands](docs/design/remediation-evidence.md#follow-up-verification). New work covers offline hosted enforcement, context limits and telemetry, read-only deployment checks, CSV import, the release case and two separate evaluation protocols. 92 unit/service and 33 browser/API checks passed in their respective runs. No frontend changes. Still open: hosted rollout and route checks, fresh live trials, human video and timed reviews. Preserve the UI until owner validation and keep publishing separate.

- The branch `build/ui-unchanged` starts at published documentation commit `317be17`. The sections below preserve the original project history.
- The candidate adds repository-owned Vercel routing and the Python adapter, the refund verifier endpoint, the hold-and-escalate report, and an evidence runner. The published frontend is the review baseline. The earlier refund homepage wiring is preserved in the separate local draft at `e617896`.
- See [build evidence](docs/design/remediation-evidence.md) for verified results and outstanding submission evidence. The build remains local pending owner review. The clean Linux launch, 79 unit and service tests, 33 browser and API tests, three public controls and offline bundle verification passed.

## 1. Current Phase
- Phase: post-submission hardening and homepage clarity. The repo has no formal phase numbers; `flow.md` "Project history by phase" lists the phases so far: design and core build, landing page and redesign, acceptance audit, judge walkthrough and homepage.
- Latest subphase: the homepage explanation (refund example, use cases, how it works, FAQ), followed by rebuilding these three documents to cover the whole project.
- Overall objective: The Missing API checks whether an AI agent had the information it needed to make one bounded decision. A deterministic verifier decides this and Z3 checks it. Where the agent lacked information, the product proposes, rehearses and releases the cheapest permitted repair, with two human approvals. The demonstration case is a synthetic airline last-seat decision.
- Status: complete. `main` and the hosted demo match the latest pushed commit.

## 2. Work Completed
Whole project, in order. The decision numbers refer to `decisions.md`; the call order is in `flow.md`.
- **Design (D-001 to D-005):** The scope is one bounded decision on synthetic airline data. The verifier groups worlds by what the agent can observe and intersects their valid actions, producing an inclusion-minimal witness. Z3 checks the result independently. Repair candidates must be permitted by the data owner and are searched cheapest first, with ties shown; "cheapest" is claimed only after a complete search.
- **Core build (D-006 to D-022):** Pieces built:
  - the shared pydantic contract and the airline fixtures;
  - the verifier, repair search and offline replay;
  - eleven independent fixtures whose expected labels are kept private;
  - the FastAPI and SQLite service with role headers, a synthetic partner for rehearsals and idempotent release;
  - the React workbench;
  - one-command launchers;
  - the AS-5 freshness assumption and the lag fixture;
  - background investigations and the AS-4 partner question;
  - a recorded live run as the default investigator;
  - repair search required before approval, and released receipts marked superseded;
  - Unknown for an incomplete catalog or an unavailable source;
  - the landing-data projection, the evaluator's offline mode with public control labels, and `replay bundle`.

  TrueForge is detected at runtime and reported as unavailable.
- **Landing page and redesign (D-023 to D-035):** The landing page moved to `/` and the workbench to `/workbench`. The landing page became a full product tour in the dark visual system the owner approved. Theme tokens, the logo mark and the favicon are now shared, and the workbench was restyled to match. The workbench also shows which evidence changed, names the next-step button after its action, shows the verified verdict change on each repair, and reads more easily at a glance. On the landing page, the case comes first, the hero is full-bleed, and there are a module scroller, a component-flow canvas and a live preview of the real workbench.
- **Acceptance audit (D-039 to D-044):** One default scope (`agent_scope`) everywhere; actions outside the contract rejected; fixes for the gaps an independent review found; the evaluator refuses empty or mismatched runs; the AS-4 mismatch in API mode is accepted and documented; the duplicate-release test is self-contained.
- **Judge walkthrough (D-045):** `GET /api/judge/check?lookup=none|current|stale` is computed on every request, and the `/judge` page labels each value "Your choice", "Computed now" or "Recorded run". The investigator mode pill is visible on phones.
- **README (D-046, D-047):** The tested revision is 3f13d3d with its counts, and the workbench screenshots were re-shot from the dark UI.
- **Homepage (D-048 to D-051):** A new hero line and links, the refund example, use cases, how it works, the FAQ at `/#faq`, the trimmed navigation, and footer and menu links to the FAQ and the walkthrough.
- **Documentation (D-052):** These three files, rebuilt to cover the whole project.
- Non-obvious: the refund, parcel and access stories are labelled illustrations. Only the airline case and `/judge` are computed.

## 3. Files Changed
The table lists files changed since the acceptance audit (3f1bd8a onward). For files from earlier phases, see the Files line of each decision D-001 to D-038 and the phase tables in `flow.md`.

| Path | Change | Why it matters |
|---|---|---|
| missingapi/contract.py | `AGENT_ROLE`, `agent_scope`, `reviewer_only`, `Finding.reviewer_only`, model validator | Every entry point depends on this scope and validation |
| missingapi/verifier/core.py | default scope, action guard, what-if headline | Core verdict logic |
| missingapi/api/audit.py | `Audit.scope` = `agent_scope`; `load_model` 422 | Service scope |
| missingapi/api/routes.py | `/api/fixtures` via `valid_models()`; `valid_audits`; 409 in `audit_for`; `/api/judge/check` | API surface |
| missingapi/api/judge.py | new | Judge computation |
| missingapi/fixtures.py | `valid_models()` | Fixture listing skips invalid models |
| missingapi/replay.py | bundle scope; `finding_fields`/`repair_fields` include scope fields | Offline replay parity |
| missingapi/landing.py | `_scope` uses `agent_scope` | Generates `web/src/landing/lastSeatCase.json` (`python -m missingapi.landing --write`) |
| e2e/evaluate_independent.py | guards and denominators | Evaluation honesty |
| e2e/test_api_negative.py | self-contained duplicate release | No skipped tests |
| e2e/test_judge.py | new | Judge API + journey at 1440 and 390 |
| e2e/test_landing.py | hero links updated; 4 new tests | Homepage regression |
| tests/test_audit_findings.py | new | Audit regressions |
| tests/verifier/test_verifier.py | trap declares actions A, B, C | Valid fixture under D-040 |
| web/src/judge/Judge.tsx, judge.css | new | `/judge` page |
| web/src/route.ts, web/src/main.tsx | `JUDGE_PATH`, single lazy Page | Routing |
| web/src/landing/Story.tsx, story.css | new homepage sections and nav width rules | Homepage |
| web/src/landing/Landing.tsx, Hero.tsx, SiteNav.tsx, Sections.tsx | section order, hero copy, nav, footer | Homepage |
| web/src/index.css | phone mode pill | Workbench header |
| README.md, docs/assets/*.webp | counts, tested revision, screenshots | Public docs |
| decisions.md, flow.md, handoff.md | new, then rebuilt to cover the whole project | Kept current every session (D-052) |

## 4. Current Architecture / State
See `flow.md` for call trees. Summary:
- Backend: FastAPI app from `missingapi/api/routes.py::create_app`, SQLite store at `<MISSINGAPI_HOME>/missingapi.sqlite3` (default `var/`), content-addressed artifacts. Auth by `X-Principal` and `X-Role` headers (roles: service_owner, partner_steward, qa, investigator, evaluator).
- Investigator: `missingapi/agent/loop.py`, provider chosen by `select_route` (live Gemini / replay of `recordings/<fixture>.json` / scripted). Replay is the default and needs no key. The model can call tools but never writes a verdict.
- Verifier: `missingapi/verifier/core.py` (+ `smt.py` Z3 cross-check, `repair.py` cheapest-first repair search). Rehearsal against a synthetic partner in `missingapi/sandbox.py`.
- Frontend: Vite 8 + React 19 + TS in `web/`; `/` landing, `/workbench` workbench (steps in hash), `/judge` walkthrough. Built `web/dist` is served by the FastAPI catch-all.
- Hosted: https://missingapi.mpst.me (canonical) deploys automatically from GitHub `main`. `vercel.json` builds `web/dist` and rewrites `/api/*` to `api/index.py`; `requirements.txt` lists the function's dependencies. Hosted storage is temporary per instance.
- Invariants: verdicts use `agent_scope` unless labelled what-if; Unknown is never replaced by a guess; approvals bind to a `bundle_digest` and any revision voids them; release is idempotent per key.

## 5. Decisions Made
D-001 to D-052 in `decisions.md`. The most important to preserve: D-003 (gap semantics, never pairwise), D-005 and D-031 (claim "cheapest" only when proven), D-007 and D-018 (Unknown instead of a false "no repair"), D-008 (labels stay private), D-019 (landing facts are projected from the fixtures), D-039 and D-040 (scope and contract validation), D-042 (evaluator refusals), D-049 (illustrations stay labelled).

## 6. Requirements and Constraints
- Commits only as PrathamKapoor <prathamkapoor027@gmail.com>; no Co-Authored-By or any tool/AI attribution in commits, docs or PRs. Push only when asked; never force-push.
- Never commit secrets, `.env`, runtime DBs (`var/`), private work logs, raw recordings of sessions, screenshots or review logs. Private work lives outside the repo (a private workspace, a private submission folder).
- Never commit `paper/`, `research/` or `.tex` files.
- Keep the full-width animated hero and its reduced-motion behaviour; keep `/judge` reachable from the homepage.
- Keep oxlint at the 25-warning baseline (0 errors).
- Do not claim measured time or cost savings (none measured).
- Data is synthetic; airline, partner and passengers are fictional.

## 7. Testing and Verification
Run on 2026-12-12 against the app served on 127.0.0.1:8000 from this tree (commit 70ebba8 content):
- `cd web; npm run build` → built OK. `npm run lint` → 0 errors, 25 warnings (baseline).
- `python -m pytest tests -q` → 76 passed, 1 warning.
- `python -m pytest e2e -q -rs` → 33 passed, 0 skipped.
- `python -m pytest e2e/test_landing.py e2e/test_judge.py -q` → 20 passed.
- Browser script (private, kept outside the repo) locally and against https://missingapi.vercel.app at 1440 and 390: hero link → `/judge`; none → INFORMATION_GAP; current → "The change request is withdrawn"; stale → INFORMATION_GAP; keyboard focus ring on every stop; direct `/#faq` lands on the FAQ with the first answer open; `/workbench` loads with no page errors.
- Hosted API (curl): `/api/judge/check` none → INFORMATION_GAP/REPAIR_FOUND, current → SUFFICIENT/NOT_NEEDED, stale → INFORMATION_GAP/REPAIR_FOUND, Z3 agrees in all; `lookup=bogus` → 422; `/api/fixtures` without headers → 401.
- Not tested on the hosted site: a full workbench investigation through approvals and release.
- Earlier (3f13d3d, clean clone): public evaluation 3/3, 0 mismatches; private 11/11; bundle check exit 0; tampered bundle exit 1; empty folder exit 2. Parity runner over 500 seeds: 0 disagreements.

## 8. Known Issues / Risks
Confirmed:
- README results table still says e2e "29 passed"; the suite now has 33 tests (4 added in 70ebba8). README tested revision is 3f13d3d.
- In API mode the evaluator reports 1 mismatch: the last-seat repair is UNKNOWN in the service because candidates wait for the partner to confirm AS-4. Pre-existing and documented in the README.
- Vercel deploys from `main` with a delay; one deploy (after 70ebba8) briefly served only static files (all non-root routes 404) until the project settings were corrected outside the repo. The repo itself has no Vercel config.
- The local server started for testing (port 8000) has stopped (exit code 4); restart with `python -m missingapi.serve --host 127.0.0.1 --port 8000 --reset-demo` before running e2e.
Possible:
- Adding nav links can reintroduce clipping between 961 and 1240 px (see D-051).

## 9. Unfinished Work
- Update the README results table to 33 e2e tests and a new tested revision (needs a clean-clone run).
- Human-only items for the submission video: real approval clicks by a person, narration and editing, and three timed first-time testers. The recording plan is kept outside the repo.
- Queued, not started: client acceptance pass from `Missing_API_Client_Audit.html` (in Downloads; audited revision 02a443d). Start only when the owner confirms.

## 10. Next Subphase
1. Confirm with the owner which of the unfinished items comes next.
2. For the README refresh: fresh clone of `main`, `pip install -e .`, `npm ci`, build, lint, `pytest tests`, start the server from the clone, `pytest e2e`, public evaluator; then update counts and the tested revision.
3. For the client acceptance pass: read the audit HTML, diff HEAD against 02a443d, re-check items already covered by the redesign (shared mark/favicon, Go labels, status colours) before changing anything.
Expected outcome: README matching real counts; audit items closed with tests.

## 11. Critical Context
- Default scope is `agent_scope`; do not reintroduce an all-lookups default (D-039).
- `/api/judge/check` is intentionally public; all other audit routes need `X-Principal`/`X-Role`.
- Old `/#approval`-style links redirect to `/workbench#approval` (`resolveView` in `web/src/route.ts`, step names: case, investigation, finding, repairs, approval, report). New homepage anchors must not use those names. Known quirk: `case` is a step name, so a direct visit to `/#case` opens the workbench, while clicking the in-page `#case` link stays on the homepage (no reload).
- `web/src/landing/lastSeatCase.json` is generated by `python -m missingapi.landing --write`; do not hand-edit.
- Private tools and evidence: the private `qa` folder (screenshot and journey scripts), the private `evaluator` folder (private labels).

## 12. Agent Instructions
- Repository state: `main` at the latest documentation commit (code unchanged since 70ebba8), working tree clean, hosted site serving the same build.
- Inspect first: `decisions.md`, `flow.md`, `README.md`, `missingapi/contract.py`, `missingapi/api/routes.py`, `web/src/landing/Landing.tsx`.
- Do not rewrite: the verifier, scope and validation logic; the hero; the judge walkthrough; the e2e tests' expectations without updating `decisions.md`.
- Preserve: authorship rules, synthetic-data labelling, lint baseline, no-skip e2e suite.
- Next objective: whichever unfinished item the owner picks (section 9).
