# Codex handoff · Whitewater forecast intelligence follow-up

Completed **2026-12-06T15:11:56-07:00** (America/Vancouver). Reviewed the approved Avalanche Canada and freezing-elevation research, the v0.5.2 handoff and the development backlog. This sprint assessed station time and eligibility, direct ECCC profiles and an initial historical verification dataset. [Pull request #27 for independent review](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/27)

## Repository and release status

Repository `taylorrussell-sudo/whitewater-mountain`. Research branch `research/forecast-intelligence-followup` targets `main` at `3ceb8f63b90365b39816ad58e4479549c7ff4cbb`. Research commit `828ae5bd5f00b9255c1033ce55887b35cac1140b` precedes this handoff. The PR is open for independent review. The owner reports v0.5.1 remains healthy, the independent forecast archive is operational, and merged v0.5.2 awaits deployment and physical acceptance.

## Findings and changes

- The Whitewater operator samples make UTC−8 plausible. The repeated minute-nine phase, unknown publication and aggregation semantics, and future-row rejection prevent an offset determination for either station. The research leaves both the parser and the v0.5.2 clock gate in their current state. Same-sensor UTC corroboration is the acceptance condition.
- Hall Creek is provincial site 31091 at 860 m. One month of provincial CSV was downloaded via the public workflow. A 28-hour cross-source overlap supported UTC−7 for that October export. Recurring collection, private display, retention and sensor support remain open. The roadside site is separate from Apex Nordic.
- Probed a compact GeoMet WCS crop and decoded selected Datamart GRIB2 at two sites. The compact endpoint still needs one request per field and hour. The selected-file sparse pilot estimates about 201 MiB per cycle. ARM64 cost remains estimated. WEonG needs separate acceptance for categorical values, output datum and wet-hour applicability.
- Defined the first as-of verification dataset using one variable at Nelson CS against the existing archived IFS and HRDPS point forecasts. Real forecast errors require an approved private archive copy and adequate overlap. The plan defines coverage, bias metrics, event-block holdout and gates before local weighting.

The [research index](../research/forecast-intelligence-followup/README.md) links evidence, methods, resource caps, sequence and acceptance checks. The backlog, changelog and source notes link to the research.

## Verification and limitations

- Bounded public checks used the ECCC Datamart, GeoMet, Avalanche Canada station API and B.C. archive in the Cloud development workspace. Six ECCC files decoded with expected time and grid metadata. WCS time-range retrieval returned an XML error. A legacy path and a compact dated Datamart path returned 404 before the documented live directory succeeded. The targeted −1 snow-level class request timed out. A direct Whitewater page refresh was rejected by automatic approval review under the no-contact instruction. That part of the review relies on existing repository metadata evidence and the operator's samples. No resort request reached Whitewater and no provider correspondence occurred.
- A synthetic parser probe verified UTC−7 conversion and rejection of a future label. Service suite completed with **53 passed, 3 skipped**. The skips were optional Nginx and Restic/root recovery checks. The initial socket-restricted suite failed in archive tests because it could not bind local sockets. The full suite succeeded with local test sockets enabled.
- No actual Pi resource benchmark, production acceptance, backup check or verification against the private forecast archive was performed. No raw provider payloads or private data are in the PR.

## Dependencies, rollback and approvals

No runtime, provider budget, ingress, deployed configuration, database schema, scheduled work or backup changes are part of this PR. The existing archive pin and handoff contract remain applicable. Closing the unmerged PR rolls back the proposal. A documentation revert is sufficient if it is later merged. The next implementation candidate is an offline Nelson as-of verification pilot using a separately approved archive copy. Mountain-clock edits, a recurring ECCC feed, Hall Creek activation, WEonG display and any production upgrade each need separate review and approval.
