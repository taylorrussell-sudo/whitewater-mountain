# Forecast archive v2 review corrections

**Completed** 2026-12-08T20:26:45-07:00 (America/Vancouver)

**Objective** Correct the independent review findings in draft PR #34 while preserving the installed archive design and measured backup research.

**Repository and status** Whitewater Mountain, `feat/forecast-archive-v2`, draft PR #34. The reviewed baseline was `6422847d6811ae9a598df2a37ec29f8ea3bc8792`. The correction implementation is `b7d1d1664acb426143ff83858b7d3d950bafe2a4` with this handoff in the same PR. Archive schema 2 and dashboard runtime version 0.5.3 remain the candidate. Production access, deployment, live migration, Drive writes and merge were outside development. [Draft PR #34](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/34)

## Changes and decisions

- Require four sequential stages with exact encrypted acceptance after each. Progress from paused v2 to legacy-compatible core, then GFS, then expanded points. Stage receipts bind the runtime commit, archive UUID, epoch, configuration and snapshot. Retrying completed verification returns the existing receipt. Pause and downshift are available while the System job or restore runs. Verification checks the activation again before recording acceptance.
- Evaluate the latest eligible sighting of each required source in the exact restored snapshot. Require both sites, continuous hourly axes, correct units and time support, usable core and optional values, and GFS arrays with terrain and missing-value evidence. Document coverage minima based on the qualified point horizons. Allow explicit HRDPS tail gaps, zero precipitation and usable GFS profiles without freezing crossings. [Operator matrix and thresholds](../deploy/pi/forecast-archive-v2.md#intake-and-verification)
- Preserve all records when pausing or rolling back an authoritative v2 archive. Restore verification audits the previously accepted archive prefix, even after a downshift resets later stage receipts. No SQLite format, archive writer, collection schedule, backup artifact, storage limit or retention changes. Monthly SQLite segmentation remains separate. [Storage evidence](../research/forecast-archive-expansion/backup-storage.md)

## Verification and remaining gates

The correction passed 66 service tests, 11 archive adapter tests, 34 Pi upgrade tests and 19 expansion prototype tests on x86-64. Two optional environment-specific service drills were skipped. Both runbook shell blocks passed Bash syntax checks. The staged fixture used an isolated encrypted local Restic repository and verified all four stages. It rejected skipped stages, stale and mismatched receipts, incomplete transitions, and a snapshot missing GFS despite a newer live capture. It also exercised a pause during exact restore. Coverage tests checked missing sites, sources, variables, invalid units and support, explicit nulls, omitted and rejected fields, and valid dry and no-crossing forecasts. The completed near-capacity and 43-cycle benchmark results carry forward. [Development evidence](../research/forecast-archive-expansion/production.md#independent-review-corrections)

For branch rollback before installation, revert the correction in the draft. For any future installed archive, use the data-preserving rollback and exact compatible pin specified in the runbook. Keep physical dashboard v0.5.3 acceptance, Pi preflight, ARM64 acceptance, archive activation and production encrypted recovery as separate operator gates. The Pi, deployed backup context and live provider responses were outside the correction. [Operator rollback](../deploy/pi/forecast-archive-v2.md#interruption-rollback-and-disaster-recovery) · [Backlog](../BACKLOG.md)

**Final recheck** 2026-12-08T20:28:58-07:00 (America/Vancouver). Cached expanded-stage receipts also require a running dashboard with expanded handoff support. The full local encrypted sequence passed again with a legacy-dashboard rejection check. The prior receipt remained available in the journal.
