# Decisions

Why things were done. Append new entries at the end; never edit or delete old ones. Number in order (D-NNN).

Entries D-001 to D-012 were written on 2026-12-12 when this file was created. They record decisions from the
acceptance-audit, judge-walkthrough, README and homepage work (commits 3f1bd8a to 70ebba8). Earlier work
(1c69f3d and before) is described only by its commit messages and is not reconstructed here.

### D-001: The agent's default scope is the investigator role's inventoried lookups, everywhere
- Date / phase / commit: 2026-12-11, acceptance audit, 3f1bd8a
- Context: The audit found that `python -m missingapi.replay verify` (offline) used every lookup in the fixture, while the service used only lookups the investigator role may call. The same fixture gave SUFFICIENT offline and INFORMATION_GAP in the service.
- Decision: Add `AGENT_ROLE = "investigator"`, `agent_scope(model)` and `reviewer_only(model, scope)` to `missingapi/contract.py`. `verify()` defaults to `agent_scope(model)`. `Audit.scope`, `replay.bundle` and `landing._scope` all call `agent_scope`. When a caller passes a wider scope, the Finding carries `reviewer_only` and its headline starts "Reviewer what-if, not the agent's view (adds …):".
- Why: The verdict must describe what the agent can actually see, whichever entry point is used. The parity test in `tests/test_audit_findings.py` asserts the CLI, service, repairs and bundle agree.
- Alternatives considered: Keep the all-lookups default and only document it. Rejected because the offline verdict would contradict the service.
- Consequences: Any new entry point must use `agent_scope` unless it deliberately shows a reviewer what-if. A wider scope is always labelled.
- Files: missingapi/contract.py, missingapi/verifier/core.py, missingapi/verifier/__init__.py, missingapi/api/audit.py, missingapi/replay.py, missingapi/landing.py, tests/test_audit_findings.py
- Symptom: Default CLI said SUFFICIENT; service scope said INFORMATION_GAP for the same fixture.
- Root cause: Two different default scopes (all lookups vs role-permitted lookups).
- Regression test: tests/test_audit_findings.py (scope parity across CLI, service, repairs and bundle; what-if label)

### D-002: Actions outside the decision contract are rejected by the model, not tolerated
- Date / phase / commit: 2026-12-11, acceptance audit, 3f1bd8a (duplicate checks added in a4d7ffe)
- Context: A world's `valid_actions` could name an action missing from `contract.actions`; the verifier returned SUFFICIENT with that action as policy, and Z3 agreed.
- Decision: `FrozenModel` gets a `model_validator` (`_actions_are_declared`) that rejects undeclared actions, duplicate action ids, duplicate ids across observations and candidates, and duplicate world ids. `verifier/core.verify` repeats the undeclared/duplicate guard at runtime. The service returns 422 for an invalid fixture (`load_model`), omits it from `/api/fixtures` (`fixtures.valid_models()`), returns 409 for an invalid stored audit (`audit_for`) and skips it in the list (`valid_audits`). The CLI exits 2 with "outside the decision contract".
- Why: A verdict over an action the contract does not allow is meaningless.
- Alternatives considered: Silently drop undeclared actions. Rejected: it would hide a broken fixture.
- Consequences: Fixtures must declare every action they use. `tests/verifier/test_verifier.py` three-world trap now declares A, B and C.
- Files: missingapi/contract.py, missingapi/verifier/core.py, missingapi/api/audit.py, missingapi/fixtures.py, missingapi/api/routes.py, tests/verifier/test_verifier.py, tests/test_audit_findings.py
- Symptom: Undeclared `allocate_bus_seat` accepted as policy with verdict SUFFICIENT.
- Root cause: No check that world actions are a subset of contract actions.
- Regression test: tests/test_audit_findings.py (undeclared action rejected by model, CLI, service and replay)

### D-003: The independent evaluator refuses an empty or mismatched evaluation
- Date / phase / commit: 2026-12-11, acceptance audit, 3f1bd8a (stricter in a4d7ffe)
- Context: `e2e/evaluate_independent.py` exited 0 when it evaluated zero fixtures.
- Decision: Require a nonempty, unique, one-to-one match between fixture ids and labels; reject duplicate JSON keys (`object_pairs_hook`); treat a `_` key as a comment only when its value is not a dict; in API mode compare the server's `model_digest` with the local file. Print "Evaluated N of M" and "mismatches=x/N". Exit 2 on a refusal, 1 on any mismatch.
- Why: "0 mismatches" over 0 fixtures is not a pass.
- Alternatives considered: Warn only. Rejected.
- Consequences: Label files must match the fixture folder exactly.
- Files: e2e/evaluate_independent.py, tests/test_audit_findings.py
- Symptom: Empty folder evaluated with exit 0.
- Root cause: No denominator check.
- Regression test: tests/test_audit_findings.py (empty, missing, extra and duplicate label cases)

