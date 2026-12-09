# Monthly SQLite architecture and qualification

## Decision

Use monthly SQLite with Restic repository-v2 native compression. PR #34 saw 67.16 MiB of actual encrypted repository bytes for 42.53 MiB of complete monthly history, compared with 431.73 MiB for the monolithic v2 layout under the same backup sampling. The monthly layout reduced encrypted storage by 84.4%. The existing controlled comparisons favored ordinary SQLite over quarterly and annual archives and over wrapping the sealed files in gzip. [Controlled comparison and per-cycle data](backup-storage.md)

Use direct copy-only v1 migration plus one sealed legacy segment. Reuse SQLite’s online snapshot, archive UUID, exact revision payloads and source/replay indexes. A single catalog rename commits the monthly rollover. Backups stage only the catalog, manifest and active SQLite copy. They send immutable files as ordinary Restic path inputs and every selected snapshot retains their references. Seal hashes and exact recovered bytes can be compared at routine backups even when sealed files have appeared in other snapshots. Restic may have to reread stable files when the randomized staging path changes, and routine restore still pays the full download cost.

A faster verifier could bind prior verified bytes to immutable Restic tree nodes and compare content IDs, but that alone leaves missing or corrupted packs undetected. Pack existence alone also omits authenticated data verification. This candidate keeps complete exact-snapshot restore and content verification for every accepted archive backup. Reusing historical SQLite semantic evidence on a matching exact SHA-256 avoids decoding every sealed revision on every routine backup. All stage and disaster-recovery audits still verify full SQLite and revision semantics, including cross-segment historical prefix digests. [Operator procedure](../../deploy/pi/forecast-archive-monthly.md)

## Capacity policy

Keep the tested 512 MiB active DB-plus-WAL cap, transaction WAL reserve and 256 MiB free-space floor. Aggregate history is monitored separately. The writer logs and exposes an advisory when active headroom drops below 10%, or free space above the planning reserve is insufficient for 90 days of growth at 235 MiB/year including the associated recovery reserve. The conservative same-volume planning reserve is twice total archive bytes plus the free-space floor. Ordinary staging consumes just one active snapshot, catalog and manifest. A complete selective restore consumes roughly one full archive. Keep room for a second verified reconstruction and measure Restic cache and configuration scratch separately. On distinct mounts, budget against each path. At migration, keep the original, retained final checkpoint, candidate, staging and restore allowances required by PR #34’s preflight. There is no automatic expiry of forecast history.

| Horizon | Local history growth at 42–235 MiB/year | Encrypted growth scenario at 1.58× local | Same-volume recovery reserve, before installed-history allowance |
| --- | ---: | ---: | ---: |
| 1 year | 42–235 MiB | 66–371 MiB | 340–726 MiB |
| 3 years | 126–705 MiB | 199–1,114 MiB | 508–1,666 MiB |
| 5 years | 210–1,175 MiB | 332–1,857 MiB | 676–2,606 MiB |

The 1.58× multiplier comes from the measured monthly layout with all 43 comparison snapshots retained. It is a planning scenario, not a bound on private quota or a claim about its policy. Add existing history, retained pre-cutover snapshots and other backup categories. Record the actual current growth, quota and cadence before deployment and alert when the high projection would exhaust usable headroom within 90 days. Use actual upload and recovery throughput, including Restic and remote overhead, to estimate time. A 1,175 MiB logical restore at a measured effective output rate of 5 MiB/s would need about four minutes of data movement alone. Time the exact verified restore and audit and compare against the existing job limits instead of estimating from SQLite copy speed. [Prior resource range](resources.md) · [Near-limit copy and audit](production.md#near-capacity-encrypted-recovery)

## Isolated retention and recovery

The synthetic policy keeps selected February and April rollover points and end-of-year checkpoints at one, three and five years. It explicitly forgets the other sampled snapshots and prunes the repository. The sample includes daily checkpoints spanning three consecutive UTC monthly boundaries. This policy is a test assumption. Confirm the production policy during Pi preflight, including grouping selectors, timers and protected acceptance snapshots.

Run the development drill using an explicitly located local Restic executable. It creates a disposable encrypted local repository, keeps native compression, uses the real catalog and sealing code, interrupts one backup process, and compares exact replay to a monolithic SQLite oracle. It checks all retained data packs and independently restores and audits the five selected checkpoints after pruning. Development fault tests also exercise a missing catalog, missing and corrupted sealed and active segments, internally inconsistent catalog state and interruption on both sides of publication. The staged-acceptance fixture exercises the exact recovery gate using the existing four-category script shape.

```sh
python -B -m analysis.archive_expansion.monthly_qualification --restic /path/to/restic
```

Per-cycle output distinguishes logical SQLite bytes, temporary stage bytes, actual encrypted repository file bytes and Restic-reported newly packed/plain bytes. Newly packed bytes indicate archive additions in this local experiment. Network transfer and Google Drive quota accounting need separate private measurements. Post-prune restore timing includes selective encrypted restore and the manifest and SQLite checks. Full semantic audit and replay are timed separately.
