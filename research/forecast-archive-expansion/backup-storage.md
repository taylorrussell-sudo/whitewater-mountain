# Encrypted forecast archive storage comparison

## Existing recovery path

The installed design takes a SQLite online copy and seals it in DELETE journal mode before Restic reads it. The archive database and manifest use absolute paths under a randomized private stage. The existing relative System input, job lock, credentials, tagging and configuration recovery path stay in use. The callout reopens the exact encrypted snapshot with Restic and checks the restored archive and installation record before updating the last verified receipt. DB/WAL bytes, the logical snapshot database and encrypted repository storage are different quantities. [System recovery procedure](../../deploy/pi/forecast-archive.md)

SQLite places new revision rows in a B-tree keyed by hash, so a new forecast may modify pages throughout an otherwise append-only history. A checked SQLite copy preserves those page changes. Restic splits file contents into variable-length chunks, looks up existing content IDs and compresses new repository v2 blobs. It can reuse unchanged chunks even from files with changed paths. Small scattered page mutations can still cause whole chunks to enter new encrypted packs. Once a segment is immutable, future System snapshots can reference its chunks without sending the same content again. Sealing can therefore reduce rewritten historical bytes while preserving complete recovery. [Restic content-defined chunking](https://restic.readthedocs.io/en/stable/100_references.html#backups-and-deduplication) · [Repository format and compression](https://restic.readthedocs.io/en/stable/100_references.html#repository-format)

## Measurement design

The isolated experiment uses Restic 0.18.0 with new encrypted local repository v2 stores and distinct synthetic passwords. It measures actual repository object file lengths, including pack, index, snapshot, key and configuration overhead. It records each backup's net change in repository bytes and Restic's reported new plain and packed bytes. Logical input bytes represent all snapshot input files, including unchanged segments. The ratio of newly stored plain bytes over input bytes estimates how much input Restic had to store again before compression. This estimate includes small metadata contributions. It is not a cloud allocation measurement. Backend-specific quota usage, other System data, existing repository overlap, credential changes and production network throughput are outside the experiment.

The fixture creates changing forecasts every three hours for IFS and HRDPS and every six hours for GFS, with overlapping valid times, variable wet and dry bins, terrain and null coverage. Dates span December 25, 2025 through January 4, 2027. Backups sample daily cycles in six seven-day windows that span monthly, quarterly and annual boundaries, plus the first date. The final window includes the last date. Between those windows all forecasts continue to be added to the same history. The checked-in runbooks describe the existing timer and retention but do not publish the private schedule or Restic retention selectors. The experiment retains every measured snapshot and uses the daily windows to sample repeated increments. It also reports the larger increments after sampling gaps. A real private retention simulation needs the verified existing policy. No production schedule, retention or repository was queried or changed.

The v1 monolith uses the original three-point-variable payload and provides a continuity baseline. The v2 monolith and all segmented v2 variants carry the same full forecast history. The segmented fixture copies the exact row IDs, archive UUID, hashes and compressed revision bytes from the production v2 writer. It makes the active segment available in every snapshot and includes all older segments, so each snapshot's complete history is independently recoverable. The alternatives compare ordinary SQLite segments, stable gzip-encoded sealed monthly SQLite files, and native Restic compression disabled. Active SQLite snapshots still use their ordinary byte representation. Recovery decompresses gzip to a private copy before audit and replay. The final exact encrypted restore checks file bytes, full semantics, every historical sighting and stored revision digest across v2 layouts, and a sample of as-of requests through segment boundaries.

```sh
python -B -m analysis.archive_expansion.restic_growth --restic /path/to/restic
```

## Measured repository storage

Linux x86-64, Python 3.12.14, SQLite 4 KiB pages and Restic 0.18.0. Each layout ran 43 encrypted backups. The v2 variants carried 7,520 identical sightings with their original compressed revision bytes and IDs. Each restored v2 layout matched the complete archive UUID, sighting row and compressed revision digest, plus 430 historical as-of results. The v1 comparison contained 6,016 point sightings. Figures are MiB unless marked otherwise.

| Layout | Local SQLite history | Final logical backup input | Actual encrypted repository | Encrypted packs | Estimated unchanged or deduplicated input |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1 SQLite monolith | 27.75 | 27.75 | 178.35 | 178.28 | 27.5% |
| v2 SQLite monolith | 42.32 | 42.32 | 431.73 | 431.64 | 29.5% |
| Monthly SQLite | 42.53 | 42.53 | 67.16 | 67.12 | 88.9% |
| Quarterly SQLite | 42.30 | 42.30 | 120.05 | 120.00 | 80.3% |
| Annual SQLite | 42.36 | 42.36 | 352.63 | 352.55 | 42.4% |
| Monthly with gzip at seal | 42.53 | 33.62 | 79.25 | 79.20 | 85.2% |
| Monthly, Restic compression off | 42.53 | 42.53 | 86.75 | 86.71 | 88.9% |

| Layout | Median next-day stored increment | Largest next-day increment | Largest increment after a sampling gap | Repository after backups 1, 22 and 43 |
| --- | ---: | ---: | ---: | --- |
| v1 SQLite monolith | 4.12 | 8.44 | 13.10 | 0.04 → 34.77 → 178.35 |
| v2 SQLite monolith | 9.96 | 19.81 | 32.73 | 0.09 → 84.92 → 431.73 |
| Monthly SQLite | 0.41 | 2.74 | 7.95 | 0.09 → 23.82 → 67.16 |
| Quarterly SQLite | 0.48 | 8.15 | 7.98 | 0.09 → 47.20 → 120.05 |
| Annual SQLite | 7.62 | 18.05 | 32.11 | 0.09 → 77.08 → 352.63 |
| Monthly with gzip at seal | 0.44 | 2.86 | 8.00 | 0.09 → 28.84 → 79.25 |
| Monthly, Restic compression off | 0.56 | 3.52 | 10.18 | 0.14 → 30.90 → 86.75 |

The per-cycle CSV preserves byte counts. Its repository increment measures the difference in actual repo file bytes, while the new packed counter excludes snapshot and index overhead outside the Restic-reported backup addition. Revision payload compression inside every SQLite layout remains zlib level 1. Whole-file gzip at seal reduces the final logical input by 8.91 MiB but increases repository storage by 12.09 MiB versus ordinary monthly SQLite. Gzip repackages already stored active-segment bytes into a new representation, so more data enters the repository again. Turning native Restic compression off preserves the deduplication fraction while increasing encrypted monthly storage by 19.59 MiB. [Per-cycle byte measurements](restic-growth-cycles.csv)

## Encrypted recovery and replay

| Layout | Targeted restore + Restic verify, s | Lossless decode, s | Restored scratch, MiB | Full archive audit, s | 430 as-of lookups, s |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1 SQLite monolith | 1.01 | 0.00 | 27.75 | 2.54 | 0.236 |
| v2 SQLite monolith | 0.97 | 0.00 | 42.32 | 13.27 | 1.029 |
| Monthly SQLite | 1.03 | 0.00 | 42.53 | 12.80 | 1.084 |
| Quarterly SQLite | 1.09 | 0.00 | 42.30 | 12.61 | 0.917 |
| Annual SQLite | 1.12 | 0.00 | 42.36 | 12.52 | 0.923 |
| Monthly with gzip at seal | 1.01 | 0.34 | 75.68 | 12.52 | 0.876 |
| Monthly, Restic compression off | 1.09 | 0.00 | 42.53 | 12.54 | 0.956 |

The large stress drill independently restored a single 480.12 MiB archive from a local encrypted repository, verified its manifest, completed a full semantic audit of 29,360 sightings, and reproduced exact replay. The original storage comparison attempt hit a scratch UID error restoring absolute directory ancestry. The final run used the checked System-style scoped restore, recreated the repositories and verified all reported results. [Near-capacity evidence](production.md#near-capacity-encrypted-recovery)

## Long-term preservation and capacity

Use monthly sealed SQLite segments with Restic's default repository v2 compression as the next preservation milestone. Monthly segmentation used **84.4% less encrypted repository storage** than the v2 monolith in this workload while adding about 0.21 MiB to local SQLite size. It retained complete history in each selected snapshot. Quarterly segmentation also reduced repository growth, but its active segment allowed larger repeated rewrites. The annual archive had enough live time to retain much of the monolith's rewrite cost. Gzip at seal trades useful backend deduplication and recovery scratch for smaller local transfer inputs.

Keep this migration single-file. Rotation introduces a new crash boundary between segments, source watermarks across files, and additional responsibility for the manifest, exact recovery selections and retained references. Future segments should preserve one archive UUID and the exact sighting IDs, revision hashes and payloads. Partition by intake and seal time, and let as-of replay compare retrieval time and sighting ID across any segment that can contain the requested capture. A late retrieval, duplicate or reversion can arrive after sealing and still needs correct replay. Use stable names and a durable checksummed segment catalog that preserves all historical paths, format/pin metadata, source retrieval bounds and the active snapshot in every recoverable System checkpoint. Verify every required segment from one retained encrypted snapshot. Rehearse interruption at rollover plus old-snapshot expiry before changing production layout or relying on Restic pruning.

Keep the **512 MiB** production DB-plus-WAL limit during this milestone. Report local remaining runway from measured changes and report encrypted repository headroom separately. Use the PR #33 planning range of roughly 42–235 MiB/year of new archive data until enough synthetic and local production evidence supports a narrower rate. The x86-64 near-capacity semantic audit took about three minutes while SQLite copy and integrity checks took seconds. A larger monolith also repeats more repository chunks every backup, so plentiful NVMe alone gives little reason to raise its production limit. For a later segmented design, retain a tested per-active-segment DB/WAL safety cap and size the aggregate local archive by reserved space for sealed history and simultaneous staged and restored copies. Start the capacity review when projected runway falls below 90 days at the higher observed growth rate or verified cloud headroom narrows. Review actual quota growth, current snapshot retention, ARM64 recovery and scratch headroom before choosing an aggregate policy. Preserving backup frequency and every recoverable historical record remains part of that decision. [Prior capacity benchmark](resources.md) · [ARM64 acceptance](../../deploy/pi/forecast-archive-v2.md#read-only-pi-preflight-and-arm64-acceptance)
