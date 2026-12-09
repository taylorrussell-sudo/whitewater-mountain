# Monthly archive production qualification handoff

Completed 2026-12-09T07:23:28-07:00 (America/Vancouver). This final planned infrastructure sprint reviewed the monthly candidate and prepared the direct v1 production commissioning procedure.

## Repository and review status

Whitewater Mountain, branch `feature/archive-production-qualification`, based on main `82dcf89bac7e6c28c7849d3cb317243f9271de23` (merged PR #35). Qualification commit `cf93b992ff195cbc636935f3a7409b3234376e03` precedes this report. The candidate is development-reviewed and proposed in draft. Merge, deployment, production preflight and recovery acceptance are pending. [Draft PR #36](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/36)

## Changes and decisions

- Kept complete exact routine encrypted recovery. A same-size corruption in a sealed data blob passed normal Restic checks and an active-only restore. Full exact restore and authenticated pack reads detected it. The cadence remains the proposed 30-minute planning baseline for routine recovery. A separate weekly exact semantic drill is proposed during qualification.
- Confirmed absolute randomized paths in Restic metadata even for a relative System category input. Default grouping split five System snapshots into five streams. A host-and-category scoped test expired two base-only IDs, preserved nine other category IDs, and independently recovered all three retained System snapshots after prune. These findings apply to the tested Restic version and fixture layout.
- Added recovery and expiry regressions, including failed routine verification, failed and interrupted independent acceptance, and an unsupported catalog version with a valid checksum. Kept PR #34’s four stages and the PR #35 runtime. Consolidated the operator path, added one-, three- and five-year resource and transfer estimates, and updated the backlog. [Qualification](../research/forecast-archive-expansion/production-qualification.md) · [Commissioning](../deploy/pi/forecast-archive-monthly.md) · [Backlog](../BACKLOG.md)

## Tests

Linux x86-64, Python 3.12.14, SQLite 3.53.1, Restic 0.18.0 with isolated encrypted repository v2. Ran 74 service tests with 72 passing and two optional skips (root cross-UID recovery and the Nginx smoke test). All 13 archive adapter, 34 Pi upgrade and 32 offline analysis tests passed, including the three new encrypted grouping and fault tests. The initial sandbox runs blocked local Unix or loopback socket tests. The suites passed when rerun with local socket access. Checked runbook shell syntax, relative file targets and Git whitespace. The existing multi-year and near-capacity results carry forward because runtime files and restore behavior stayed identical.

## Production blockers and dependencies

Finalize physical dashboard v0.5.3 and its independent encrypted configuration acceptance. Obtain separate approval for read-only Pi preflight and verify installed pins, effective System policy and backend configuration, recent populated v1 recovery, retention of exact receipt IDs, and quota, scratch and timeout budgets. Complete isolated ARM64/NVMe, cross-UID, process death and power-loss rehearsal with measured throughput and resource usage. Obtain approval for direct cutover and provider opt-ins, then verify paused, core, GFS and expanded-point stages in order. The CLI and operator require the exact immutable runtime, existing credentials and private independently recoverable Git bundle. No production access, live records, provider calls or repository policy changes were part of this work.

## Rollback and follow-up

The draft changes documentation and tests. Revert the qualification and handoff commits to undo them. During a later authorized commissioning, return to the v1 infrastructure only before monthly publication. After publication, pause or recover the monthly archive and preserve its newer history. Reserve further development for historical snowpack visualization and forecast intelligence using detached copies and approved observations while production qualification proceeds separately.
