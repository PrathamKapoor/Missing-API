# Flow

How the system works. The deployment and refund entries below cover the candidate based on GitHub commit 317be17.

## 1. Processes and entry points

| Entry point | Command / URL | Code |
|---|---|---|
| Local service + built web app | `python -m missingapi.serve [--host] [--port 8000] [--reset-demo] [--live] [--record-live]` | `missingapi/serve.py` → `missingapi/api/routes.py::create_app` |
| Offline replay CLI | `python -m missingapi.replay verify|repairs|bundle|check …` | `missingapi/replay.py::main` |
| Independent evaluator | `python e2e/evaluate_independent.py …` | `e2e/evaluate_independent.py` |
| Web build | `cd web; npm run build` (`tsc -b && vite build`) → `web/dist` | `web/src/main.tsx` |
| Hosted demo | https://missingapi.mpst.me (canonical; the original Vercel address still serves the same deployment) | `vercel.json` builds and rewrites paths. `api/index.py` runs the Python entry point with private per-browser Blob snapshots. Public verdicts bypass storage. |

Configuration (`.env.example`, placeholders only): `GEMINI_API_KEY` (optional, live mode), `MISSINGAPI_MODEL` (optional),
`MISSINGAPI_HOME` (state directory, default `var`). The key value is never stored in the repo.

## 2. Service start-up

```
main()                                   missingapi/serve.py
 └─ create_app(live_enabled, record_live) missingapi/api/routes.py
     ├─ Store(root)                       missingapi/store.py   opens <MISSINGAPI_HOME>/missingapi.sqlite3, creates tables audits, receipts, release_keys
     ├─ mark "running" runs as paused/finished   a restart never leaves a run stuck as running
     ├─ route()  → select_route()         missingapi/agent/providers.py   chooses live / replay / simulated (section 5)
     └─ app.state.reset_demo(actor)       with --reset-demo: deletes audits, creates the airline-last-seat demo audit
 └─ uvicorn.run(app)
```

## 3. Request authentication

```
authenticate(x_principal, x_role)        missingapi/api/routes.py
 ├─ missing either header → 401 "X-Principal and X-Role are required."
 ├─ role not in ROLES → 403
 └─ Session(principal, role)             Session.require(*roles) guards each route
```
ROLES = service_owner, partner_steward, qa (REVIEWERS), investigator, evaluator. APPROVERS = service_owner, partner_steward.
`GET /api/health` and `GET /api/judge/check` take no headers.

## 4. Audit lifecycle (the workbench)

Data: one JSON document per audit in table `audits`; artifacts content-addressed by digest (`Store.artifact`).
`audit_for(audit_id, principal, write)` loads the document and builds `Audit(data, store, actor)`
(`missingapi/api/audit.py`). A document that no longer validates → 409 "This stored audit no longer passes validation".

Order of steps, with routes:
1. `POST /api/audits` (or `POST /api/demo/reset`) → `create()` → `load_model(fixture_id)` (422 if the fixture fails `FrozenModel` validation) → `new_audit()`.
2. `PUT …/contract`, `POST …/inventory` → `Audit.revise()`; inventory changes call `Audit.verify(previous_scope=…)` and may `Audit.withdraw()` the proposal.
3. `POST …/investigate` (investigator, 202) → starts `Thread(run_worker)`:
   ```
   run_worker()                          missingapi/agent/loop.py
    └─ investigate()
        └─ advance() per turn            provider.turn() → run_tool(audit, call, context)
            ├─ ReadPolicy / Check        public_check() runs the verifier; the model never writes a verdict
            ├─ Ask                       Audit.ask() opens a clarification and pauses the run
            ├─ Propose / Rehearse        Audit.propose(), Audit.rehearse()
            └─ RequestApproval           Audit.request_approval() → state awaiting_release_approval
        └─ record_step()                 every step stores mode (live/replay/simulated), digest, status
   ```
4. `POST …/clarifications/{cid}/answer` (the owning role, e.g. partner_steward) → the investigator resumes with `POST …/investigate`.
5. `POST …/verify` → `Audit.verify()` → `verifier.verify(model, scope=Audit.scope)`; `Audit.scope` = `agent_scope(model)`.
6. `POST …/repairs` → `Audit.repairs()` → `search_repairs()`; `POST …/candidates` selects; `POST …/rehearsals` → `sandbox.rehearse()` against the synthetic partner.
7. `POST …/approvals` (service_owner and partner_steward, each on the current `bundle_digest`). Any later revision calls `Audit.invalidate()`; old approvals stop counting.
8. `POST …/release` (service_owner, idempotency key):
   ```
   release()                             missingapi/api/routes.py
    ├─ store.release(key) already used → same receipt, or a SupersededReceipt if the bundle changed / audit withdrawn
    ├─ state != awaiting_release_approval or approvers incomplete → 409
    └─ receipt {receipt_id, change_request_id "CR-…", bundle_digest} → state released
   ```
