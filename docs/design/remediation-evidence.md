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
