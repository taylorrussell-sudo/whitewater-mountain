# Whitewater Mountain forecast intelligence Phase 2

Completed at `2026-12-03T12:59:45-07:00` (America/Vancouver). The objective was a recoverable prospective forecast archive with isolated failure handling and a separately reviewed System backup and installation candidate.

## Repository and release

- Repository `taylorrussell-sudo/whitewater-mountain`, branch `feature/forecast-intelligence-phase-2`, base `02b4a4c80b1dc53ebdd67983b4b8ce404558d846`, verified implementation commit `972088d657ff7dbedb6a22db5dee44668624bf2c`. [Draft PR #21](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/21)
- v0.5.1 is a committed candidate with archive collection disabled by default. No merge, deployment, production access or modification, backup job change, Pages publication or production opt-in occurred. Production v0.5.0 remains owner-reported active pending physical acceptance.

## Implementation and trade-offs

- The existing collector hands off validated IFS and HRDPS responses after successful cache commits. The owner-only socket, independent writer, WAL budget, low-disk pause and local status are separate from the live cache and dashboard. Captures preserve normalized values, product and point provenance, revisions, repeated sightings and nullable issuance. The lossy queue favors dashboard availability. Capture gaps can be detected from watermarks and journal counters, with incomplete visibility during outages. [Schema, provenance and operations](../review/forecast-intelligence-phase-2/README.md)
- The System callout creates a checked online SQLite snapshot with a manifest, verifies the exact encrypted Restic snapshot by selective restore and keeps a previous verified receipt when archive work fails. The installed utility handles only the compatible archive-disabled app release. A separate maintenance stage adds the sidecar and System callout, then activates handoff after acceptance and recovery verification. Roll back infrastructure first by reverting the System invocation and disabling the writer and opt-in, and use the installed utility's verified workflow for any application rollback. Preserve archive files and prior snapshots. [Migration and rollback](../deploy/pi/forecast-archive.md)

## Verification and remaining approval

- Passed 44 service, 41 Chromium, 34 upgrade and 16 proof-of-concept tests. The Restic drill verified committed WAL recovery, lock coordination and actionable failures with successful base System backup. Verified the exact staged app releases against scratch cache, HTTP health and rollback. Unit syntax passed in isolated user-mode verification. The full-horizon synthetic benchmark stored 5,840 captures in 26.93 MiB with a 27.76 MiB DB/WAL peak. Test corrections, measured CPU and RSS, and Cloud constraints are recorded. [Verification evidence](../review/forecast-intelligence-phase-2/verification.md)
- Complete physical v0.5.0 acceptance. Obtain separate approval and ARM64 evidence for the exact installed System integration, cross-UID permissions, actual filesystem and cgroup limits, reboot and interruption recovery, and opt-in. Confirm the approved forecast retention policy covers encrypted System snapshots. Review measured volume and gaps at one week and one month after activation. Historical backfill, weighting and observation expansion remain later work.
