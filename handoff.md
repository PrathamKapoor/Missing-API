# Project Handoff

## 1. Current Phase
- Phase: post-submission hardening and homepage clarity (no formal phase number in the repo).
- Subphases completed this session: acceptance-audit fixes; judge walkthrough at `/judge`; README refresh and screenshots; homepage explanation (refund example, use cases, how it works, FAQ).
- Overall objective: The Missing API checks whether an AI agent had the information it needed to make a decision (verifier + Z3), and proposes, rehearses and releases the cheapest permitted repair with two human approvals. Demo case: airline last seat (synthetic).
- Status: complete. Repository and hosted demo are at commit 70ebba8 (plus the commit that adds these three docs).

## 2. Work Completed
- **Scope parity (D-001):** `agent_scope(model)` in `missingapi/contract.py` is the default scope for `verify()`, the service (`Audit.scope`), replay bundles and landing data. A wider scope is labelled "Reviewer what-if, not the agent's view (adds …):" and fills `Finding.reviewer_only`.
- **Contract validation (D-002):** `FrozenModel._actions_are_declared` rejects undeclared actions and duplicate ids; runtime guard in `verifier/core.verify`; service 422 for invalid fixtures, 409 for invalid stored audits; CLI exit 2.
- **Evaluator (D-003):** `e2e/evaluate_independent.py` refuses empty/mismatched evaluations, prints "Evaluated N of M", checks `model_digest` in API mode.
- **Duplicate-release test (D-004):** builds its own releasable audit; the e2e suite has no skips.
- **Judge walkthrough (D-005, D-006):** `GET /api/judge/check?lookup=none|current|stale` computes on every request; `/judge` page labels "Your choice / Computed now / Recorded run".
- **Phone header (D-007):** investigator mode pill always visible.
- **README (D-008):** tested revision 3f13d3d and counts at fd9821b; three workbench screenshots re-shot from the dark UI at 267e300.
- **Homepage (D-009 to D-012):** new hero line and links ("See an example", "Try the interactive walkthrough"); `RefundExample`, `UseCases`, `HowItWorks`, `Faq` in `web/src/landing/Story.tsx`; nav trimmed to six links plus Walkthrough; footer and phone menu link to the FAQ and walkthrough; direct `/#faq` scrolls and focuses.
- Non-obvious: the refund/parcel/access stories are illustrations only (labelled); only the airline case and `/judge` are computed.