9. `POST …/faults` simulates a source timeout (`Audit.fault_unavailable`) → that lookup becomes Unknown, never guessed.
10. `GET …/evidence` (reviewers only), `GET …/report`, `GET …/bundle` (reviewers; replayable with `replay check`).

Terminal states include `released`, `withdrawn`, `closed_no_repair`. `Audit.next_action()` drives the workbench's "Next step" bar.

## 5. Investigator route selection

```
select_route(fixture_id, requested, live_enabled)   missingapi/agent/providers.py
 ├─ live requested, or live enabled + GEMINI_API_KEY → GeminiProvider (ModelProbe checks it)
 ├─ else recordings/<fixture>.json exists → ReplayProvider ("Replay of a recorded live run.")   default with no flags
 └─ else SimulatedProvider ("Scripted planner (no model)")
```
The hosted demo uses replay. Verification, repair search and rehearsal run for real in every mode.

## 6. Verifier and scope

```
verify(model, scope=None, unavailable=())   missingapi/verifier/core.py
 ├─ undeclared or duplicate action → ValueError                    contract guard, also in FrozenModel validator
 ├─ scope defaults to agent_scope(model)                          missingapi/contract.py: lookups whose allowed_roles include "investigator"
 ├─ group worlds by what the scoped lookups return (witness/common)
 ├─ cross_check(worlds, scope, covered)                           missingapi/verifier/smt.py (Z3), must agree
 └─ Finding; if scope adds lookups the investigator cannot call or non-permitted candidates → reviewer_only + "Reviewer what-if …" headline
search_repairs(model, base_scope, unavailable, budget)   missingapi/verifier/repair.py
 └─ ordered_subsets() cheapest first; rejection() records why each candidate is refused
```
Verdicts: INFORMATION_GAP, SUFFICIENT, TASK_INFEASIBLE; repair: REPAIR_FOUND, NOT_NEEDED, plus UNKNOWN when a source is unavailable.

## 7. Judge walkthrough

```
GET /api/judge/check?lookup=none|current|stale    missingapi/api/routes.py → missingapi/api/judge.py::check
 ├─ none     airline-last-seat, agent_scope
 ├─ current  airline-last-seat + nv_interline_lookup (AS-5 approved; freshness 120 s)
 └─ stale    airline-interline-lag + nv_interline_lookup (AS-5 rejected; w-lag-tomas-new lags 90 s)
 └─ verify() + search_repairs() + cross_check on every request; invalid value → 422
```
Page: `/judge` → `web/src/judge/Judge.tsx` fetches the three states as the visitor clicks.

The public `GET /api/judge/refund?evidence=hidden|current|timeout` runs `verify()` against the existing synthetic
refund fixture. It emits recommendations only when the ledger is available and the verifier finds sufficient
evidence. `scripts/refund_drill.py` drives timeout and recovery through the audit API and writes the trace and report.
The public homepage continues to present the original illustrative refund story pending owner validation.


## 8. Web app routing

```
main.tsx → lazy Page → resolveView()   web/src/route.ts
 ├─ /workbench, /workbench/*  → App (workbench; steps in the hash #case … #report)
 ├─ /judge                    → Judge
 ├─ / with a workbench step hash (#approval …) → replaceState to /workbench#… (old links)
 └─ /                         → Landing (web/src/landing/Landing.tsx)
```
The FastAPI catch-all `GET /{path}` serves files from `web/dist` and falls back to `index.html`; `/api/*` misses → 404 "API route not found.".

Landing page order (`Landing.tsx`): Hero → RefundExample `#example` → UseCases `#uses` → HowItWorks `#how` → LastSeatCase `#case`
→ FeatureShowcase → Values → ComponentsCarousel → Modes → Verdicts → Replay → Withdrawal → Architecture → Faq `#faq` → Cta; SiteFooter.
On mount, `Landing.tsx` scrolls to `location.hash` and focuses it, so `/#faq` works on a direct visit.

## 9. Offline replay