### D-004: The duplicate-release test builds its own releasable audit
- Date / phase / commit: 2026-12-11, acceptance audit, 28f0fc9
- Context: The duplicate-release test in `e2e/test_api_negative.py` was skipped because it depended on prior state.
- Decision: The test investigates in replay mode, answers the partner question as partner_steward ("Confirmed"), resumes to `awaiting_release_approval` with a passing rehearsal, records both approvals, then releases twice with one key and expects the same receipt and state `released`. Helpers `_wait_for_run` and `_approve`.
- Why: A skipped test proves nothing; the e2e suite now has no skips.
- Alternatives considered: none
- Consequences: The test needs the server on 127.0.0.1:8000 and resets the demo.
- Files: e2e/test_api_negative.py
- Symptom: Test skipped.
- Root cause: It assumed a releasable audit already existed.
- Regression test: e2e/test_api_negative.py (the test itself)

### D-005: Add a public judge walkthrough at /judge computed on every request
- Date / phase / commit: 2026-12-11, judge walkthrough, ccfd933
- Context: A first-time judge needs to see the core claim in under a minute without running the full workbench.
- Decision: New route `GET /api/judge/check?lookup=none|current|stale` (public, no role headers) in `missingapi/api/judge.py`. `none` = last-seat fixture with `agent_scope`; `current` = plus `nv_interline_lookup`; `stale` = the `airline-interline-lag` fixture plus the lookup (AS-5 rejected, world `w-lag-tomas-new` lags 90 s). The page `web/src/judge/Judge.tsx` labels each value as "Your choice", "Computed now" or "Recorded run", and links to `/workbench#case`.
- Why: Uses the real verifier and Z3 rather than a canned animation.
- Alternatives considered: A static story on the landing page. Kept only for illustrative examples (D-010).
- Consequences: Expected results: none → INFORMATION_GAP + REPAIR_FOUND [cq_backup_confirmed]; current → SUFFICIENT + NOT_NEEDED; stale → INFORMATION_GAP + REPAIR_FOUND [cq_any_booking]; Z3 agrees in all three. An invalid `lookup` value is 422. `e2e/test_judge.py` asserts this.
- Files: missingapi/api/judge.py, missingapi/api/routes.py, web/src/judge/Judge.tsx, web/src/judge/judge.css, web/src/route.ts, web/src/main.tsx, web/src/landing/content.ts, web/src/landing/Sections.tsx, web/src/landing/SiteNav.tsx, web/src/landing/landing.css, e2e/test_judge.py

### D-006: One lazy Page component in main.tsx
- Date / phase / commit: 2026-12-11, judge walkthrough, ccfd933
- Context: A second `lazy()` component for Judge added an oxlint warning above the 25-warning baseline.
- Decision: `main.tsx` lazily loads a single Page that picks Judge or App from `resolveView()`.
- Why: Keep lint at the baseline of 25 warnings.
- Alternatives considered: Two lazy components (rejected, extra warning).
- Consequences: New top-level views go through the same Page switch.
- Files: web/src/main.tsx

### D-007: Phone workbench header shows the investigator mode pill on its own row
- Date / phase / commit: 2026-12-11, judge walkthrough review, 3f13d3d
- Context: An independent review of phone frames found the mode pill hidden on phones; the mode must always be visible.
- Decision: In `web/src/index.css`, the phone `.mode-pill` gets `order: 4` and full width.
- Why: Every screen must say whether the investigator is recorded or live.
- Alternatives considered: none
- Consequences: Header height on phones grows by one row.
- Files: web/src/index.css

### D-008: README screenshots are clipped from the running build by a private script
- Date / phase / commit: 2026-12-12, README refresh, 267e300
- Context: The three README workbench images still showed the pre-redesign light UI.
- Decision: Re-shoot `docs/assets/conflicting-decisions.webp`, `repair-comparison.webp`, `withdrawn-release.webp` from a scripted replay journey at 1440 px, clipped to `main` plus 32 px, WebP quality 82. Captions and alt text rewritten to match. The capture script stays outside the repo (MissingAPI-work/qa/readme_workbench_shots.py). `hero.webp` unchanged.
- Why: Screenshots must match the shipped UI.
- Alternatives considered: Full-page shots (rejected: include nav and footer noise).
- Consequences: Re-shoot after any visible workbench change.
- Files: README.md, docs/assets/conflicting-decisions.webp, docs/assets/repair-comparison.webp, docs/assets/withdrawn-release.webp

