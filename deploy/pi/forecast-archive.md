# Forecast archive installation and recovery

This procedure prepares a fresh v1 installation. Use the [direct monthly commissioning procedure](forecast-archive-monthly.md) when a populated v1 archive already exists.


The owner reports that production v0.5.1 is finalized and physically accepted. The archive writer is absent and handoff is disabled. The installer below is a review candidate. Run it only in an approved maintenance window after the runtime pin and backup setup have been reviewed. The archive is a separate infrastructure change from the dashboard.

## 1. Review and preflight

- Review the installer diff and approved full Git commit. Keep a clean, trusted operator-owned checkout with the approved commit. Stage `archive_adapter.py`, `upgrade.py` and `whitewater-forecast-archive.service` from that same tree into one root-owned directory with a protected parent. The adapter stages its own immutable runtime with the existing verified Git staging primitive. It never copies the dashboard's `current` tree.
- Privately verify an exact full ID for an encrypted System checkpoint that recovers the current Mountain configuration, release record and **original** backup script. Compare script bytes, mode 0700 and root ownership. Preserve this checkpoint's ID and recovery context independently, including the credential and backend recovery procedure. The installer records the approved checkpoint ID. The independent restore is the operator's preflight evidence.
- Use the installed wrapper's private configuration and arguments to verify the effective System wait it passes to the permanent utility. If it relies on the Python default, confirm the installed implementation uses 900 seconds. The installer requires the verified effective wait explicitly and pins the wrapper's digest. It does not evaluate the private wrapper or its configuration. Confirm the actual wrapper and application unit layout with their existing procedure.
- Verify the installed job retains the 30-minute start timeout, an active enabled timer, the existing failure unit, four category inputs and one stable lock inode. Confirm the System invocation resolves `restic` to its existing executable in the job's credential context. Review the protected randomized stage, saved script/configuration and ordinary cleanup. The adapter checks the known shell structure and approved digest and leaves undisclosed bytes intact. If an anchor differs, review the actual change privately and obtain a revised adapter.
- Set a callout budget that includes online SQLite staging, Restic, exact snapshot lookup, both selective restores, checks and cleanup. Reserve additional time for the original staging, the other three category uploads, up to 17 seconds for the bounded archive configuration preparation, and normal job cleanup and notification. The recorded 84-second four-category run is one observation. With a verified 900-second wrapper wait, a 300-second callout and a 150-second outer reserve fit both timers. Adjust from representative timings and preserve both installed outer timeouts.

Choose a window clear of the next scheduled backup so the short maintenance lock does not overlap a timer start. The first block installs only the reviewed maintenance tool. Set `INSTALLER_SHA` to its approved full SHA and `TRUSTED_TOOLS` to a new private directory under an existing root-owned parent. Run from the trusted operator checkout.

```bash
(
  set -e
  test "$(git --no-replace-objects rev-parse --verify "$INSTALLER_SHA^{commit}")" = "$INSTALLER_SHA"
  tool_stage="$(mktemp -d)"
  trap 'rm -rf -- "$tool_stage"' EXIT
  for file in archive_adapter.py upgrade.py whitewater-forecast-archive.service; do
    git --no-replace-objects show "$INSTALLER_SHA:deploy/pi/$file" > "$tool_stage/$file"
  done
  sudo install -d -o root -g root -m 0700 "$TRUSTED_TOOLS"
  sudo install -o root -g root -m 0644 "$tool_stage/"* "$TRUSTED_TOOLS/"
)
```

The remaining commands use the root-owned entry point and the operator checkout. After `inspect`, populate the digest variables from the locally reviewed script and wrapper. Set `ARCHIVE_SHA` and `ARCHIVE_VERSION` to the approved runtime containing the relative-System support. Set `CHECKPOINT_ID` from the independently verified prior snapshot.