```
replay verify <fixture>     → verify(model) with agent_scope; prints verdict + headline; exit 2 if the model is invalid (e.g. an action outside the contract)
replay repairs <fixture>    → search_repairs()
replay bundle               → writes model, scope, unavailable, finding, repair
replay check <bundle.json>  → recomputes; exit 0 "finding match / repair match", exit 1 on any changed field
```

## 10. Landing data projection and evaluation

```
python -m missingapi.landing --write     missingapi/landing.py
 └─ load fixtures → verify(agent_scope) / search_repairs() → web/src/landing/lastSeatCase.json   landing copy reads facts from here (D-019)
python e2e/evaluate_independent.py [--offline] --fixtures <dir> --labels <json>
 ├─ refuse unless fixture ids and labels match one-to-one (exit 2)        D-042
 ├─ offline: verify()/search_repairs() per fixture; API mode: run through the service and compare model_digest
 └─ print "Evaluated N of M", "mismatches=x/N"; exit 1 on any mismatch
```
Public labels: `e2e/public_control_labels.json` (3 fixtures). Private labels for `fixtures/independent/` are kept outside the repository (D-008).

## Project history by phase

All phases ran on 2026-12-11 and 2026-12-12. The decision numbers refer to `decisions.md`.

### Design and core build (48384cf … f380269)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Design | Product requirements, feature specification and architecture | docs/design/* | 48384cf, 8ded6f9 | D-001 to D-005 |
| Contract | Shared schema and synthetic airline fixtures | missingapi/contract.py, missingapi/fixtures.py, fixtures/*.json | 5db7788 | D-006 |
| Verifier | Finite-world check, repair search, Z3 cross-check, offline replay | missingapi/verifier/*, missingapi/replay.py | 5463d5e | D-003 to D-005 |
| Verifier | An incomplete catalog gives UNKNOWN | missingapi/verifier/repair.py | 7c20a41 | D-007 |
| Evaluation | Independent fixtures with private labels; fixtures found in subfolders | fixtures/independent/*, e2e/evaluate_independent.py | 5614c6d, 91c7e01 | D-008 |
| Service | FastAPI, SQLite, role headers, sandbox rehearsal, idempotent release | missingapi/api/*, store.py, sandbox.py, serve.py | 14f9766 | D-009, D-022 |
| Workbench | Evidence workbench screens; narrow screens | web/src/* | 58a63dc, 6f29c98 | D-010 |
| Launch | run.ps1 and run.sh, .env loading, live option | scripts/*, .env.example | 57f83d9, c56745b | D-011 |
| Freshness | AS-5 and the interline-lag fixture; a withdrawal states its assumptions | fixtures/*, missingapi/api/audit.py | c53025f, 72d5f6c, 180c666 | D-012 |
| Investigator | Background runs, the AS-4 question, simulated runs labelled, recorded live run | missingapi/agent/*, recordings/* | 97a2f78, 6a16926 | D-013, D-014 |
| Faults | Pending confirmation shown apart from an outage; drill restores the right source | missingapi/api/*, web/src/* | f571156, ed9e1b6 | D-015 |
| Tests | Browser journeys, layout, reduced motion, negative API cases; liveness budget | e2e/* | 72bab0a, f380269 | D-016 |
| Approval | Certified repair search before approval; superseded receipts | missingapi/api/*, web/src/* | fa6cf7f, e13704b | D-017 |
| Verifier | A repair waiting on an unavailable source is UNKNOWN | missingapi/verifier/repair.py | 80a4370 | D-018 |
| Landing data | Fixtures projected into lastSeatCase.json | missingapi/landing.py | 1e300f1 | D-019 |
| Evaluation | Offline mode and public control labels | e2e/* | ee36ca6 | D-020 |
| Replay | `replay bundle` freezes a fixture for the tamper check | missingapi/replay.py | f8d20db | D-021 |

### Landing page, README and workbench redesign (46f63ca … 4df8bf9)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Routing | Landing at /, workbench at /workbench, old step links forwarded | web/src/route.ts, main.tsx | 46f63ca, 04644d5 | D-023 |
| Landing | Aurora fallback, then removed | web/src/vendor/reactbits/* | 4ef530c, 761ddb9 | D-024 |
| Fonts | Inter, Geist Mono, JetBrains Mono; Atkinson removed | web/package.json | 4a765ef, f3c2b82 | D-025 |
| Landing | Full product tour | web/src/landing/* | d1f22c6, 05704b9 | D-026 |
| README | Rewrite, screenshots, reproduction table | README.md, docs/assets/* | 96f6d6c, 3b4abf0, 02a443d | D-027 |
| Theme | Shared tokens, mark, favicon, workbench restyle | web/src/theme/tokens.css, brand/Logo.tsx, public/*, index.css, App.tsx | 1c69f3d, 2fd107d, a5cfe55, d79044d | D-028 |
| Workbench | Evidence change shown; next-step label; verified verdict change; readability | web/src/* | 7e310b5, a065c61, 8df320e, 3644a3a, 2fa70d9 | D-029 to D-032 |
| Landing | Case first, shaders, full-bleed hero, module scroller, flow canvas, live preview | web/src/landing/* | 176840a, 4f5e582, 4df8bf9 | D-033 to D-035 |

### Acceptance audit, judge walkthrough and homepage (3f1bd8a … present)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Verifier scope | Default scope is the investigator's inventoried lookups everywhere | missingapi/contract.py, verifier/core.py, api/audit.py, replay.py, landing.py | 3f1bd8a | D-039 |
| Model validation | Undeclared or duplicate actions and ids rejected; 422 and 409 in the service | missingapi/contract.py, verifier/core.py, fixtures.py, api/routes.py | 3f1bd8a, a4d7ffe | D-040, D-041 |
| Evaluator | Refuses empty or mismatched runs; digest check in API mode | e2e/evaluate_independent.py | 3f1bd8a, a4d7ffe | D-042, D-043 |
| e2e | Duplicate-release test builds its own audit | e2e/test_api_negative.py | 28f0fc9 | D-044 |
| Judge | `/api/judge/check` and the `/judge` page; mode pill on phones | missingapi/api/judge.py, web/src/judge/*, web/src/index.css | ccfd933, 3f13d3d | D-045 |
| README | Tested revision and counts; screenshots re-shot | README.md, docs/assets/*.webp | fd9821b, 267e300 | D-046, D-047 |
| Homepage | Hero copy; refund example, use cases, how it works, FAQ | web/src/landing/Story.tsx, story.css, Landing.tsx, Hero.tsx | 1c06255 | D-048 to D-050 |
| Navigation | Six nav links plus Walkthrough; footer and menu links | web/src/landing/SiteNav.tsx, Sections.tsx, story.css | bae617c | D-051 |
| Tests | Homepage example, FAQ deep link, accordion, links | e2e/test_landing.py | 70ebba8 | D-048 to D-051 |
| Docs | decisions.md, flow.md and handoff.md, rebuilt to cover the whole project | decisions.md, flow.md, handoff.md | d665a17, 830dfa8, 87dae4a | D-052 |

## Candidate verification paths after 317be17

- Hosted demo → session adapter → offline-only API. Explicit live requests stop before probing a provider. Local development can run live trials.
- Live investigator → role-filtered context → complete tool exchanges → byte budget → model → evidence timeline. The original history stays in the audit.
- Reviewed JSON policy + CSV situations → offline importer → validated synthetic model → existing verifier. This path never changes the published fixture inventory.
- Nine reviewer controls → optional direct model comparison. Separately, two fresh refund audits → outage → pause → recovery. See [evidence and reproduction](docs/design/remediation-evidence.md).

## Homepage visual pass (branch ui/homepage-07, local)

| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Nav | Bar condenses into a centred pill on scroll | useCompactNav.ts, nav-morph.css, SiteNav.tsx | c57c748 | D-063 |
| Type | Manrope single voice and one scale | type.css, package.json | 93ea68f | D-061 |
| Hero | Centred stroke silhouette, one primary action | HeroCanvas.tsx, Hero.tsx, hero.css | cb308e9 | D-062 |
| Nav | Core links plus a More disclosure | SiteNav.tsx, nav-morph.css, story.css | bdd690c | D-063 |
| Alignment | Centred subtitles centre their box | type.css | df38dc2 | D-064 |
| Results strip | Legible cards, lit selection, clip not scroll, tighter spacing | landing.css, Verdicts.tsx | e8a29a7, fd064c6, 0a0391d | D-064 |
| Contrast | Command window placeholder and hint | landing.css | 8acc349 | D-064 |

Scroll on the homepage: compact nav → hero → example → use cases → how it works → … → results strip. Selecting a result (click, Enter or Space) centres it with a 0.55s glide, or instantly under reduced motion, and swaps the detail panel.
