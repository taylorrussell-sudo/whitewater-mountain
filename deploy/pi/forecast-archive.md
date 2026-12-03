# Forecast archive installation and recovery candidate

Production v0.5.0 is pending physical acceptance. Complete that decision before scheduling archive work. The installed permanent `mountain-upgrade` wrapper handles the compatible application release. Installing or changing the writer, the app opt-in and the System backup integration requires separate approval. Keep the dashboard cache and its SQLite sidecars in place. [Permanent utility and recovery gates](README.md#one-command-activation-for-a-reviewed-release)

## 1. Stage the application and pin the archive runtime

The following are application commands for an approved existing installation, using the installed wrapper and its private operator defaults. Set the full approved app SHA and verified version first. Confirm the installed wrapper's command and options with its help. Add only arguments the installed wrapper and runbook require for this installation, such as the approved LAN origin for an active edge. Keep the archive opt-in unset and the writer stopped through physical acceptance.

```sh
sudo mountain-upgrade status
sudo mountain-upgrade upgrade --sha "$APPROVED_APP_SHA" --version "$APPROVED_APP_VERSION" --preflight
sudo mountain-upgrade upgrade --sha "$APPROVED_APP_SHA" --version "$APPROVED_APP_VERSION"
```

Verify loopback, approved ingress, source settings, stored provider stops and budget, boot and physical wall/phone behavior. Use `sudo mountain-upgrade reject` to reject an interrupted or failed pending activation. After physical acceptance use `sudo mountain-upgrade finalize` and verify the resulting System configuration recovery. Preserve the wrapper, locks, timeouts and normal finalization evidence. Begin the optional archive migration after finalization.

Pin the writer and the System callout to the **same** root-owned runtime at `/opt/whitewater-mountain/archive-releases/<full archive SHA>`. The archive pin and the dashboard's app release are independent. The archive pin must be rebuildable from a trusted operator-owned checkout of the canonical repository. Record the reviewed full Git SHA, CLI version, schema and handoff contract, and the Git repository and reachable approved ref. Independently preserve access to the commit, for example via a verified private Git bundle if repository access might be unavailable. Keep the pin outside routine app-release cleanup.

Build the pin from an unused, verified Git object with the [reviewed release staging and copy procedure](README.md#stage-a-reviewed-release), substituting `/opt/whitewater-mountain/archive-releases/$APPROVED_ARCHIVE_SHA` for its destination. The permanent utility's verified Git staging primitive can also build this directory during a rebuild. Verify the full commit identity, exact runtime tree (`index.html`, `mountain_service`, `poc`), CLI version, root ownership and service-readable modes. Never reconstruct it by copying files from the mutable `current` path or a surviving release directory. Run the following from the verified pinned runtime and compare it with the approved installation record.

```sh
/usr/bin/python3 -EsB -m mountain_service.forecast_archive compatibility
```

## 2. Inspect the installed System job before approving migration

The repository does not contain the installed System script. Inspect these points privately on an approved staging host or with the operator's copy of that script. Keep its real paths and credential details out of GitHub.

| Inspect | Required evidence |
| --- | --- |
| Script, unit and callers | Actual executable script, interpreter, oneshot/timer, service UID, timeout, finalization's existing wait, notification paths and traps. Identify every required helper, unit or environment file and confirm its existing System recovery coverage. |
| Randomized staging and selection | Creation, ownership, lifetime and cleanup of the existing private randomized stage; exact base System inputs, excludes, tag, host and single backup call. Confirm the new `mountain-archive/` subdirectory is included under that stage and that the two explicitly appended archive artifacts are included. Keep the live DB/WAL/SHM and abandoned temporary stages excluded. |
| Lock scope | Actual stable lock inode and inheritable fd, established acquisition order and lease through configuration capture, staging, Restic, verification, notifications and cleanup. Confirm availability during wrapper finalization. |
| Credentials and preconditions | Existing Restic/Rclone context, exact existing global options, Restic restore syntax, and script content eligible for encrypted backup. Keep credentials in their existing protected files or context. Review the System script's runtime pointer and required helper files. SQLite snapshot children receive only the explicit locale environment. |
| Time and error handling | Unchanged job and finalization timeouts, and measured remaining time for the callout after normal setup and before the enclosing job's notifications/cleanup. Ensure the budget covers normal System backup plus archive verification. Trace callout codes into existing System alerts. Preserve the independent Music, Home Assistant and Calendar categories and keep automatic prune disabled. |

Use release lock then System lock for approved maintenance writes, with existing stable inodes. Release both before starting the System oneshot or using the permanent wrapper. Keep the prior verified System snapshot and root-private copies of all files you change through the rollback window. If the job cannot meet the interface above with the existing timeouts, pause installation and review the adapter against the actual script.

## 3. Install and prove the compatible configuration set

1. Confirm a direct NVMe-backed state directory with expected service UID/GID, mode 0700, sufficient inodes, a 512 MiB DB/WAL budget and the 256 MiB free-space floor. Plan for two full-size copies for staging and verification. The app keeps its separate cache and 32 MiB per-file limit. Render the [writer unit](whitewater-forecast-archive.service) with the exact approved archive SHA. Verify it with `systemd-analyze verify`, atomically install it as root mode 0644, reload systemd and start it without enabling boot. With the dashboard opt-in unset, verify the empty archive and writer state. Check access to the pathname socket across the two sandboxed units in the approved staging drill.
2. Preserve the existing System stage and callout position. In its fresh randomized System staging root, add a private `mountain-archive/` directory containing the installed writer unit, the exact app opt-in drop-in or an explicit absence marker, the **modified** System backup script, and `installation.json`. The record describes installed destinations, SHA-256, mode, UID/GID, boot intent and the archive runtime pin and contract. The normal System configuration and Mountain release record stay in their existing selection. If other System files are required to run the script, verify their existing coverage with the same snapshot. Review sensitive fields and store this set only in private scratch and encrypted System backups.
3. The following is **schematic adapter code**, requiring the installed job inspection above. Variable names, argument arrays, failure routing and staging location are illustrative. The job must still make one original System backup if archive configuration staging fails. Avoid a shell `set -e` path that exits before that backup. If the configuration step fails, report it via the existing notification path and let the callout detect the missing set and perform the base backup. If the pinned runtime cannot launch the callout at all, the outer job must use its original base System invocation under the same lock and report the archive failure. Once the callout has started, use its result and the existing failure/retry path. A hard timeout can leave a snapshot, so do not blindly run a second backup.

```sh
# Within the existing job, after acquiring its established flock.
cd "$PINNED_ARCHIVE_RUNTIME"
# Add --writer-at-boot only if the writer is enabled at boot.
/usr/bin/python3 -EsB -m mountain_service.archive_install record \
  "$EXISTING_SYSTEM_STAGE/mountain-archive" --commit "$APPROVED_ARCHIVE_SHA" \
  --writer "$INSTALLED_WRITER_UNIT" --opt-in "$INSTALLED_APP_DROPIN" \
  --system-job "$INSTALLED_SYSTEM_SCRIPT"

/usr/bin/python3 -EsB -m mountain_service.archive_system \
  --source "$ARCHIVE_DB" --scratch "$PRIVATE_SYSTEM_SCRATCH" \
  --configuration-root "$EXISTING_SYSTEM_STAGE" \
  --lock "$EXISTING_SYSTEM_FLOCK_PATH" --lock-fd "$INHERITED_LOCK_FD" \
  --restic "$EXISTING_RESTIC_BINARY" --tag "$EXISTING_SYSTEM_TAG" \
  --timeout "$AVAILABLE_CALLOUT_SECONDS" \
  "${existing_global_options_as_restic_arg_flags[@]}" -- "${existing_system_backup_arguments[@]}"
```

Each global flag or value is one `--restic-arg=VALUE` in its existing order. The arguments after `--` are the established arguments after `restic backup` and must already select the randomized System stage. The callout appends the two explicit forecast files. Retain the existing stage and category selection, lease, status and cleanup logic. Use the job's protected locator and secret files or established environment context. Preserve the timer and keep retention and automatic pruning unchanged.

The callout uses a single deadline for SQLite staging, the base Restic backup, snapshot lookup, both selective restores, verification and cleanup. Optional staging is capped at one quarter of the budget and at 90 seconds. The work deadline leaves up to five seconds for cleanup. A process-level deadline also covers local bookkeeping and cleanup. Normal child timeout kills the Restic process group, including backend descendants. The existing oneshot remains the outer supervisor. If a deadline leaves a private orphan or `in_progress` marker, verify the job and lock are idle before removal. Set the budget from measured remaining time inside both existing outer timeouts. Do not extend either outer timeout to accommodate the candidate.

4. After installing the reviewed adapter, run the existing System oneshot with the opt-in unset. Require one full System snapshot ID verifying the configuration set and archive snapshot/manifest together. The callout restores both selections from that ID. Code 3 means the base System backup completed but archive staging, configuration/DB verification, or reporting failed. Code 1 means a failed System invocation/backup or hard timeout. Preserve existing notifications for both failure modes and keep the previous verified receipt. Confirm one snapshot per normal run, all four category outcomes and that configuration recovery through the wrapper still resolves its expected files.
5. Record the exact full snapshot ID, configuration and archive subtree paths, configuration-record and manifest checksums, archive UUID and watermarks, restored writer UID/GID and pinned runtime identity in the independently available private recovery record. Alert through the existing path if archive verification has not succeeded within two ordinary System intervals. Treat failed archive results as configuration-only where ordinary configuration verification passes.

## 4. Activate and upgrade

After separate approval, atomically install the review-matched root-owned app drop-in with `[Service]` and `Environment=MOUNTAIN_FORECAST_ARCHIVE_SOCKET=/var/lib/whitewater-forecast-archive/ingest.sock`, adjusted to the canonical socket. Ensure the environment file does not override it. Reload systemd, restart the app in the approved window, and enable the writer at boot after verifying launch and private ingress. Let the naturally due IFS and HRDPS requests supply the first captures. Verify both watermarks and take and verify a new System snapshot that includes the now-present drop-in and recorded writer boot state.

Before every future app upgrade or rollback while handoff is enabled, stage and inspect the candidate app's `forecast_archive compatibility` output against the **pinned** writer handoff contract. Verify the current writer and System callout still use the same exact pin and their last verified set matches installed infrastructure. A dashboard release with the same handoff contract can use the ordinary wrapper with untouched archive infrastructure. Check the archive can still capture and that wrapper finalization's System backup verified the archive set. A retry or explicit result snapshot is acceptable only with successful archive verification for the selected result as well as the wrapper's normal checks.

For an absent or incompatible handoff contract, remove or disable the opt-in in a separately reviewed infrastructure change **before** running wrapper preflight. Keep the old pinned writer and backup runtime with their compatible DB and verified snapshot while the app upgrade runs with handoff off. Treat any change of archive pin, schema or ingestion contract as a separate atomic migration and rollback set. Leave the old pin, DB and verified snapshot available until compatibility, recovery and physical acceptance have passed. Never let a dashboard `current` switch implicitly upgrade the writer or backup code.

## 5. Full NVMe rebuild and selective recovery

1. Re-establish the established System repository/credentials and stable lock using independent recovery material. Choose a **single exact verified System snapshot** containing the intended Mountain base release record and config, archive configuration set and matching archive DB/manifest. Use `last_verified` or the independent private record. If the receipt was lost, inspect tagged snapshots using `restic ls` for exact sibling paths and independently verify the complete set before promotion. A pending app activation or unverified archive result is insufficient. Restore into fresh root-private scratch under the agreed lock. Verify the usual app release and System configuration per the permanent wrapper's recovery runbook.
2. Restore the configuration set from its exact randomized System stage using `restic restore FULL_ID:/exact/system/stage --target PRIVATE_CONFIG_SCRATCH --include /mountain-archive`. Restore archive files by scoping to the **parent** of the recorded `.system-archive-<suffix>` and select exactly `/.system-archive-<suffix>/forecast-archive.sqlite` and `/.system-archive-<suffix>/forecast-archive.json`. Restic then restores the archive directory as a child with its archived UID/GID and mode 0700. The outer restore target stays owned by the System job. Compare restored directory and file ownership without normalizing it before verification. Protect all decrypted artifacts.
3. Read the pinned SHA/version from the independently checked record. Get that exact commit into a fresh trusted operator checkout and reconstruct the pinned runtime as in step 1. This works with all previous release directories missing. Verify ownership, Git tree, CLI version and compatibility output. From the reconstructed runtime, the following are executable checks once their arguments are set to the exact scratch paths and recorded IDs from the restore.

```sh
/usr/bin/python3 -EsB -m mountain_service.archive_install verify "$RESTORED_CONFIG_SET"
/usr/bin/python3 -EsB -m mountain_service.forecast_archive verify "$RESTORED_ARCHIVE_BUNDLE" \
  --file-owner "$RECORDED_ARCHIVE_UID" --group "$RECORDED_ARCHIVE_GID"
```

Compare the DB UUID, checksum and source watermarks with the receipt. Compare the configuration record SHA-256, installed destinations, file bytes/ownership, recorded boot policy and runtime pin. Recreate the approved service identity with the recorded numeric UID/GID after checking for collisions. Rebuild the ordinary dashboard release independently using the established release record. Test a known as-of query as the archive owner on a private scratch copy.
4. Promote only after verification. Restore the three infrastructure artifacts together and install the standalone archive DB at the intended path with no SQLite siblings. Preserve the superseded archive privately if present. Initially keep writer boot and app handoff off in the scratch/rebuilt installation. Restore the prior opt-in and boot intent only after explicit acceptance, release/cache health and a new verified System snapshot. Archive recovery RPO is the latest verified watermark plus recorded gaps.

## 6. Interruptions and rollback

For interrupted application activation use `sudo mountain-upgrade status` and the established `reject` or finalization workflow. For interrupted infrastructure changes compare installed artifact digests, pin and enabled state with the pre-change record under the coordinated locks. Restore the previous System invocation first if the adapter is unverified. Remove the archive-only App opt-in, reload and restart the app in the approved window, then stop and disable the writer. Preserve archive DB/WAL/SHM and verified snapshots. Verify baseline loopback, ingress and all four backup outcomes. Perform any app rollback through the installed wrapper after infrastructure rollback.

The [verification record](../../review/forecast-intelligence-phase-2/verification.md) distinguishes isolated ownership and rebuild evidence from outstanding ARM64 and installed-script checks.