```bash
adapter=(sudo /usr/bin/python3 -IB "$TRUSTED_TOOLS/archive_adapter.py" --repo "$CHECKOUT")
"${adapter[@]}" inspect

PINNED_ARCHIVE_RUNTIME="/opt/whitewater-mountain/archive-releases/$ARCHIVE_SHA"
plan=(--script-sha256 "$REVIEWED_SCRIPT_SHA256" --wrapper-sha256 "$REVIEWED_WRAPPER_SHA256"
      --commit "$ARCHIVE_SHA" --version "$ARCHIVE_VERSION" --checkpoint "$CHECKPOINT_ID"
      --deadline "$CALLOUT_SECONDS" --wrapper-wait "$VERIFIED_WRAPPER_WAIT"
      --reserve "$OUTER_RESERVE_SECONDS")
"${adapter[@]}" preflight "${plan[@]}"
```

Preflight holds the Mountain release lock then the existing System lock. It verifies a finalized dashboard release, default-off handoff, the runtime tree and adapter compatibility, and runs Bash syntax and systemd unit validation in scratch. It starts no service. Keep the root-private journal and original script in `/var/lib/whitewater-forecast-system`. A prior interrupted transaction must be resolved before a fresh installation.

## 2. Two installation milestones

**Install with handoff off.** Use the same plan as preflight. This starts the writer with boot disabled and leaves the app process and opt-in alone. It changes one backup-loop statement. The existing System job stages the configuration under the randomized top-level directory and still passes the System directory to Restic by its relative name. Only the checked archive DB/manifest use absolute staging paths. The one System snapshot contains the original System layout, the new installation record, the writer unit, the modified script and explicit opt-in absence, as well as the empty archive. The permanent upgrade utility continues to use the same System tag and selectors.

```bash
"${adapter[@]}" install "${plan[@]}"
"${adapter[@]}" verify empty
```

The verification command runs the existing oneshot once and records its exact verified full ID. With release lock held, it releases the System lock before starting the job so the job takes its established fd 9. It reacquires the lock before accepting the receipt. Privately record this milestone's snapshot ID, receipt checksums and archive UUID. If the pinned runtime or archive configuration prep fails before launch, the script performs the original System backup once and returns failure to the existing trap and alert. The launcher imports the pinned callout and checks its entry point before publishing the prepared configuration inside the System stage. If the import fails, the original backup runs once with the original inputs. Publication is the retry boundary. From that point, the launcher returns the callout status without retrying. Exit 3 indicates completed base System backup with failed archive work. Exit 1 reports a failed invocation, System backup or hard timeout. An interrupted callout can leave a verified or unverified System snapshot. Check the journal and lock before an explicit retry. The four jobs and existing retention and pruning policy remain in place.

**Activate after separate approval.** The adapter requires the verified empty milestone, checks the pin and boot state, enables writer boot, installs the app opt-in and restarts the dashboard once. It checks loopback health and the effective process environment. Let existing due checks populate both IFS and HRDPS. Use local writer status to monitor progress. There are no extra provider requests. Allow up to two nominal three-hour cycles for evidence. If both have not arrived, inspect the existing provider state and archive status before deciding whether to roll back. Run the second encrypted verification only after both are present.

```bash
"${adapter[@]}" activate
sudo -u whitewater-mountain sh -c 'cd "$1" && /usr/bin/python3 -EsB -m mountain_service.forecast_archive status /var/lib/whitewater-forecast-archive/archive.sqlite' sh "$PINNED_ARCHIVE_RUNTIME"
"${adapter[@]}" verify active
```

The second receipt must retain the verified archive UUID and contain both source watermarks, the actual app drop-in and enabled writer state. Keep the exact activated snapshot ID, manifest and configuration-record checksums, restore paths and UID/GID in the independently accessible private recovery record.

## 3. Bounded ARM64 checks

Before installation confirm Pi 5 ARM64, `getconf PAGESIZE` reporting 16384, Restic 0.18.0 in the job context, and the intended writer UID/GID. Use `findmnt -T`, `df -h` and `df -i` on the intended archive and scratch filesystems. The owner reported 202 GB and roughly 15 million free inodes. Budget the 512 MiB DB/WAL cap, two full-size temporary copies and the 256 MiB shared free-space floor. Confirm the dashboard retains its independent 32 MiB per-file cap.

