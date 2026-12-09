# Monthly SQLite architecture and qualification

## Decision

The final sprint separately verified policy grouping, authenticated recovery and commissioning budgets. [Final qualification](production-qualification.md)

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

### Results

The x86-64 Cloud run used Python 3.12.14, SQLite 3.53.1 and Restic 0.18.0. The fixture generated changing three-hour point and six-hour GFS captures over the full five years. It also injected delayed IFS records across month boundaries and included a small v1 checkpoint. Most synthetic rows used the production canonical encoder with direct SQLite inserts for efficient fixture generation. The delayed rows used the production write path. Full restored-history validation used the production audit on all rows. The 24 successful backups sampled early rollover windows and one-, three- and five-year milestones.

| History | Sightings | Logical SQLite | Encrypted repo before expiry | Latest newly packed data | Temporary stage | Stage and local backup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 year | 7,316 | 41.32 MiB | 51.36 MiB | 24.34 MiB | 3.52 MiB | 1.83 s |
| 3 years | 21,936 | 123.97 MiB | 116.46 MiB | 65.09 MiB | 3.56 MiB | 2.15 s |
| 5 years | 36,536 | 206.49 MiB | 181.45 MiB | 64.98 MiB | 3.59 MiB | 2.64 s |

Restic expired 19 snapshots, including snapshots from before rollover, and retained five. Repository objects occupied **190,262,660 bytes** before expiration, **190,253,402 bytes** after `forget`, and **174,648,438 bytes** after `prune`. The repository check read and authenticated all retained data packs. One timed-out backup published no snapshot. The five retained IDs each independently restored their complete inventory and reproduced their recorded as-of results. The latest checkpoint contained 36,536 sightings after prune.

| Restored checkpoint | Restore scratch | Restore and manifest checks | Full audit and replay | Replay probes matched |
| --- | ---: | ---: | ---: | ---: |
| February 2026 | 3.84 MiB | 0.69 s | 1.08 s | 104 |
| April 2026 | 10.53 MiB | 0.72 s | 2.69 s | 143 |
| 1 year | 41.34 MiB | 0.82 s | 10.09 s | 125 |
| 3 years | 124.03 MiB | 1.28 s | 33.35 s | 121 |
| 5 years | 206.58 MiB | 1.78 s | 50.25 s | 122 |

At each horizon, all 374 individual fully decoded replay responses matched a monolithic SQLite oracle. The one-, three- and five-year batches took 0.96 s, 1.05 s and 1.51 s respectively (about 2.6, 2.8 and 4.0 ms per query). With one catalog reader reused, the indexed row-selection portion took 0.031 s, 0.031 s and 0.055 s respectively. The batched figures omit forecast JSON decoding and CLI process launch. The measurements are local and include neither the production backend network path nor the four System categories' unrelated data. Run the ARM64 audit outside the writer service cgroup and measure process RSS, file descriptors and SQLite temp-file use independently at the three- and five-year horizons. [Per-cycle byte counts and timings](monthly-qualification.json)
