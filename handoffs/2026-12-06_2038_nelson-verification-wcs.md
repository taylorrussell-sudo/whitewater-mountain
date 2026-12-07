# Codex handoff · Nelson verification and compact HRDPS research

Completed **2026-12-06T20:38:24-07:00** (America/Vancouver). Implemented private offline forecast verification and tested compact ECCC WCS and retrospective forecast access under approved PR #27. [Pull request #28 for independent review](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/28)

## Repository and release status

Repository `taylorrussell-sudo/whitewater-mountain`, branch `research/forecast-verification-wcs`, based on main `e8373bb5f1c18137564034f9280740a1ce90c84c`. Implementation and initial research commit `87803c51f93d1dfd69989257420f43879b66ab5a`. The PR is open. The owner reports production v0.5.1 operational and its independent forecast archive collecting with populated encrypted recovery verified. Merged v0.5.2 awaits deployment and physical acceptance.

## Changes and decisions

- `analysis/verify_nelson.py` reads a detached archive and ECCC Nelson CS Climate Hourly GeoJSON. It selects both models at 6/12/24-hour as-of cutoffs, validates station, units and temperature quality, and reports coverage and signed bias, MAE, RMSE, missingness, age distributions and observed-regime and local-time slices. The defaults are six-hour maximum retrieval age and a three-hour sensitivity. A conflicting duplicate observation is excluded and an incompatible forecast revision is counted without fallback. Outputs are text, JSON and an audit CSV in private scratch. [Operator procedure](../analysis/README.md)
- Verified one 15-field WCS cycle against six matching native GRIB2 files across both target points. WCS is highly compact, with approximately 174–184 KiB per sparse cycle including estimated HTTP headers. Production selection is deferred because an edge crop returned unmarked zeros, output rasters omit run/valid metadata, and availability can lag Datamart. Batching returned XML exceptions. Pi 5 processing and recurring-use budget estimates require review. [WCS evidence](../research/forecast-verification/wcs.md)
- Both Open-Meteo historical products supplied useful November samples. Single Runs exposed known requested initializations with matching valid axes. Previous Runs supplied 168 valid pairs at nominal 24 hours and showed date/model-specific gaps. The November week had no below−1°C observations. Keep the historical study separate from the prospective archive and leave weights uncalibrated. [Backfill and bias results](../research/forecast-verification/backfill.md)

## Verification and limitations

- `python -B -m unittest analysis.test_verify_nelson -v` passed **9** synthetic checks covering cutoffs including one-microsecond leakage and ties, all three horizons, revision reversion, missing and null values, station/quality/unit validation, checksum failure, read-only input preservation and deterministic private exports. A synthetic 14-day run joined 1,008 pairs in about 0.04 seconds on x86-64 with about 20 MiB peak RSS.
- `python -B -m unittest discover -s mountain_service/tests` ran 56 tests with **53 passed and 3 skipped**. The skipped tests cover optional Nginx, Restic and isolated root recovery checks. The checkout and staged diff checks passed.
- The earlier 00Z WCS cycle probe returned no-match responses while the native files existed. Initial matching GRIB retrieval through undated and incorrectly formatted aliases returned 404. The documented dated WXO-DD path succeeded. HTTP-200 WCS interval, list, multi-field and band-batching experiments produced XML exceptions. The targeted HRDPS April historical probes returned unavailable runs. The full result and provenance are documented in the research files. Raw payloads were temporary.
- The actual private archive, Pi runtime, deployment, backups and provider budgets were outside the verification scope. No Whitewater contact occurred. The station clock gate, Hall Creek ingestion, direct ECCC production collection and WEonG integration remain deferred.

## Dependencies, rollback and approvals

The offline verifier uses Python 3.10+ and the existing archive/schema reader. WCS experiments used local GDAL only. The archive writer, schema, handoff, scheduler and backups need no modifications. Close the open PR to withdraw the proposal, or revert its commits if later reviewed and merged. The next authorized operator step is the private 48-hour detached-copy smoke check, followed by the proposed 14-day study once overlap and event coverage qualify. Recurring WCS, provider-budget changes, weights and deployment require separate review.
