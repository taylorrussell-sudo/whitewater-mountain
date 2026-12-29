# Capacity and recovery decision

**Defer commissioning.** Extract forecast-only evidence and qualify observations before assuming more archival complexity. Keep present retention, encryption, System job, locks, storage, 512 MiB budget, alerts and exact recovery tests intact. No backup inspection or benchmark against private storage took place.

### Different budgets

| Evidence | Interpretation |
|---|---|
| Owner check · about 2.14 MiB after ~24 days | ~0.42% of 512 MiB, roughly 510 MiB gross difference. One reading includes unknown transient WAL, initial pages and index effects. It is neither a growth series nor a Google Drive quota measurement. |
| Illustrative v1 arithmetic | 2.14/24 ≈0.089 MiB/day or ~32.5 MiB/year. Static extrapolation of remaining gross space would yield ~15.7 years. Doubling to 65 MiB/year gives ~7.8 years. Neither is a retention commitment. [Earlier plan](../forecast-intelligence-phase-1/archive.md) allowed 45–60 MiB/year. Re-estimate from repeated like-for-like measurements, including main/WAL peaks, disk free and recovery scratch. |
| Installed writer | 4 KiB SQLite pages, FULL synchronous WAL, manual checkpoint pressure, one MiB transaction reserve, 256 MiB free floor and main page ceiling. Revisions compressed at level 1, exact repeats reuse payload storage but add rows/indexes. Advancing axes often defeat deduplication. Held readers can impede truncation. Pressure can pause capture. Do not access a live writer for this study. |
| [Monthly synthetic comparison](../forecast-archive-expansion/monthly.md) | 43 sampled backups, 42.53 MiB history, 67.16 MiB encrypted monthly vs 431.73 MiB monolithic **v2**. ~84.4% reduction in that specific workload only. No equivalent measured saving for this private v1. |
| [Qualification scenarios](../forecast-archive-expansion/production-qualification.md) | Expanded local 42–235 MiB/year, encrypted planning case ~66–371 MiB/year using 1.58×, excluding legacy history, other categories and backend overhead. At 48 attempts/day if confirmed, even year one full verification downloads might total 50–314 GiB per 30 days. Five-year high transfer ~1,116 MiB per restore, ~18.6 min at 1 MiB/s before semantic audit and other jobs. No observed production bandwidth implied. |

The important constraint may be **authenticated recovery time and cloud repository growth** before local space. SQLite page changes and randomized staging can increase chunk turnover. Restic deduplication and native compression reduce repeated storage but cannot remove bytes required to restore to empty scratch. Rclone/Google Drive quota, transfer limits, competing usage, repository format, actual retention grouping by paths/hosts/tags, protected IDs, transient maintenance space and full restore deadlines are unknown here. Require separate authorized preflight with measured headroom and effective policy evidence. Never infer expiry or recommend a prune based on these estimates.

### What v2 buys

V1 already supports coverage, retrieval-based change and as-of replay, paired powder forecasts and temperature/wind/snow errors **if** separately matched observations exist. More v1 history has scientific value without commissioning. Monthly v2 preserves one sealed legacy prefix, seals subsequent UTC **intake** months, keeps one active segment and a durable checksummed catalog. Global IDs and retrieval order cross segment boundaries. It adds rollover, locking, catalog crash recovery, version compatibility and restore inventory burden. It cannot retroactively create absent predictors, station truth or run provenance.

Core point extensions could separate precipitation amount, solid fraction, residual rain and wet-bulb context. Stored GFS T/Z profiles enable signed crossings and terrain diagnostics, with distinct model/column limits. Neither supplies an independent snow board, snow density or verified IFS/HRDPS microphysics. Reopen if qualified observations and a predeclared experiment justify unavailable inputs, or measured storage/transfer/restore trends threaten headroom over the commissioning horizon. Seek planning review at <12 months projected safe margin in any constrained resource, sooner for recovery failures. That is a review trigger only. Require ARM64 equivalent drills for failure/restart, cross-UID, CPU, memory, 16 KiB kernel pages vs SQLite page size, WAL pressure, catalog recovery, encrypted recovery deadlines and exact replay equivalence. No automatic cutover.

### Preserve every recovery gate

Use [monthly commissioning prerequisites](../../deploy/pi/forecast-archive-monthly.md), [stages](../../deploy/pi/forecast-archive-v2.md#L53-L80) and [qualification](../forecast-archive-expansion/production-qualification.md) in a **separately reviewed** project. Resolve stale candidate release references against accepted dashboard, operator and backup pins. Before transition require an exact populated v1 encrypted checkpoint, verified installation/configuration and rebuildable runtime, approved locks, consistent final quiescent copy and unchanged UUID, hashes, compressed payloads, IDs, sightings and replay across ties. Four additional distinct acceptance gates remain mandatory.

| Gate | Independent exact encrypted System restore must prove |
|---|---|
| 0 Paused | Handoff disabled, correct migrated runtime, complete verified prefix and replay with matching configuration. |
| 1 Core | Fresh usable legacy-compatible IFS and HRDPS at both points under that activation. |
| 2 Core + GFS | Fresh core from both plus usable original GFS profile. |
| 3 Core + GFS + point extras | Fresh expanded records with complete required extras and core at both points for both models, plus fresh usable GFS. |

Bind each to exact full snapshot, repository, current activation epoch, configuration and runtime fingerprints, catalog and all required segments, UUID, watermarks and qualifying new IDs. Restore, authenticate, audit semantic integrity and compare replay before advancing one stage. No reused old receipt, manifest-only shortcut, skip of sealed history or automatic rollback discarding later captures. Preserve separate dashboard rollback. Failure stops progression and preserves all evidence. A diagnostic success proves neither encrypted recovery nor migration readiness.
