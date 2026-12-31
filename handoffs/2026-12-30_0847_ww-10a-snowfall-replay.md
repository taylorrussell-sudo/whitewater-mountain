# WW-10A · Historical Lodge snowfall reconstruction

Completed 2026-12-30T08:47:03-07:00 America/Vancouver. [Task #46](https://github.com/taylorrussell-sudo/whitewater-mountain/issues/46) · [Ready for review PR #47](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/47) · taylorrussell-sudo/whitewater-mountain · codex/ww-10a-snowfall-replay → main.

## Status and identities

Proposed offline research. Main e553207b3b7eb48605aac194374d732154bb76dc includes #45. Implementation 09c6d7beb7ef79ea594d932902c2f3e346b86236, operator script 6f140cb69c74ed19f41c965d0464ddd53d2f5e4e, reviewed content before this handoff 0f6273752310f07a1c1708bc0dfc67fe53f64cfb. See PR head for the handoff commit. No merge, Pages publish, application change, deployment, collection or backup action.

## Design and interpretation

[Case, method and January plan](../analysis/snowstudy/investigation.md) · [Private run card](../analysis/snowstudy/operator.md) · [Synthetic transcript](../analysis/snowstudy/replay-example.md).

* Added replay, batch summaries, observation context labels, public source assembly and synthetic tests in analysis/snowstudy. Reused the board ledger, exact matching, window contract and separately fetched pilot d6a58a1e3c868031c53a372b56c1c85de9868677 including the isolated analyst correction. Reviewed seasonal research 30fec8003189371b0face436b819e22eb5ec50df, dashboard thresholds, previous verification and attribution limits. No WW-09A.1 or expanded archive dependency.
* V1 can reconstruct archived receipt, coverage, timing, same-hour changes, threshold opportunities and disagreement within the snapshot. A later smaller remainder can reflect elapsed snowfall. Keep original, retained and hypothetical supports distinct. Event evidence remains private, uncertain in interval and at a different elevation. No ground truth, skill ranking, density diagnosis or accuracy correction. Forecast initialization, exact display history and fresh accumulation remain unresolved.
* The release pins and System receipt are gates for subsequent operator review. No private configuration or provider content committed. No new retention authority. No credentials accessed, no real Pi, database, cloud backup or external weather requests. The optional future privileged path requires explicit owner authorization, uses existing local backup inputs and can reach encrypted storage. The offline detailed path needs a separately attested pair. Reject changes in production fingerprints. Require current civil-time data.

## Evidence

Linux, Python 3.12.14, system Python for packaged child. Run from repository root as an ordinary user with the pinned pilot Git object present. The recovery integration class skips if that object is absent.

|Command or check|Outcome|
|---|---|
|python -B -m unittest discover -s analysis/snowstudy -t . -v|47 passed including 396 synthetic v1 sightings, isolated import simulation, bad digest, unexpected WAL, snapshot refusal, interrupted recovery and cleanup refusal|
|CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s tests|57 passed after allowing loopback. Initial sandbox denied socket creation.|
|node --test tests/decision.test.cjs|Passed|
|python -B -m unittest mountain_service.tests.test_forecast_archive|11 passed, 1 isolated Restic test skipped because no binary was installed|
|bash -n analysis/snowstudy/operator.sh and run-card verify against disposable local bare clone|Passed. Privileged invocation tested only with sudo removed, confirming identity refusal.|
|git diff --check against verified main|Passed|

The initial simulation used a jail-only path in an ordinary temporary directory. Corrected the fixture mapping. Limited the test clone to local file transport after the no-transport gate rejected it. No privileged chroot, installed fingerprint, remote restore, Pi resource budget or production output verified. Keep the on-host self-test and cleanup gates.

## Next and rollback

Review the run card, source envelope and recovery scope independently before any local preflight and one separately authorized selective read. Return only the compact redacted output after successful cleanup. Prioritize descriptive timing and revisions now, then exact observations and a frozen equal-mean comparison over independent holdout storms. Keep approval of retention, new sources, model changes and deployment separate. Withdraw by closing the PR or reverting its changes if later merged. No production rollback required.
