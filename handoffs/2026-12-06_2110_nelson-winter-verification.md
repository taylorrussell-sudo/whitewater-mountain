# Codex handoff · Nelson winter verification

Completed **2026-12-06T21:10:15-07:00** (America/Vancouver). Extended retrospective winter verification and added a repeatable observations-only refresh for a fixed private prospective assessment. [PR #29 for independent review](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/29)

## Repository and release status

Repository `taylorrussell-sudo/whitewater-mountain`, branch `research/nelson-winter-verification`, based on main `27d4c777abe9a67227a797d2191d5a867025850e` after PR #28. Study plan locked in `b81d556`, then implemented and documented in `8ca1154ca5598210596efac45b40af7860fbce41`. PR #29 is open for independent review. The operator reported that the first private Pi analysis verified its archive copy and produced 41 forecast-eligible hours, of which 23 had eligible observations and all were above +1°C.

## Deliverables and decisions

- `analysis/verify_winter.py` supports bounded manual Previous Runs and Single Runs retrieval and separate offline retrospective scoring. It validates inputs against the locked study plan and reports common-pair coverage, bias, MAE, RMSE, near-freezing confusion counts and performance by observation-conditioned regime and civil daypart. Its equal-weight mean requires both models.
- `analysis/fetch_nelson.py` downloads a timestamped, hashed observation edition over a fixed UTC window. `analysis/verify_nelson.py` accepts that edition without changing prospective replay semantics. Repeat the same bounds with the same detached archive after delayed observations arrive. Keep the original edition and report. [Operator procedure](../analysis/README.md)
- The locked 2024–25 conditions had 288 eligible Nelson observations and no common pairs because IFS Previous Runs returned nulls across all tested months. In the 288 paired 2025–26 hours, MAE was 2.27°C for IFS, 2.04°C for HRDPS and 1.82°C for equal weight. Near-freezing sensitivity was 22%, 15% and 24%, respectively. All three sampled HRDPS Single Runs were unavailable. Consequently no common exact-lead winter scores were calculated. Six paired weather blocks justify further investigation with already-available forecast predictors and forward event holdout. No correction or weight was fitted. [Results and coverage](../research/winter-verification/results.md)
- A February Southridge CSV/API overlap supported UTC−8 for those 24 hours. Site, permissions, date coverage and snowfall limitations are documented for Southridge, Hall Creek, Redfish Creek, Kootenay Pass and Stagleap. No accepted independent mountain snowfall series was identified. The Whitewater clock, compact WCS and WEonG gates remain open on the backlog. [Mountain evidence](../research/winter-verification/mountain-stations.md)

## Verification and limitations

- Analysis suite **15 passed**, including six new tests. A paging test initially used a future date from the fixture clock. Pinning the synthetic test clock exercised the intended incomplete-response branch. The synthetic service suite ran **56 tests with 53 passed and three optional skips** (Nginx, Restic and root recovery).
- Ran the reusable retrospective scorer against the downloaded public bundles and repeated it offline with byte-identical case CSV and text. Verified the fresh public observation edition's checksums and UTC bounds. Two closely spaced current-window pulls both had 31/52 eligible hours and a latest row about 22 hours old. A synthetic refresh showed a later edition filling a missing hour with the archive and cutoffs fixed. The live sample did not establish a publication SLA.
- Bounded development requests included 12 Previous Runs, six Single Runs (three run-unavailable), six historical and two recent ECCC Climate Hourly calls, and limited B.C./Avalanche Canada source checks. Temporary raw data stayed outside Git. No Whitewater communication or private production access occurred. No production runtime change or activation took place.

## Dependencies, rollback and next acceptance

Standard-library Python 3.10+ suffices. No new runtime integration, scheduled collector, schema, writer, backup or security change is part of this PR. Close the open PR to withdraw it, or revert its commits after any later merge. First repeat the fixed private prospective assessment after delayed observations arrive. Expand to independent varied winter blocks and compare against both individual models and equal weight before considering adjustment. Qualify Redfish Creek or Southridge as its own site, subject to field, clock and permission evidence. Future production sourcing or weights require separate review.
