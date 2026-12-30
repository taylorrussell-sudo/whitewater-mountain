# Storage, timing and recovery • synthetic results

**Do not admit the change on local space alone.** Under one snapshot per day and no reclamation the 180-day monthly repositories reached **224 MiB / 1,669 MiB**. Day 120 reached **142 / 1,064 MiB**, much higher than WW-09A's sparse 21 / 143 MiB projection. Different history, seeding and daily chunk churn make that earlier multiplier unsuitable here. Service fit and quota remain blocked. Values below use binary MiB and GiB. Pairs are **normal / stress**.

## Measured daily histories

[Raw checkpoints](season.jsonl) · [Generator](season.py) · [Reproduce](reproduce.md)

Native host here means x86-64 Linux, 4 KiB OS pages, Debian trixie userland on overlay storage. The harness used Python 3.12.14 and SQLite 3.53.1. Pinned CLI processes used Debian Python 3.13.5 and SQLite 3.46.1. Rclone reported v1.60.1-DEV. All archive files retained SQLite 4096-byte pages. No NVMe equivalence assumed.

Each run starts from 214 synthetic legacy sightings per model (~2 MiB). Fixed synthetic period begins November 15 2026 UTC, rolls into 2027. Rounded, changing forecasts with dry bins and an eight-hour HRDPS tail versus changing full precision, wet points and six additional sets/day. Point cadence 3 h and GFS 6 h. Totals 16 / 28 core or 20 / 38 expanded sightings per day. Stress is volume, not a simulated scheduler. Both expanded runs use the same synthetic packets. All layouts use current main transaction code in their corresponding schema, with a daily close and reopen. The [separate transition](transition.json) exercises the historical v1 runtime. Seasons exercise a reference single-file layout in independent scratch only.

Each layout and volume has its own initialized local encrypted Restic 0.18.0 repository v2, native compression, no cache, no expiry. Each day uses a fresh relative System category containing a marker plus absolute randomized snapshot artifacts and stable sealed paths. Every stage was checked before backup. These are **cost samples**. Full encrypted restores with --verify, exact membership/manifest and prefix audits at 30/90/120/180 only in this experiment. Routine commissioning retains full recovery on every successful System cycle. The integrated five-job fixture uses all categories and configuration. Its tiny changes are not a proxy for ordinary household churn.

| Days | v1 DB growth | Single v2 growth | Monthly growth | v1 encrypted | Single encrypted | Monthly encrypted |
|---:|---:|---:|---:|---:|---:|---:|
|30|2.20 / 7.14|3.30 / 22.53|3.31 / 22.58|44.10 / 125.23|67.78 / 287.64|21.85 / 167.66|
|90|6.61 / 21.44|9.91 / 67.61|9.96 / 67.64|219.55 / 829.25|418.31 / 1786.23|105.22 / 781.11|
|120|8.82 / 28.60|13.21 / 90.11|13.26 / 90.20|346.18 / 1326.29|679.46 / 2756.57|142.25 / 1063.61|
|180|13.25 / 42.88|19.82 / 135.21|19.93 / 135.24|641.20 / 2510.14|1341.94 / 4898.53|224.11 / 1668.90|

DB growth excludes starting DB files. Encrypted column sums actual repository file lengths including initial objects and seed. Random keys, chunker parameters, page churn, repeated payloads and metadata vary. Repeated references to identical sealed chunks deduplicate within one repository. Moving the stage does not inherently defeat content deduplication. Active SQLite pages and indexes rewrite older chunks and path changes can prevent metadata reuse. The three layouts are alternative scenarios. Do not add them together. A new production snapshot can share some old objects, but do not count on credit.

| Days | Peak monthly stage | Monthly full bundle | Local archive restore s | Verify s | Full semantic audit s |
|---:|---:|---:|---:|---:|---:|
|30|1.78 / 12.06|5.34 / 24.61|0.88 / 0.67|0.03 / 0.09|6.89 / 26.62|
|90|3.44 / 23.32|11.98 / 69.67|3.16 / 2.51|0.05 / 0.91|31.36 / 71.80|
|120|3.44 / 23.32|15.29 / 92.23|3.13 / 1.31|0.08 / 0.62|20.86 / 77.67|
|180|3.45 / 23.32|21.96 / 137.27|1.66 / 1.76|0.12 / 0.15|27.81 / 46.81|

