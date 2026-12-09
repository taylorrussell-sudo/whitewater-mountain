# Forecast archive v2 migration and recovery

Historical reference for the monolithic v2 candidate and PR #34 acceptance design. For commissioning the installed v1 archive, use the [direct monthly procedure](forecast-archive-monthly.md).

This procedure is for the installed, populated archive v1 at the exact reported pin `6f99edd726585a3a8de4254bbc2ab0b97497cb21`. The original archive adapter is a fresh-install tool. Use `archive_migrate.py` for an existing archive. This candidate changes only the archive runtime and its integration. Complete and finalize dashboard v0.5.3 physical acceptance as its own milestone before authorizing any Pi archive work. [Installed v1 runbook](forecast-archive.md) · [PR #33 transition design](../../research/forecast-archive-expansion/transition.md)

## Compatibility

| Dashboard sender | Writer | Live schema | System callout and restore |
| --- | --- | --- | --- |
| Legacy point v1 | Original v1 pin | 1 | Original v1 pin and installation/manifest format 1 |
| Legacy point v1 | Exact dual-format pin | 2 | Same dual-format pin, v2 installation record and manifest |
| Dual-format, both additions off | Exact dual-format pin | 2 | Same v2 System pin |
| Dual-format at accepted stage 2 or 3 | Exact dual-format pin and matching archive UUID | 2 | Same v2 System pin and stage-specific recovery |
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

The first v2 `verify` runs the existing System oneshot, then independently restores its exact reported full snapshot ID and audits the archive. To use the latest already verified System job receipt, supply `verify --snapshot "$EXACT_SYSTEM_ID"`. No recurring job is added. A failed upload or verification leaves the preceding verified receipt available. If a verification is interrupted after the job finishes, use the existing exact receipt with `--snapshot` to avoid starting another backup. Intake remains paused until the staged v2 checkpoint is verified.

## Intake and verification

Advance exactly one stage at a time. The previous stage must have an accepted exact encrypted restore before the next stage can change the collector. Adopt the dual-format dashboard through its ordinary release process before stage 2. Wait for naturally due captures after each intake change.

| Stage | Intake command | Evidence from the exact encrypted System restore |
| --- | --- | --- |
| 0 · Paused | `cutover` leaves handoff paused | The migrated archive, absent opt-in, exact v2 pin and fingerprints, and complete cutover history and replay |
| 1 · Core | `intake` | A fresh legacy-compatible record for each of IFS and HRDPS, with usable core fields at Lodge and Nelson |
| 2 · Core and GFS | `intake --gfs` | Fresh legacy-compatible records for both point models and a usable GFS pressure profile at the Lodge grid cell |
| 3 · Core, GFS and point extras | `intake --gfs --point-extras` | A fresh expanded point record from each model, with all four extra variables and core fields at both sites, and a fresh usable GFS profile |

```bash
# Stage 0 was verified at cutover.
"${migrate[@]}" intake
# After naturally due IFS and HRDPS captures
"${migrate[@]}" verify
"${migrate[@]}" intake --gfs
# After naturally due point and GFS captures
"${migrate[@]}" verify
# After separately approving the qualified expanded requests
"${migrate[@]}" intake --gfs --point-extras
# After naturally due expanded point and GFS captures
"${migrate[@]}" verify
```

For each active stage the journal records a new activation epoch before editing the opt-in. The effective collector environment must match, then the tool records the current sighting ID and the time activation finished. The opt-in includes the epoch, so an older snapshot of otherwise identical switches cannot qualify. Each accepted receipt ties the feature configuration, epoch, archive UUID, runtime pin and Restic repository to one full snapshot ID. Verification requires the previous stage's accepted snapshot in the same repository and a prefix audit of all previously verified archived history. Retrying `verify` for the same completed stage returns its recorded snapshot ID without another backup or restore when the live configuration is still applicable. A dashboard rollback to a legacy producer preserves its past receipts and requires downshifting before reporting an expanded stage as active and verified. During a pending transition, rerun the same intake command or select a lower stage.

The producer checks the writer's fresh readiness record and current private socket before using expanded requests or packets. After HTTP 400/404/422, invalid shared schema or a response with no usable core data, the next eligible point check uses the original URL. The rejection persists across restarts for that exact shape. Requalify before clearing it with the service stopped using `python -B -m mountain_service resume-expanded-points --db "$WEATHER_CACHE"`, as the service account. Rate limits and access stops retain their existing scopes. No GFS or point requests are triggered by the recovery check.

### Coverage required from the restore

Recovery inspects the latest eligible sighting per required source from the exact selected encrypted snapshot. Its ID must exceed the activation watermark, and its retrieval and ingestion timestamps must fall between activation completion and snapshot capture. A later legacy fallback therefore fails stage 3. The full archive audit verifies all history independently of the usability check.

- **Both point models and both sites.** Require a continuous UTC hourly axis within the source's supported window and at least 20 common numeric slots in the next 24 UTC forecast hours at each site. Apply this to core temperature, wind and snowfall in stages 1 and 2, and to all seven required fields in stage 3. Stage 3 also requires at least 153 numeric slots per field for IFS and 36 for HRDPS. These minima allow some missing values relative to the qualified 170-slot IFS and 40-slot HRDPS responses, including HRDPS's eight null tail slots.
- **Units and support.** Total precipitation, snowfall water equivalent and rain must be in millimetres accumulated over the preceding hour. Wet-bulb temperature must be in degrees Celsius at the valid hour. Core temperature and wind are instantaneous and core snowfall covers the preceding hour. Diagnostics distinguish numeric zero, explicit missing values, omitted fields, rejected fields and all-null arrays. Zero precipitation, snowfall or rain counts as numeric coverage.
- **GFS.** Require the returned Lodge grid terrain, all configured pressure levels and both arrays at each level. Temperature uses degrees Celsius and geopotential height accepts `m` or `meter`, both at the valid hour. At least 20 of the next 24 hours need two adjacent levels with numeric temperature and monotonically ordered heights above terrain. Lower layers and individual slots can be null. The report includes numeric and null counts, above-terrain usable hours, masked pressures and missing pressures. Profiles with usable samples and no freezing crossing qualify. A structurally valid profile with no usable samples remains in SQLite and cannot qualify activation.

Coverage failures identify the source, site and variable or shared time/profile check. Wait for the next naturally due capture, then verify a snapshot containing it. Keep the full acceptance receipts and exact recovery artifacts in the private operator record. [Provider evidence](../../research/forecast-archive-expansion/production.md#provider-qualification)

## Interruption, rollback and disaster recovery

- `status` reports the durable phase, active and pending stages, and verified snapshot IDs. During cutover, rerun `cutover` after resolving an environmental issue. The same verified pre/post hashes govern retry around publication. If the job or app changes or the state cannot be identified, hold both copies and inspect the journal. Preserve WAL and SHM. An interrupted copy can leave a private scratch directory and require space for another attempt.
- `rollback` quiesces intake first. When the authoritative DB still has schema 1 and the verified UUID, it restores the exact v1 writer and System script and verifies ordinary point intake. When the DB is stamped, it retains the v2 writer and backup pin and resumes only the writer with intake off. All records submitted after publication stay in the authoritative archive, including new v1-format sightings. If pins or identity are ambiguous, intake stays quiesced after the rollback check, with files preserved.
- Use `pause` to stop archive intake, `intake` to disable both expansions while keeping core capture, or `intake --gfs` to disable point extras from stage 3. Reductions do not require stage acceptance, writer readiness or an idle System job. They can interrupt an in-progress verification, which rechecks the activation before committing any acceptance. The managed drop-in and ordinary dashboard restart still apply. Reductions preserve archive data and the most recent verified history watermark. Pausing reuses the original stage 0 proof. Re-enabling a changed stage requires fresh evidence for its new epoch and invalidates the later stages. Use a dashboard-only rollback for an app incident and keep the archive pin in place. Record any capture gap.
- For a host loss, restore the two exact archive files and the archive installation subtree from one verified System snapshot using the paths in its receipt. Keep the restored archive staging directory as a child so Restic restores the original UID/GID and private mode. Recreate the exact runtime Git tree and verify the configuration using `archive_install verify`. Run `forecast_archive verify RESTORED_BUNDLE --schema 2 --runtime-commit "$ARCHIVE_SHA" --file-owner "$ARCHIVE_UID" --group "$ARCHIVE_GID" --audit` from the v2 pin. Use the original v1 pin and v1 arguments for v1 recovery. Compare the manifest, UUID, historic replay, latest point and profile probes, and fingerprints against the independent receipt before promoting the restored DB to a clean path. Restore the writer and System script together. Keep handoff paused while confirming which activation receipt applies to the recovered setup. Record the gap after the selected snapshot and obtain separate production recovery acceptance.

[Exact System restore and original script checkpoint](forecast-archive.md#5-full-rebuild-and-rollback)
