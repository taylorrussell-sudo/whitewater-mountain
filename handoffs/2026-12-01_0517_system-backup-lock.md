# System backup lock compatibility

## Completion and status

Completed at `2026-12-01T05:17:27-07:00` (America/Vancouver). Address the production prerequisite finding on the existing System backup lock in PR #17.

Repository `taylorrussell-sudo/whitewater-mountain`, branch `deploy/reusable-pi-upgrades`. The implementation and tests are at `cbc567f243b688067c46ecfe01c1a40d00848c00` on reviewed head `29e985fe92a057ad2c428257a6b56100e66d387c`. PR #17 remains a draft. No merge, deployment, production access or backup configuration change was performed. [PR #17](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/17)

## Change and evidence

- The owner confirmed the existing repeatable backup oneshot and volatile runtime directory. The established regular lock is root-owned and mode 0600 in a root-owned mode-1777 sticky directory. The upgrader now permits that immediate parent for the backup lock alone. The lock must be root-owned and private. Directory and file opens still use descriptors and reject symlinks. Locking still uses the existing inode, with no file creation. Credential path checks carry forward.
- The runbook pins recovery during pending physical acceptance or interrupted activation to the pre-activation verified System snapshot for the prior release. A scheduled snapshot can capture configuration changes alongside the old release record. Select and verify the complete configuration, units and record from a single known-good snapshot. For accepted recovery, use the finalized evidence or finish pending finalization first. [Runbook](../deploy/pi/README.md#choose-a-consistent-recovery-snapshot)
- All 34 upgrade tests passed on the development host, including native encrypted Restic/Rclone recovery. The fixture uses real mode bits and flock contention with simulated root UID metadata. Negative cases cover unsafe ownership and modes, symlinks, a writable non-sticky directory and credentials under the shared parent. The scheduled-snapshot regression rejected mixed configuration and selected the verified predecessor. All ten Pi runbook shell blocks passed syntax checks. [Validation evidence](../deploy/pi/upgrade-validation.md)

## Remaining validation and recovery

The owner-reported prerequisite checks are complete. The revised utility still needs a separately approved non-disruptive Pi preflight. Production v0.4.1 remains the accepted release. Keep its known-good pointer, verified snapshot and existing manual recovery procedure available. Closing the draft withdraws the proposal before merge. [Activation and rollback](../deploy/pi/README.md#one-command-activation-for-a-reviewed-release)