For monoliths stage and restored payload are both the complete DB plus manifest. At 180 days v1 measured 15.25 / 44.88 MiB (2.94 / 1.09 s local restore) and single v2 21.82 / 137.20 MiB (1.21 / 1.64 s). Detailed controls at every checkpoint are in the raw data. For transfer planning of these controls start with their full bundle sizes divided by effective throughput, plus measured overhead. Never scale cold reads down to the incremental upload.

### Bandwidth and effective cadence

[Cold Rclone local measurements](transfer.jsonl) count all response bytes to a new Restic process, scoped to complete archive recovery from the exact ID. The 180-snapshot copies had 180 distinct path sets apiece. The smaller copy in the data shows index-cost sensitivity. Local elapsed includes repository startup and verified output. It excludes full application audit and unrelated configuration. Actual cloud backend operations, retries, network latency and quota accounting are unknown.

| Days | Rclone response MiB | Local s | Transfer seconds at 0.5 MiB/s | At 5 MiB/s | GiB/30 days daily at that size | GiB/30 days if 48/day |
|---:|---:|---:|---:|---:|---:|---:|
|30|4.10 / 23.48|4.30 / 0.82|8.21 / 46.96|0.82 / 4.70|0.12 / 0.69|5.77 / 33.02|
|90|9.92 / 67.06|3.29 / 2.05|19.83 / 134.11|1.98 / 13.41|0.29 / 1.96|13.94 / 94.30|
|120|12.87 / 88.38|3.25 / 2.17|25.73 / 176.77|2.57 / 17.68|0.38 / 2.59|18.09 / 124.29|
|180|18.78 / 129.87|3.63 / 3.43|37.57 / 259.74|3.76 / 25.97|0.55 / 3.80|26.41 / 182.63|

At 1 MiB/s response MiB equals transfer seconds. Use the operator-reported daily backup for planning. Verify whether that is the archive-bearing System execution, and its actual spacing. The earlier 30-minute timer assumption is a sensitivity test. If more frequent, remeasure repository growth. At 48/day, 47 extra attempts × 180 days × 2–16 KiB metadata alone could add 16.5–132.2 MiB. More changed stages between daily points can cost far more.

