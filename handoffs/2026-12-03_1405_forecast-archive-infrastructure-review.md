# Whitewater Mountain forecast archive infrastructure follow-up

Completed at `2026-12-03T14:05:04-07:00` (America/Vancouver). Resolve the independent infrastructure review on PR #21. Production v0.5.0 remains pending physical acceptance.

## Repository and status

- Repository `taylorrussell-sudo/whitewater-mountain`, branch `feature/forecast-intelligence-phase-2`, reviewed head `00ab41af57ada91fc14b383bb5ae6ed6409ebd2a`, implementation commit `eb16764eceb538d9cd002c2aec6168e5ae1ea230`. [Draft PR #21](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/21)
- v0.5.1 remains a proposed release. Archive collection defaults to disabled. No merge, deployment, production access, or production backup modification occurred.

## Changes and decisions

- Pin the writer and System callout to a common immutable archive release independent of the dashboard app pointer. The existing randomized System stage carries the writer unit, app opt-in or recorded absence, installed System script and an installation record with file checksums, ownership, boot intent, full Git SHA, version and compatibility contract. The callout verifies the set alongside the online DB snapshot and manifest in one exact System snapshot. [Installation, compatibility and rebuild](../deploy/pi/forecast-archive.md)
- Restore the archive bundle as a child of private System scratch so Restic applies the archived UID/GID and mode. The snapshot process drops to the archive account with no supplementary groups, an explicit locale-only environment and no inherited System lock descriptor. Restic uses the existing credentials and lock. One callout deadline covers staging, Restic, lookup, restores, verification and cleanup. Preserve installed System and permanent wrapper timeout settings, the other category jobs, the existing alerts and retention without pruning.

## Verification and approval

- 16 targeted tests passed on Cloud with the root drill run separately. A network-disabled x86-64 Linux guest passed real root-to-unprivileged SQLite staging and encrypted Restic recovery. It verified directory/file ownership, a missing configuration failure with retained prior evidence, and rebuilding the original pin from Git after deleting the pinned runtime, live state and synthetic installed files. Rendered unit verification and runbook shell syntax checks passed. Original browser and unrelated application regression suites were outside this follow-up. [Verification record](../review/forecast-intelligence-phase-2/verification.md)
- Before production installation, inspect the actual wrapper and System script, randomized include/exclude rules, required helper and credential recovery, lock FD and notification paths, and the time available inside existing job and finalization limits. Repeat the complete drill on isolated ARM64 and verify reboot and socket access. Obtain separate approval before any installation or activation. Infrastructure rollback restores the original System invocation and disables archive handoff and the sidecar while preserving data and prior snapshots. Use the installed wrapper for an application rollback.
