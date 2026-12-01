# Reusable upgrade utility validation

The owner reports v0.4.1 accepted for normal production use. This review branch starts at merged v0.4.1 commit `f58f51fc261c4ea570270dd383299ea26b6e87be` and changes deployment tooling and documentation.

## Owner-reported Pi evidence

Independent selective recovery used the existing encrypted System backup, with no additional category. All ten selected Mountain files matched their installed contents, ownership and modes. The other 50 audited installation paths passed. The recovery record template was generated. The previous upgrade utility stopped before creating a valid receipt, so the production workflow has yet to pass end to end.

| Production observation | Utility coverage |
| --- | --- |
| Operator-owned 0600 password and root-owned 0600 Rclone config under the existing private operator directory | Open each component by descriptor, check owner and mode, and stage read-only inputs for Restic in temporary private storage. Rclone may rewrite its copy. Original ownership, permissions and credential files stay in place. |
| Root-owned firewall configuration mode 0644 | Require a regular root-owned file with no group/other write bits. Verify the installed mode and group in the restore. |
| Restic and Rclone installed under `/usr/bin` | Use the existing binaries and established service. |
| Repository config 8.4 s, snapshot metadata 10.1 s, listing 48.5 s, verified selective restore 44.9 s | Default to 120 s for metadata and listing operations and 300 s for restores. Separate timeout and failed-exit diagnostics. |

## Development validation

Run the utility suite as the unprivileged checkout owner with Restic and Rclone available. It uses Debian 13 x86-64, synthetic files, scratch Git histories, an encrypted Restic repository through a local Rclone backend, and simulated systemd services. No production backup, credential, installation or service was accessed.

The original candidate passed 32 upgrade tests, 32 service and Nginx tests, and 32 Chromium tests. The sticky-lock follow-up passed all 34 upgrade tests. The rerun included the native encrypted snapshot integration with Restic 0.18 and Rclone 1.60 on the scratch host. Service and browser code were outside the follow-up scope.

```sh
RESTIC_PATH=/usr/bin/restic python -B -m unittest discover -s deploy/pi/tests -v
NGINX_PATH=/usr/sbin/nginx python -B -m unittest discover -s mountain_service/tests -v
CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s tests -v
```

| Area | Coverage |
| --- | --- |
| Recovery | A native Restic/Rclone fixture discovers a tagged snapshot, the archive prefixes and separately staged record. It verifies the installed manifest and rejects an incorrect exact ID. An unrelated mixed tree remains outside the restore selection. Synthetic cases reject missing or duplicate paths, symlinks, changed bytes or modes and an incompatible template. |
| Credentials, locks and waits | Mixed-owner descriptor checks, unsafe symlink and file mode rejection, temporary credential cleanup, supported firewall mode, configurable restore budget, command timeout versus failed exit, and suppressed subprocess stderr. An existing flock rejects overlap. The native fixture also takes that same lock when its simulated backup service runs. |
| Preflight and activation | Full Git identity and packaged bytes, file modes and CLI version. Verified restore before downtime, no pointer/configuration change during preflight, approved scoped payloads, unchanged runtime state, startup and readiness failures, atomic pointer switch and exact rollback. Local replace refs and omitted runtime archive files are rejected. |
| Acceptance and interruption | Durable state survives a fresh installation object representing a restarted process. A simulated power loss leaves activation pending and blocks another deployment. Rejection restores prior config, pointer and recovery record. A failed rollback preserves the journal. |
| Finalization | The native fixture produces a new encrypted snapshot from its simulated System job and re-verifies the accepted record and entire Mountain manifest. Additional tests cover failed record publication, an in-progress job on retry, a backup that completed during a failed attempt, and selection of one exact result after ambiguity. Retry keeps the candidate active and avoids a duplicate backup where a result already exists. |

The earlier test attempts caught expectations tied to the old record-publication timing and a sandbox scratch directory with an untrusted owner. The tests now exercise pending acceptance and create fixtures under a trusted temporary parent. No production trust check was relaxed.

## Pending Pi checks

The owner confirmed that the existing System backup service is a loaded, repeatable oneshot with `RemainAfterExit=no`, was inactive during the check, and uses an existing root-owned mode-0600 regular lock in a root-owned mode-1777 `/run/lock`. The Pi's `/run` is tmpfs. The operator can use the same lock path and backup service without configuration or permission changes.

The sticky-parent regression uses real 1777 and 0600 modes and real inodes and lock contention, with the root UID simulated at the descriptor check. It rejects unsafe directory and file ownership, a writable non-sticky directory, a lock with group or other permissions, symlink paths, and credential access through the shared parent. A scheduled-snapshot regression verifies that the candidate configuration paired with the prior record during pending acceptance fails exact recovery of the prior release. Discovery then selects the verified pre-activation snapshot. [Snapshot recovery guidance](README.md#choose-a-consistent-recovery-snapshot)

Run the documented non-disruptive production preflight against the existing credentials, timing and snapshot layout after approval. Keep the manual deployment and rollback procedure available until a separately approved activation, physical acceptance and finalization run succeeds. [Pi runbook](README.md#one-command-activation-for-a-reviewed-release)
