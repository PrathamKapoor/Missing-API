# Release candidate evidence

The candidate starts from GitHub commit `317be17`. The `web/` tree and existing browser expectations match that revision. The refund verifier and drill are available through the API and CLI. The previous draft homepage interaction remains outside this candidate pending owner validation.

## Refund drill

A support agent sees the same timeout in two reviewed situations. One refund settled, and the other did not.

| Evidence condition | Verifier result | Outcome |
|---|---|---|
| Ledger outside the visible scope | Information gap | The visible timeout does not establish a safe action. |
| Authoritative ledger available | Sufficient | Mark settled if settled. Retry only when the ledger confirms no settlement. |
| Authoritative ledger unavailable | Unknown | Hold the decision and escalate to Payments Operations. |
| Ledger restored | Sufficient | Recheck the evidence and use the existing lookup. |

Start the local app as described in the README. From a second terminal, run:

```sh
python scripts/refund_drill.py --output refund-drill.json
```

This creates a synthetic audit, injects a ledger timeout in the QA role, observes the scripted investigator pausing, restores the ledger and checks that the same run finishes. The evidence includes the actual execution mode, tool timeline, verdict and report. The output path must be new. A fresh model trial requires a configured Gemini key and a local server started with `--live`. Run the same command with `--mode live` and a separate output path to capture that trial.

The local result used the scripted investigator and the real verifier. It paused with Unknown and finished with Sufficient after recovery. No payment was made. This run establishes failure handling for one modeled case. It does not measure operator time, production-source reliability or live model performance.

## Deployment boundary

The project root contains `vercel.json`, which builds Vite, publishes `web/dist`, sends workbench and judge deep links to the app, and routes API calls to `api/index.py`. The local integration test exercises the rewrite target, query forwarding, browser isolation and the recorded investigator checkpoint. An actual Git-triggered Vercel rollout of this candidate still requires publishing the commits.

The public demo is synthetic and its browser state is instance-local. The automated tests exercise simulated approvals. Human approval footage, timed first-time reviews, live model evidence and private evaluator labels are outside this local run.


## Verified build

Linux with Python 3.12.16, Node 24.24.0 and Chromium 158.0.8127.0. Build revision `c51afa7`.

| Check | Result |
|---|---|
| Clean Node install and production build | Passed |
| Lint | 0 errors and 25 existing warnings |
| Python unit and service tests | 79 passed |
| Chromium browser and API tests | 33 passed, zero skipped |
| Published offline controls | 3 matched out of 3 |
| Clean checkout with `./scripts/run.sh --reset-demo` | Built and served the homepage, judge and workbench |
| Fresh service-exported bundle | Offline replay matched |
| Same bundle with the recorded verdict altered | Replay detected the mismatch and exited 1 |
| Frontend source comparison with `317be17` | Empty diff for `web/` |

Public production serves the GitHub revision without this candidate. At the check, the homepage returned 200 and the
workbench, judge and health routes returned 404. The candidate was kept local.

## Follow-up verification

At e1957ad, 92 unit and service tests passed with one Starlette test-client deprecation warning. The unchanged web build passed with 25 lint warnings. The runtime at 71509ac passed 33 Chromium/API tests with no skips after clearing an incompatible SOCKS proxy from the test environment. Subsequent changes add offline utilities, tests and documentation. The three published controls still matched. The local HTTP smoke test passed all ten checks. The paired runner at 7e339ab passed its scripted lane and correctly reported a failed live lane without credentials.

Run from the repository root with the project virtual environment active. Use new output filenames.

```sh
python scripts/check_deployment.py http://127.0.0.1:8000
python -m missingapi.import_case examples/release/policy.json examples/release/situations.csv release.json
python -m missingapi.replay verify release.json --scope dashboard,same_build
python -m missingapi.replay verify release.json --scope dashboard,same_build --unavailable same_build
python -m missingapi.compare --output controls.json
```

The CSV header lists id, label, valid_actions and then lookup and candidate IDs in policy order. Use exact text values, pipe-separated permitted actions, or a dash for no valid action. Keep the inputs synthetic. The example starts with a gap, adding the build comparison resolves it, and loss of that comparison yields Unknown. An explicit scope outside current inventory is a reviewer scenario.

Nine predefined checks span airline, refund and software release with a missing, available or unavailable lookup. The verifier matched 9/9 with zero false sufficiency results among six non-sufficient cases and three correct holds. The examples are authored controls. They do not measure real incident performance.

### Optional live evaluation

Use only an authorized local Gemini account with quota. Set GEMINI_API_KEY in the shell and launch the local service with --live. These commands send synthetic data to Gemini and may incur charges. Keep raw runs outside the repository.

```sh
python -m missingapi.compare --live --output direct.json
python scripts/compare_recovery.py --live --output recovery.json
```

The first sends nine projected reviewer tables with valid actions and visible observations. It measures a classification task. The second runs the same outage twice in separate audits. Compare pause, same-run recovery, tool order, measured context size and latency. Phase tool lists are cumulative. Do not pool these tasks into one accuracy claim. A missing key, failed run or missing lane cannot prove AI value.

### Four design patterns to show

| Pattern | Demonstration | Failure without it |
|---|---|---|
| Human approval | Rehearse, attempt premature release, obtain both current approvals, then release the synthetic receipt | Unreviewed changes could be published |
| Tool use | Compare the current and stale airline lookup | Guessing hides a dependency on freshness |
| Context management | Run tests/agent/test_context.py and inspect live provider:context events | Long histories can exceed the request limit or lose a decision |
| Long-running execution | Restore the refund ledger and check the same start time | Restarting loses investigation continuity |

### Test with people

Start three first-time reviewers separately at the walkthrough. Give no hints. Start timing when the page opens. Ask what was missing, which action they recommend, whether an integration is needed and what could reverse the recommendation. Record anonymous answers verbatim, wrong turns, help and elapsed seconds. Score against the current interline lookup, reuse after authorization, no new feed while current and a stale lookup reopening the gap. Report each time and the median, plus how many answered all four unaided in under 120 seconds. Record a person performing the approval separately with consent.

For a pilot, ask an incident lead to independently label prior cases before reviewing outputs. Compare time to decision, unsafe green lights and unnecessary integrations per reviewed case. Estimate value from observed time saved times loaded labor cost plus confirmed avoided implementation costs less operating costs. Avoid double counting and leave savings unclaimed until measured.
