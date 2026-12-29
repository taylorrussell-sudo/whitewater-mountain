# Proposed one-pass owner diagnostic · pending review and authorization

**Follow-up** — use [the consolidated operator procedure](operator.md) for the proposed Pi assessment. This page preserves the original compact and detailed research commands and their safety contract.

Use only after independent code review, an approved full research SHA and permission for one existing private recovery copy. No request here to log into a Pi, trigger backup, fetch data, restore a runtime or start the application. Prefer an isolated offline non-service account on a private analysis machine. There is no raw export or upload mode.

### Input gate

1. Use a **previously verified** populated v1 System recovery set under the [installed selective recovery procedure](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/6f99edd726585a3a8de4254bbc2ab0b97497cb21/deploy/pi/forecast-archive.md#L90-L99). Require one exact full encrypted snapshot ID and independent trusted recovery record with expected installation/runtime, archive UUID, watermarks, archive manifest SHA-256 and verified original UID/GID/modes. Compare them privately. Use the digest of the exact forecast-archive.json bytes including final newline, **not** the database checksum inside, receipt digest, configuration checksum or Restic ID. Do not hash an untrusted local pair to generate its own expectation.
2. If no such detached pair or trustworthy receipt exists, **stop**. Separately review selective recovery from a single already accepted System ID into new private scratch, preserving the restored parent and two exact children, validating ownership, matching installation record and manifest privately with the pinned tools. If only a trusted embedded manifest exists, separately establish its exact canonical byte digest against the verified restore before authorizing this procedure. No live main-file copy, new snapshot job, raw status transfer, journal conversion or production action proposed here.
3. Use a fresh analysis copy of the two verified artifacts only, in `$HOME/ww05a-detached`, canonical mode 0700 outside Git, service, shared, synced and backup staging paths. Files `forecast-archive.sqlite` and `forecast-archive.json` must be mode 0600 regular single-link and owned along with the directory by this unprivileged user. Keep original recovery artifacts and IDs untouched. No symlinks, mounts to production, competing processes, sidecars or other files. Trust the entire ancestry, checkout and local filesystem. Do not weaken permissions or change owner on the original. Any provenance or isolation doubt blocks this step.
4. Independent reviewer should check the diff, current supported Python/SQLite, matching checkout modules and owner-safe working directory. Test with synthetic inputs first. No environment-specific installation required. The CLI expects a valid local UTC clock and uses UTC−7 only for post-change Nelson dates. Resource limits target the initial small archive. ARM64 qualification still pending.

### One command group in Bash

From the root of a **clean, pinned and reviewed** checkout. Enter the reviewed commit ID, then the independent manifest SHA-256 at the hidden prompt. Never include the latter in a command, screen capture or report. Disable tracing, history capture of prompts and session recording. Do not pipe an uninspected report to a network service.

```bash
(
  set +x
  set -eu
  umask 077
  read -r -p 'Approved full WW-05A commit > ' approved
  test "$(git rev-parse HEAD)" = "$approved"
  test -z "$(git status --porcelain)"
  read -rs -p 'Trusted archive manifest SHA-256 > ' expected
  printf '\n' >&2
  printf '%s\n' "$expected" | python3 -ISB \
    research/ww-05a-forecast-verification-pilot/diagnose.py \
    --detached "$HOME/ww05a-detached"
)
```

The hidden input is read on stdin. The CLI takes the explicit directory only. It has no fallback search. Python isolated mode, no site startup and no bytecode cache. Keep only exit 0 JSON after local inspection. [Exact synthetic stdout and interpretation examples](EXAMPLE.md). No owner action was run here. The optional final argument `--details` **instead of** the compact mode is for separately approved local analysis. It replaces summary windows with lead tables. Do not paste detailed output or private provenance. End the private scratch study per existing data handling policy, without touching an original or any backup.

### Safety and failures

[Installed snapshot contract](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/6f99edd726585a3a8de4254bbc2ab0b97497cb21/mountain_service/archive_backup.py) uses SQLite online backup with a consistent committed view including WAL, seals the **destination** in rollback format and records a manifest. This utility never invokes snapshot, writer, service, checkpoint, journal change, immutable mode, repairs, VACUUM or database writes. Before SQLite, it checks the directory, files, size, standalone header and independent manifest hash. It reuses [check_detached](../../mountain_service/archive_migration.py), [v1 verify](../../mountain_service/archive_backup.py) including file hash, DELETE journal query, stored schema, page size, app ID, version, canonical UUID, full integrity, FK and source watermarks. Analysis uses mode=ro, trusted_schema off, query_only and a read transaction. File identity, size, metadata and directory contents are rechecked before emission. These checks detect accidental mixing. They do not protect against a hostile same-UID process, mount replacement, forged recovery record or an untrusted SQLite library. A bare valid database cannot prove snapshot completeness.

Every ID must be contiguous from one for this unpruned writer. Check source, clocks, flags in insertion order and revision reachability. Reuse [bounded zlib and strict JSON parser](../../mountain_service/archive_format.py) through decode_revision, no trailing bytes, ≤128 KiB expansion and ≤66,000 compressed bytes, exact hash, v1 contract and canonical re-encoding. Validate every sighting at its own retrieval hour and reconstruct the reviewed 64 KiB maximum sender envelope to check exact model, provenance, request shape, units, axis, site and values. A legitimate older producer variant may consequently be rejected. Review separately. Do not rewrite it. Clock reversals between retrieval and ingestion are counted and ineligible for strict decisions. Future-to-snapshot clocks are rejected.

Linux limits of 256 MiB virtual memory, CPU soft/hard 75/80 seconds, alarm 120 seconds including stdin, core dumps off, manifest 16 KiB, DB 64 MiB, 3,000 total sightings, 125 elapsed days through capture. These diagnostic bounds do not change archive limits. Linear in captures × bounded hourly fields plus sorting and finite target queries. No partial success for oversized input. If over limit seek bounded-reader review, never shorten or prune the input.

| Exit | Meaning and action |
|---|---|
| 0 | Verified supported artifacts, including possible empty archive. Review counts before interpreting. |
| 2 | Usage or missing 64-character expected digest. Check command privately. |
| 3 | Unsafe path, root, missing pair, permissions, sidecar, wrong standalone header or input changed. Stop. |
| 4 | Receipt mismatch, timestamp, unsupported schema, UUID, integrity or watermark failure. Reconcile with recovery evidence. |
| 5 | Invalid ordering, clock bounds, revision, payload or semantic contract. Isolate and review against producer pin. |
| 6 | Explicit resource limit or timeout. No sampling fallback. |
| 7 | Other analysis/runtime failure. Review environment locally. |

OS termination, SQLite interruption or early Python import failure can instead produce a signal or stage-specific error. Treat **every** nonzero, missing or truncated output as no result. Share at most the fixed category. Never paste tracebacks, paths, digest, manifest, UUID, command transcript or credentials.

### Compact report key

Fixed model order in arrays is IFS, HRDPS. Levels in arrays are >0, ≥5, ≥10, ≥15, ≥25, ≥40 cm. UTC labels truncated to minutes. Counts are integers. Distribution triples are median, nearest-rank p95, max. Empty estimates are null. Unlisted counter entries mean zero only for evaluated counters. [Detailed conventions](archive.md).

- n, distinct, reused are sightings, unique revisions, n−distinct. cycles null means unknown. utc is first/last validated retrieval. whole24_n_utc adds count and first/last with a complete next 24 whole Lodge snow hours and nonnegative lag. days is touched/inclusive span, per_day uses span, days_both counts dates with any capture of each.
- interval_h uses successive retrievals. idle_h ends at capture of the snapshot. suspect_slots covers internal intervals, idle_slots covers the terminal gap. gaps6 counts internal sorted intervals only. writer_flags is historical stored flags. out_of_order compares against prior maximum. lag_s is ingestion minus retrieval. Negative and >60 s diagnostic counts are separate.
- changes counts adjacent pairs with axis change, numeric overlap change, availability mask change on overlap, returned point change, no jointly numeric overlap, axis change with comparable unchanged overlap and no cell/mask change, identical digest. Categories overlap.
- numeric_slots gives numeric/axis length per field summed over sightings. lodge_snow adds null slots by position (all-empty slots separate), axis holes, captures with no next endpoint, ≥24/48 consecutive endpoints from retrieval hour +1, 40/48 and pure tail-eight counts, common, changed and mask-change bin counts. phase_n_median gives retrieval hour modulo six mapped to sample count and median consecutive endpoint reach. grid_n_ok_lodge24_late gives total ticks, timely selections, complete Lodge 24 h snow and clock/late exclusions.
- overnight and day24 are start-cutoff decisions. n is all target dates, both is common complete, only gives individual-only counts. Neither = n−both−sum(only). abs_cm is mean absolute model difference. Model, joint and split vectors are counts on both. last_step_flips15 gives [up,down] per model from start−6 to start, conditional on two complete forecasts (last_step_n).
- Details add per-field nulls, reach, repeated retrieval clocks, daily count distribution over touched dates, tick coverage, selection reasons, lead comparisons, all_available marginal counts, signed cm, changes from prior listed longer lead, timing shift in hours (positive later), spread [four-way n, mean change in absolute difference, narrowed, widened], and at09 single-hour coverage [IFS, HRDPS, both] and adjacent revisions [n, signed mean, mean absolute]. Zero count alone at a distant cutoff conveys no disagreement.