### D-009: Homepage explains the product before the workbench; hero copy changed
- Date / phase / commit: 2026-12-12, homepage explanation, 1c06255
- Context: First-time visitors could not tell what the product does, where it is used or why it matters.
- Decision: Hero keeps "Could the agent have known?"; the supporting line becomes "Missing API checks whether an AI agent had the information it needed to make a decision and shows what could resolve the gap." Under "Open the workbench" two links: "See an example" (`#example`) and "Try the interactive walkthrough" (`/judge`). New sections in `web/src/landing/Story.tsx` with styles in `story.css`: `RefundExample` (`#example`), `UseCases` (`#uses`), `HowItWorks` (`#how`), `Faq` (`#faq`). `Landing.tsx` order: Hero, RefundExample, UseCases, HowItWorks, LastSeatCase, … Architecture, Faq, Cta.
- Why: Requested brief; the airline case alone was too domain-specific as an opener.
- Alternatives considered: Replace the hero (rejected: brief required preserving it).
- Consequences: e2e tests now expect the hero links "See an example" and "Try the interactive walkthrough" (the old "See the last-seat case" hero link is gone; that link remains in the closing CTA block `WorkbenchBlock`).
- Files: web/src/landing/Story.tsx, web/src/landing/story.css, web/src/landing/Landing.tsx, web/src/landing/Hero.tsx

### D-010: Refund, parcel and access stories are illustrations and are labelled so
- Date / phase / commit: 2026-12-12, homepage explanation, 1c06255
- Context: The verifier never ran on these stories; presenting them as results would be false.
- Decision: Each carries a visible label ("an illustrative story, not a computed case", "illustrative use cases"). Only the airline case and `/judge` are computed. The FAQ says time and cost savings were not measured.
- Why: Honesty rule; no measured evidence of savings exists in the repo.
- Alternatives considered: Make the refund case a real fixture. Not done in this phase.
- Consequences: Do not describe these stories as verified unless fixtures are added and tested.
- Files: web/src/landing/Story.tsx

### D-011: FAQ uses heading + disclosure button, first answer open; direct /#faq scrolls after render
- Date / phase / commit: 2026-12-12, homepage explanation, 1c06255
- Context: `<details>/<summary>` with a heading inside a summary gives poor heading semantics. A direct visit to `/#faq` arrived before React rendered the section, so the browser could not scroll there.
- Decision: Each question is `<h3><button aria-expanded aria-controls>` with a `role="region"` answer using `hidden`; state is a `Set<number>` starting with `{0}`. `Landing.tsx` on mount scrolls to `location.hash` and moves focus (`onHash`).
- Why: WAI-ARIA accordion pattern; deep link must work.
- Alternatives considered: native `<details>` (rejected for heading semantics).
- Consequences: The landing page's in-page anchors need `tabIndex={-1}` on their section to take focus (set on the new sections).
- Files: web/src/landing/Story.tsx, web/src/landing/Landing.tsx
- Symptom: `/#faq` loaded at the top of the page.
- Root cause: Lazy-rendered content did not exist when the browser processed the fragment.
- Regression test: e2e/test_landing.py::test_faq_direct_link_first_answer_open_and_keyboard_toggle

### D-012: Top nav trimmed to six destinations plus Walkthrough; narrow-desktop rules
- Date / phase / commit: 2026-12-12, homepage explanation, bae617c
- Context: Nine links plus new ones wrapped at 1440 px ("How it works" broke over three lines) and clipped the Workbench button at 961 px.
- Decision: `navLinks` = Example, Use cases, How it works, Airline case, Replay, FAQ; `Walkthrough` (`/judge`) added beside GitHub. Loop, Proof, Modules, Results, Withdraw, Diagram stay reachable from the footer. `story.css`: `.ma-nav__link { white-space: nowrap }`; 961–1240 px tighter gaps; 961–1099 px hides the GitHub nav link; 961–1060 px hides Replay. Footer adds How it works, FAQ, Interactive walkthrough, Example, Use cases. Phone menu label "Interactive walkthrough".
- Why: Measured: no clipping or overlap at 961, 1024, 1100, 1180, 1280, 1366, 1440, 1920 px (MissingAPI-work/qa/nav_fit.py).
- Alternatives considered: Move the burger breakpoint above 960 px (rejected: touches shared landing.css breakpoints).
- Consequences: Adding a nav link requires re-running the width check.
- Files: web/src/landing/SiteNav.tsx, web/src/landing/Sections.tsx, web/src/landing/story.css

### D-013: Repository documentation files decisions.md, flow.md and handoff.md added
- Date / phase / commit: 2026-12-12, documentation, uncommitted
- Context: Session rules require these three files in the repository root.
- Decision: Create them; decisions start at D-001 with the work from 3f1bd8a onward.
- Why: User instruction.
- Alternatives considered: none
- Consequences: Future sessions append here and update flow.md in the same commit as code.
- Files: decisions.md, flow.md, handoff.md