## 3. Files Changed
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
| tests/verifier/test_verifier.py | trap declares actions A, B, C | Valid fixture under D-002 |
| web/src/judge/Judge.tsx, judge.css | new | `/judge` page |
| web/src/route.ts, web/src/main.tsx | `JUDGE_PATH`, single lazy Page | Routing |
| web/src/landing/Story.tsx, story.css | new homepage sections and nav width rules | Homepage |
| web/src/landing/Landing.tsx, Hero.tsx, SiteNav.tsx, Sections.tsx | section order, hero copy, nav, footer | Homepage |
| web/src/index.css | phone mode pill | Workbench header |
| README.md, docs/assets/*.webp | counts, tested revision, screenshots | Public docs |
| decisions.md, flow.md, handoff.md | new | Session documentation |

## 4. Current Architecture / State
See `flow.md` for call trees. Summary:
- Backend: FastAPI app from `missingapi/api/routes.py::create_app`, SQLite store at `<MISSINGAPI_HOME>/missingapi.sqlite3` (default `var/`), content-addressed artifacts. Auth by `X-Principal` and `X-Role` headers (roles: service_owner, partner_steward, qa, investigator, evaluator).
- Investigator: `missingapi/agent/loop.py`, provider chosen by `select_route` (live Gemini / replay of `recordings/<fixture>.json` / scripted). Replay is the default and needs no key. The model can call tools but never writes a verdict.
- Verifier: `missingapi/verifier/core.py` (+ `smt.py` Z3 cross-check, `repair.py` cheapest-first repair search). Rehearsal against a synthetic partner in `missingapi/sandbox.py`.
- Frontend: Vite 8 + React 19 + TS in `web/`; `/` landing, `/workbench` workbench (steps in hash), `/judge` walkthrough. Built `web/dist` is served by the FastAPI catch-all.
- Hosted: https://missingapi.vercel.app deploys automatically from GitHub `main`; deploy configuration (Python function, rewrites) lives in the Vercel project settings, not in the repo. Hosted storage is temporary per instance.
- Invariants: verdicts use `agent_scope` unless labelled what-if; Unknown is never replaced by a guess; approvals bind to a `bundle_digest` and any revision voids them; release is idempotent per key.

## 5. Decisions Made
D-001 to D-013 in `decisions.md`. Most important to preserve: D-001 (scope), D-002 (contract validation), D-003 (evaluator refusals), D-010 (illustrative stories stay labelled).

## 6. Requirements and Constraints
- Commits only as PrathamKapoor <prathamkapoor027@gmail.com>; no Co-Authored-By or any tool/AI attribution in commits, docs or PRs. Push only when asked; never force-push.
- Never commit secrets, `.env`, runtime DBs (`var/`), private work logs, raw recordings of sessions, screenshots or review logs. Private work lives outside the repo (`C:\Projects\MissingAPI-work`, `C:\Projects\MissingAPI-submission`).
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
- Browser script (private, MissingAPI-work/qa/home_judge_flow.py) locally and against https://missingapi.vercel.app at 1440 and 390: hero link → `/judge`; none → INFORMATION_GAP; current → "The change request is withdrawn"; stale → INFORMATION_GAP; keyboard focus ring on every stop; direct `/#faq` lands on the FAQ with the first answer open; `/workbench` loads with no page errors.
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
- Adding nav links can reintroduce clipping between 961 and 1240 px (see D-012).

## 9. Unfinished Work
- Update the README results table to 33 e2e tests and a new tested revision (needs a clean-clone run).
- Human-only items for the submission video: real approval clicks by a person, narration and editing, and three timed first-time testers. Plan in `C:\Projects\MissingAPI-submission\recording-plan.md` (outside the repo).
- Queued, not started: client acceptance pass from `Missing_API_Client_Audit.html` (in Downloads; audited revision 02a443d). Start only when the owner confirms.

## 10. Next Subphase
1. Confirm with the owner which of the unfinished items comes next.
2. For the README refresh: fresh clone of `main`, `pip install -e .`, `npm ci`, build, lint, `pytest tests`, start the server from the clone, `pytest e2e`, public evaluator; then update counts and the tested revision.
3. For the client acceptance pass: read the audit HTML, diff HEAD against 02a443d, re-check items already covered by the redesign (shared mark/favicon, Go labels, status colours) before changing anything.
Expected outcome: README matching real counts; audit items closed with tests.

## 11. Critical Context
- Default scope is `agent_scope`; do not reintroduce an all-lookups default (D-001).
- `/api/judge/check` is intentionally public; all other audit routes need `X-Principal`/`X-Role`.
- Old `/#approval`-style links redirect to `/workbench#approval` (`resolveView` in `web/src/route.ts`, step names: case, investigation, finding, repairs, approval, report). New homepage anchors must not use those names. Known quirk: `case` is a step name, so a direct visit to `/#case` opens the workbench, while clicking the in-page `#case` link stays on the homepage (no reload).
- `web/src/landing/lastSeatCase.json` is generated by `python -m missingapi.landing --write`; do not hand-edit.
- Private tools and evidence: `C:\Projects\MissingAPI-work\qa\` (screenshot and journey scripts), `C:\Projects\MissingAPI-work\evaluator\` (private labels).

## 12. Agent Instructions
- Repository state: `main` at the commit adding these docs (after 70ebba8), working tree clean, hosted site serving the same build.
- Inspect first: `decisions.md`, `flow.md`, `README.md`, `missingapi/contract.py`, `missingapi/api/routes.py`, `web/src/landing/Landing.tsx`.
- Do not rewrite: the verifier, scope and validation logic; the hero; the judge walkthrough; the e2e tests' expectations without updating `decisions.md`.
- Preserve: authorship rules, synthetic-data labelling, lint baseline, no-skip e2e suite.
- Next objective: whichever unfinished item the owner picks (section 9).
