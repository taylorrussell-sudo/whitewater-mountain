# Reusable Raspberry Pi upgrade utility

## Completion and release status

Completed at `2026-11-30T21:13:55-07:00` (America/Vancouver). Prepare a separate candidate for a reusable upgrade workflow using the established encrypted System backup.

Repository `taylorrussell-sudo/whitewater-mountain`, branch `deploy/reusable-pi-upgrades`. The implementation and validation commit is `15054589b13faf2473bd5056761edf444f35e2a2` on merged v0.4.1 base `f58f51fc261c4ea570270dd383299ea26b6e87be`. The owner reports v0.4.1 accepted for normal use. PR #17 remains a draft. No merge, release publication, production access, deployment, or backup architecture change was performed. [Draft PR #17](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/17)

## Changes and decisions

- The upgrader accepts the existing operator-owned private password and root-owned Rclone config from a trusted operator directory. Inputs are validated by descriptor. Restic sees short-lived private copies, with production scratch under volatile `/run`. Original credential ownership and permissions are unchanged. Root-owned firewall mode 0644 is supported.
- Restic metadata and listing default to 120 seconds and verified restore to 300 seconds. Discovery examines up to the five most recent snapshots for the existing System tag, infers exact archive paths, and stops on ambiguity. Full snapshot IDs and archive path overrides remain available. Diagnostics distinguish timeout, failed exit and incompatible Mountain paths without printing private values.
- The one-command upgrade verifies encrypted recovery and the full reviewed Git commit before downtime. Private digest-pinned plans can change specific existing Mountain environment and ingress files. Installation paths, units, firewall, unrelated environment values and SQLite state remain outside the plan's scope. Activation is journaled, checks readiness and retains the old recovery record until physical acceptance. Explicit rejection and ordinary activation failure restore the original pointer, config and record.
- Finalization preserves the established backup lock and repeatable System oneshot. It updates `release.txt`, starts the existing service, and verifies the selected files in a resulting snapshot before clearing the journal. Retry can reuse a completed result. The separate release lock and pending journal prevent another activation while acceptance or recovery is pending. [Operator runbook](../deploy/pi/README.md#one-command-activation-for-a-reviewed-release)

## Verification and limits

- The owner independently restored ten Pi files and verified their installed content, ownership and permissions. The previous utility stopped before writing a valid receipt. Production end-to-end utility validation is outstanding.
- The development runs passed 32 upgrader, 32 Nginx and service, and 32 Chromium tests. The native test used Restic 0.18 with a local Rclone repository, real encrypted System snapshots, a shared fixture flock and simulated services. It verified discovery, recovery, activation and a newly finalized snapshot. Failure fixtures cover timed-out commands, ambiguous paths and results, rollback, journal recovery after interruption, and retry without redeployment. The validation record describes early test failures and fixes. [Validation evidence](../deploy/pi/upgrade-validation.md)
- Confirm the actual canonical backup lock, oneshot contract and selector on the Pi before an approved non-disruptive preflight. Physical acceptance and an approved end-to-end production run remain separate. Keep the proven manual deployment and rollback procedure available. If a real pending operation is rejected, the utility restores the previous immutable release and verified configuration. A rollback after finalization uses the manual procedure and the earlier System snapshot. [Recovery steps](../deploy/pi/README.md#roll-back-or-remove)
