# Flow

How the system works. Names below are checked against the code at commit 70ebba8.

## 1. Processes and entry points

| Entry point | Command / URL | Code |
|---|---|---|
| Local service + built web app | `python -m missingapi.serve [--host] [--port 8000] [--reset-demo] [--live] [--record-live]` | `missingapi/serve.py` → `missingapi/api/routes.py::create_app` |
| Offline replay CLI | `python -m missingapi.replay verify|repairs|bundle|check …` | `missingapi/replay.py::main` |
| Independent evaluator | `python e2e/evaluate_independent.py …` | `e2e/evaluate_independent.py` |
| Web build | `cd web; npm run build` (`tsc -b && vite build`) → `web/dist` | `web/src/main.tsx` |
| Hosted demo | https://missingapi.vercel.app | Vercel project settings live outside this repo (no `vercel.json`) |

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

## Changes in this session (2026-12-11 to 2026-12-12: audit fixes, judge walkthrough, homepage explanation)

| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Verifier scope | Default scope is the investigator's inventoried lookups in CLI, service, replay and landing data | missingapi/contract.py, missingapi/verifier/core.py, missingapi/api/audit.py, missingapi/replay.py, missingapi/landing.py | 3f1bd8a | D-001 |
| Model validation | Undeclared/duplicate actions and ids rejected; 422/409 in the service | missingapi/contract.py, missingapi/verifier/core.py, missingapi/fixtures.py, missingapi/api/routes.py | 3f1bd8a, a4d7ffe | D-002 |
| Evaluator | Refuses empty or mismatched evaluations; digest check in API mode | e2e/evaluate_independent.py | 3f1bd8a, a4d7ffe | D-003 |
| e2e | Duplicate-release test builds its own releasable audit | e2e/test_api_negative.py | 28f0fc9 | D-004 |
| Judge | New `/api/judge/check` and `/judge` page | missingapi/api/judge.py, missingapi/api/routes.py, web/src/judge/*, web/src/route.ts, web/src/main.tsx | ccfd933 | D-005, D-006 |
| Workbench header | Mode pill visible on phones | web/src/index.css | 3f13d3d | D-007 |
| README | Tested revision and counts; refreshed workbench screenshots | README.md, docs/assets/*.webp | fd9821b, 267e300 | D-008 |
| Landing | Hero copy and links; refund example, use cases, how it works, FAQ | web/src/landing/Story.tsx, story.css, Landing.tsx, Hero.tsx | 1c06255 | D-009, D-010, D-011 |
| Landing nav/footer | Six nav links + Walkthrough; footer links to FAQ and walkthrough | web/src/landing/SiteNav.tsx, Sections.tsx, story.css | bae617c | D-012 |
| Tests | Homepage example, FAQ deep link, accordion, nav/footer/menu links | e2e/test_landing.py | 70ebba8 | D-009 to D-012 |
| Docs | decisions.md, flow.md, handoff.md added | decisions.md, flow.md, handoff.md | uncommitted | D-013 |