At the empty milestone check the running writer, disabled boot, socket and DB modes, private service UID, SQLite integrity through the verified snapshot, and unit sandbox properties. The writer's local status should become ready within the installer's bounded poll. Verify expected dashboard and edge health and preserve the effective sandbox and limits. At the active milestone check app-to-writer socket access using the naturally due captures, DB/WAL bytes, telemetry, persistence and the actual four backup outcomes. Verify exact snapshot recovery and ownership. Rehearse low disk, near-capacity WAL and reboot on a separate ARM64 fixture or during a separately approved maintenance test. Preserve live space and live forecast data during fault injection. [Isolated test evidence](../../review/forecast-archive-installation/README.md)

## 4. Future dashboard upgrades

Pin the writer and System callout together under `/opt/whitewater-mountain/archive-releases/<full archive SHA>`. Keep this directory outside ordinary dashboard release cleanup. Before deploying a future app while handoff is enabled, compare the candidate's `forecast_archive compatibility` handoff contract with the pinned writer. If missing or incompatible, perform a separately reviewed infrastructure rollback or handoff disable before wrapper preflight. Keep the archive pin and history available. Pin or schema changes require their own compatible backup and rollback set.

For an approved future application release, the installed wrapper commands are:

```bash
sudo mountain-upgrade status
sudo mountain-upgrade preflight "$APPROVED_APP_SHA" "$APPROVED_APP_VERSION"
sudo mountain-upgrade deploy "$APPROVED_APP_SHA" "$APPROVED_APP_VERSION"
# After physical acceptance
sudo mountain-upgrade finalize
```

Verify the ordinary application acceptance gates and that the finalization's selected System snapshot also verified the enabled archive set. Use the existing recovery/finalization procedure for pending or interrupted app deployments. A dashboard `current` switch does not change the writer or backup pin. [Permanent upgrade and recovery procedure](README.md#one-command-activation-for-a-reviewed-release)

## 5. Full rebuild and rollback

For rebuild, use a single verified System snapshot from the intended milestone. Recover the ordinary Mountain files with the permanent selection procedure. Restore the installation record and infrastructure files from `FULL_ID:/raspberry-pi-system` with `--include /mountain-archive` into fresh private scratch. Restore the archive by scoping to the **parent** of its recorded absolute `.system-archive-<suffix>` path and selecting the two exact children beneath that name. This lets Restic set the original archive UID/GID and mode 0700 on the bundle directory. Verify the record SHA, file fingerprints, archive manifest SHA, UUID and watermarks against the private receipt.

Get the recorded full pin commit from a trusted operator checkout or independently preserved verified Git bundle. Reconstruct the exact reviewed runtime, even if all previous release directories were lost. Use the [verified Git staging procedure](README.md#stage-a-reviewed-release) or the permanent utility's Git tree verification primitive, targeting the independent root-owned archive pin. Use `forecast_archive compatibility` from that path and compare its schema, application ID and handoff version. From the pin, verify both restored sets before copying anything live:

```bash
/usr/bin/python3 -EsB -m mountain_service.archive_install verify "$RESTORED_CONFIG_SET"
/usr/bin/python3 -EsB -m mountain_service.forecast_archive verify "$RESTORED_ARCHIVE_BUNDLE" \
  --file-owner "$RECORDED_ARCHIVE_UID" --group "$RECORDED_ARCHIVE_GID"
```

Restore the compatible unit, System script and intended app opt-in together. Recreate the verified archive UID/GID, root-only System scratch and normal lock/credential infrastructure. Install the standalone archive at a clean DB path with no SQLite siblings. Test an as-of query in scratch. Keep collection and writer boot off until recovery approval. If the local journal is lost, recover the **original** script from the independently recorded pre-install checkpoint for any infrastructure rollback. Keep prior snapshots until the rebuilt verified checkpoint and release are accepted.

With the local journal, rollback is one command:

```bash
"${adapter[@]}" rollback
```

It uses both locks, verifies known installed bytes, restores the saved script atomically, removes the archive opt-in, disables and stops the writer and removes its unit. The app restarts only if activation began. It retains the pin, data, journal and all encrypted snapshots. The command is retryable after interruption while artifacts match the recorded pre/post hashes. If they have drifted, stop and use the independently verified checkpoint and private operator procedure. Check dashboard/ingress health and confirm the original four-category result through the existing job. A later reinstall or migration after archived data exists needs a reviewed data-preserving procedure.