Randomized absolute input metadata splits default host/paths retention groups despite stable relative restore paths. The [existing policy fixtures](../forecast-archive-expansion/production-qualification.md#restic-grouping-and-expiry) found no expiry across those groups, mixing categories by host alone and splitting extra tags by host/tags. The two-snapshot absolute control here also expired none in dry-run. Keep actual selectors, order, compression, tags, categories, alerts, lock, cadence and encrypted protection unchanged. Check private exact keep/remove sets and protected receipt survival before approval. No retagging, pruning or assumed freed space.

## Direct migration and operating limits

[Scale samples](history.jsonl) measure just prepare_monthly on standalone synthetic schema-1 sources, including all original rows, final copy, stamp on a different file, parity, audits, probes and empty successor. No external waiting or job. The same source grows to each next checkpoint. The reported stage is retained file lengths before publication, not a transient high-water bound. Copy times reflect variable competing load.

| v1 history | Captures per model | Source MiB | Stage MiB | CPU s | Wall s |
|---|---:|---:|---:|---:|---:|
|Baseline|214 / 214|1.99 / 3.66|4.00 / 7.34|1.07 / 3.31|2.23 / 6.35|
|30 d|240 / 420|2.21 / 7.16|4.46 / 14.35|2.73 / 4.64|7.94 / 8.15|
|90 d|720 / 1260|6.65 / 21.45|13.32 / 42.92|6.15 / 15.44|16.49 / 24.10|
|120 d|960 / 1680|8.85 / 28.64|17.72 / 57.31|9.02 / 19.63|24.62 / 23.15|
|180 d|1440 / 2520|13.27 / 42.92|26.57 / 85.86|13.02 / 28.52|38.33 / 30.60|

* Scale migration harness peak 25,756 KiB. [Process chain](transition.json) and [contention](contention.json) observed 2.88–4.69 s to ready and 1.09–2.59 s to stop for measured clean lifetimes. Largest child writer high-water 28,204 KiB under a 64 MiB address-space cap and 512 MiB file limit. Fork/pre-exec memory can contribute. No cgroup accounting. No real UID separation in this timing.
* Monthly 180 days combined harness wall 784 / 1066 s, parent CPU 133.68 / 397.49 s, child CPU 173.68 / 171.67 s. Peak parent 40,244 / 41,920 KiB and child 84,952 / 75,652 KiB. Mixed generation, backup, restore and audit are separate from the writer service budget. Writer transactions alone 29.87 / 106.77 CPU seconds across 3600 / 6840 records (8.30 / 15.61 ms each). Six rollovers per run took up to 1.054 / 0.983 s. Active DB+WAL peaked at 3.90 / 23.69 MiB, WAL at 0.72 / 1.07 MiB with daily closes. Held readers can force earlier pause.
* Existing job checks a 30 min outer **timeout**. For callout C, wrapper W and other work O require C+O ≤ min(W,1800), including configuration preparation up to 17 s. Staging fits min(90,C/4), snapshot default 60, reserve min(5,C/10) cleanup. At C=300 the monthly stage peak 3.11 s is below 75 s here. A 180-day stress download at 0.5 MiB/s would leave only ~35 s before cleanup for everything else inside the callout. Minimum sustained download rate is measured response bytes divided by remaining time after upload, all fixed work and margin. Reject any nonpositive residual. Check the actual wrapper, next timer and locks. Independent restore default 300 s per restore, verify 120 s outer / 60 s internal, coverage 60 s, audit 600 s / 610 s outer, each probe 15 s, copy 1800 s. Measured x86 monthly checks fit, including maximum 77.67 s audit. Prior [480 MiB](../forecast-archive-expansion/production.md#near-capacity-encrypted-recovery) and [five-year](../forecast-archive-expansion/monthly.md#results) evidence is inherited only. No increased deadlines.

## Headroom decision

1. Measure D = current DB + WAL MiB. Keep **512 MiB active DB plus WAL**, 1 MiB transaction reserve, 130,816 main pages and 256 MiB free floor. Project active peak plus anticipated growth through seal and reserve strictly below cap. No budget increase. Track sealed, staged and retained copies separately. Preserve sealed history. Escalate any interpretation requiring a separate aggregate-limit decision.
2. Migration checks at least **4D+256** free on shared disk or **3D+256** live and **D+256** scratch on separate mounts. At 2 MiB shared that is 264 MiB free while retaining the original. Add interrupted attempts, application staging, inodes, cache, transient journals, configuration and simultaneous household usage. Recheck before each retry.
3. Once installed measure free again **after** preserving original, final v1 and monthly set. For h days reserve G = max(measured adverse growth, legacy plan, 275h/365 MiB). Let H be today's complete monthly history and A the peak active staging requirement with metadata. Reserve G + 2(H+G) + A + 256 beyond installed files for growth, two fresh recoveries and staging. Split over actual volumes with the floor on each. For H=2.1, A=24 and 275 MiB/year, round up to **355 / 490 / 558 / 694 MiB** at 30 / 90 / 120 / 180 days, or 1,112 MiB for one year. Reserve up to 512 plus metadata for a near-limit stage, adding at least 488 MiB to those examples. For a single pre-change free-space decision take the greater of the migration minimum and this operating requirement **plus** the added retained final copy and initial monthly set. Add transient and unrelated peaks in both cases. The writer's 235 MiB/year advisory alone cannot qualify the budget.
4. On the remote side require available quota above existing retained bytes at least the larger of measured site trend and stress projection over the horizon **plus** actual legacy-size adjustment, earlier and additional acceptance jobs, ordinary System and other category growth, operation/maintenance overlap, retry objects and agreed margin. With daily schedule use at least the observed **168 / 782 / 1,064 / 1,669 MiB** archive scenarios before additions. A simple 180-day-rate extrapolation is ~3.31 GiB/year stress. Treat it as sensitivity only. Reprice with the actual cadence and retained history. No site minimum can be certified from local free space or these fixtures. Any unknown, <90 days of projected runway, unprotected required ID or failed full recovery blocks progression.
