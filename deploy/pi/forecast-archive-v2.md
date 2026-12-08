# Forecast archive v2 migration and recovery

This procedure is for the installed, populated archive v1 at the exact reported pin `6f99edd726585a3a8de4254bbc2ab0b97497cb21`. The original archive adapter is a fresh-install tool. Use `archive_migrate.py` for an existing archive. This candidate changes only the archive runtime and its integration. Complete and finalize dashboard v0.5.3 physical acceptance as its own milestone before authorizing any Pi archive work. [Installed v1 runbook](forecast-archive.md) · [PR #33 transition design](../../research/forecast-archive-expansion/transition.md)

## Compatibility

| Dashboard sender | Writer | Live schema | System callout and restore |
| --- | --- | --- | --- |
| Legacy point v1 | Original v1 pin | 1 | Original v1 pin and installation/manifest format 1 |
| Legacy point v1 | Exact dual-format pin | 2 | Same dual-format pin, v2 installation record and manifest |
| Dual-format, both additions off | Exact dual-format pin | 2 | Same v2 System pin |
| Dual-format with approved GFS or point extras | Exact dual-format pin and matching archive UUID | 2 | Same v2 System pin and verified v2 recovery |
| Any expanded sender to older or mismatched writer | Baseline point handoff only when available | As supported by that writer | Accept an upgrade only after the exact pin and backup gates pass |

The v2 archive preserves the same application ID, DDL, 4 KiB SQLite page size, UUID, revision blobs and SHA-256 values, sighting rows and replay order. The v2 reader selects the latest sighting at or before the requested retrieval cutoff, breaking ties by ID. It reads both revisions without merging fields from older captures. The v2 writer accepts strict v1 point and v2 envelopes on schema 2. Old tools reject schema 2. A v2 writer requires the stamped database at boot and checks schema before writing. The v2 System job binds its exact runtime commit in both restored artifacts. The v1 checkpoint keeps its original record and manifest.

A dashboard-only rollback can restore a v1 sender without changing the authoritative archive, writer or System pin. GFS and point extras stop when the dashboard cannot emit them. Keep the cutover and rollback intervals in the private operating record.

## Read-only Pi preflight and ARM64 acceptance

Use the existing release and System locks. Compare systemd's effective command, fragment, overrides, boot policy, service UID/GID, runtime path, commit and fingerprints, and the installed System script and permanent wrapper against the approved v1 installation record. The candidate expects the existing backup oneshot to execute the reviewed script directly and the writer to have the exact reviewed command without effective overrides. Review discrepancies privately before adopting a different layout.

Perform the following on a **separate ARM64 fixture** before production authorization.

- Use the Pi 5 OS, Python, SQLite, 16 KiB kernel pages, Restic version, NVMe filesystem, cgroup and memory/CPU/file limits, and the actual writer and System UID/GID split. Run both production archive and Pi utility suites with Restic. Exercise boot and process restart, the private Unix socket, cross-UID restores and the exact v1 compatibility gate.
- Apply the production 512 MiB DB-plus-WAL and 256 MiB free-space floors. Record stress DB/WAL, queue admission and drops, cgroup RSS, CPU, disk bytes and free inodes under competing dashboard and backup load. Exercise a held WAL reader, full/low-disk pause, process interruption at each publication boundary, failed verification and normal recovery after releasing the reader. Compare a sealed full semantic audit and replay before and after the fault.
- At approximately 480 MiB, time the complete backup and independently verified encrypted restore and audit. Exercise real cross-UID boundaries and a realistic backup throughput limit. Budget the live DB plus the retained final v1 checkpoint, the candidate and concurrent scratch. On a shared filesystem, preflight requires four times current combined DB/WAL bytes free plus the 256 MiB floor. Recheck space when nearing capacity and on both paths if mounts differ.
- Preserve the current System lock inode, relative System input, absolute archive artifact paths, credential context, original four categories, timers, timeout and failure alerts. Confirm the exact runtime Git tree can be rebuilt without the Pi and that the approved restore windows fit the existing System job and permanent wrapper. Pin a private independently recoverable Git bundle and verify its tree.
- Inspect actual backup cadence, retention, last successful verified System snapshot age and private repository headroom. Use the accepted maximum checkpoint age for preflight. Choose a cutover window clear of the existing backup timer and long enough for measured semantic audits. A v2 activation requires separately approved provider retention and coverage.

## Guarded cutover

Stage the root-owned operator tools `archive_migrate.py`, `archive_adapter.py`, `upgrade.py` and `whitewater-forecast-archive.service` from the same reviewed Git commit, using the verified maintenance-tool staging method in the v1 runbook. Specify the existing protected Restic credential files or locator via the existing recovery context. Keep all values and receipts in the private operator record. Run each command only for its separately approved milestone.

```bash
migrate=(sudo /usr/bin/python3 -IB "$TRUSTED_TOOLS/archive_migrate.py"
         --repo "$CHECKOUT" --restic-password-file "$RESTIC_PASSWORD_PATH"
         --restic-repository-file "$RESTIC_LOCATOR_PATH" --rclone-config "$RCLONE_CONFIG_PATH")
plan=(--commit "$APPROVED_V2_SHA" --version "$ARCHIVE_RUNTIME_VERSION"
      --checkpoint "$VERIFIED_V1_SYSTEM_ID" --max-backup-age-hours "$APPROVED_MAX_AGE_HOURS")
"${migrate[@]}" preflight "${plan[@]}"
"${migrate[@]}" prepare "${plan[@]}"
"${migrate[@]}" cutover
"${migrate[@]}" verify
```

`preflight` and `prepare` independently restore the exact populated v1 System receipt, match both sets of restored configuration and archive fingerprints, audit every historic revision and sighting, and sample replay. Preflight uses temporary scratch. Prepare also stages the immutable v2 runtime and journals the installed set. The tool requires both locks, the finalized dashboard, unchanged installed files, protected credential inputs and the existing backup timer/failure policy. Cutover rechecks the approved age of the pre-change encrypted checkpoint before quiescing. It records only private evidence on the Pi.

Cutover journals before pausing handoff. It restarts the dashboard with the ordinary provider/cache settings, stops the writer, acquires its stable flock and requires a clean SQLite state. Close held readers if sidecars remain. The tool switches the quiesced v1 file to DELETE journal mode to prevent new read-only queries from creating WAL sidecars during publication. A sealed final v1 snapshot captures commits made after the first encrypted checkpoint. The utility compares every table row against the source, verifies the encrypted predecessor as an exact historical prefix, stamps a separate copy, checks the bytes and replay, and atomically installs it. The retained v1 final and original receipt remain separate and private. Writer and System repinning is journaled, and the expanded writer starts with intake paused. No provider check is forced for archive acceptance.

The first v2 `verify` runs the existing System oneshot, then independently restores its exact reported full snapshot ID and audits the archive. To use the latest already verified System job receipt, supply `verify --snapshot "$EXACT_SYSTEM_ID"`. No recurring job is added. A failed upload or verification leaves the preceding verified receipt available. Intake remains paused until the staged v2 checkpoint is verified.

## Intake and verification

Start with core point collection through the v2 writer. Independently adopt the dual-format dashboard release through its ordinary process before enabling an expanded switch. The v2 intake command applies the complete desired switch set.

```bash
"${migrate[@]}" intake
# After naturally due IFS and HRDPS captures
"${migrate[@]}" verify
# Optional stage using the existing GFS response. Point extras are off.
"${migrate[@]}" intake --gfs
# After naturally due point and GFS captures
"${migrate[@]}" verify
# Optional stage after the point request shapes are separately approved
"${migrate[@]}" intake --gfs --point-extras
"${migrate[@]}" verify
```

Use `--point-extras` alone for expanded points without GFS. The privately installed opt-in binds the expanded sender to the exact writer pin and archive UUID. The producer checks the writer's fresh readiness record and current private socket before using expanded requests or packets. A valid GFS reply without resolved crossings still enters the archive. Core cache and provider schedules and budgets stay independent of the archive. After HTTP 400/404/422, invalid shared schema or a response with no usable core data, the next eligible point check uses the original URL. The rejection persists across restarts for that exact shape. Requalify before clearing it with the service stopped using `python -B -m mountain_service resume-expanded-points --db "$WEATHER_CACHE"`, as the service account. Rate limits and access stops retain their existing scopes.

Allow normal due checks to populate both core point streams and every enabled v2 stream. The verification gate requires those streams in the exact encrypted restore since intake activation. Physically check the dashboard separately. Save the resulting full snapshot ID, fingerprints, runtime Git tree and recovery timings privately. [Provider qualification and source semantics](../../research/forecast-archive-expansion/production.md)

## Interruption, rollback and disaster recovery

- `status` reports the durable phase and verified snapshot IDs. During cutover, rerun `cutover` after resolving an environmental issue. The same verified pre/post hashes govern retry around publication. If the job or app changes or the state cannot be identified, hold both copies and inspect the journal. Preserve WAL and SHM. An interrupted copy can leave a private scratch directory and require space for another attempt.
- `rollback` quiesces intake first. When the authoritative DB still has schema 1 and the verified UUID, it restores the exact v1 writer and System script and verifies ordinary point intake. When the DB is stamped, it retains the v2 writer and backup pin and resumes only the writer with intake off. All records submitted after publication stay in the authoritative archive, including new v1-format sightings. If pins or identity are ambiguous, intake stays quiesced after the rollback check, with files preserved.
- `pause` disables intake after the first verified v2 recovery checkpoint. The compatible backup remains available for the entire authoritative history. Use a dashboard-only rollback for an app incident and keep the archive pin in place. Maintain the unchanged 512 MiB limit and report the capture gap during any forced pause.
- For a host loss, restore the two exact archive files and the archive installation subtree from one verified System snapshot using the paths in its receipt. Keep the restored archive staging directory as a child so Restic restores the original UID/GID and private mode. Recreate the exact runtime Git tree and verify the configuration using `archive_install verify`. Run `forecast_archive verify RESTORED_BUNDLE --schema 2 --runtime-commit "$ARCHIVE_SHA" --file-owner "$ARCHIVE_UID" --group "$ARCHIVE_GID" --audit` from the v2 pin. Use the original v1 pin and v1 arguments for v1 recovery. Compare the manifest, UUID, historic replay, latest point and profile probes, and fingerprints against the independent receipt before promoting the restored DB to a clean path. Restore the writer and System script together. Record the gap after the selected snapshot and obtain separate production recovery acceptance.

[Exact System restore and original script checkpoint](forecast-archive.md#5-full-rebuild-and-rollback)
