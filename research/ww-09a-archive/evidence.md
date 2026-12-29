# WW-09A · Offline qualification evidence

[Decision](README.md) · [Fields](fields.md) · [Release gates](gates.md) · [Recorded results](results.json)

## Reproduce

From the repository root on Linux, with Python 3.12, current America/Vancouver rules, Git history including the three pins, writable private temporary space and Unix sockets. Standard library only. No input paths, provider probes, live services, account or credentials required. The first command prints aggregates. Simulation dates are fixed. All DBs, sockets and Git-object copies are disposable synthetic scratch. The existing regressions use fixtures and loopback. Use a non-root environment without Restic for the same skips. Do not enable environment-specific recovery drills in this review.

```sh
PYTHONPATH=. python3 -B research/ww-09a-archive/qualify.py
PYTHONPATH=. python3 -B -m unittest discover -s research/ww-09a-archive -v
python3 -B -m unittest mountain_service.tests.test_forecast_archive \
  mountain_service.tests.test_archive_v2 mountain_service.tests.test_archive_acceptance \
  mountain_service.tests.test_archive_monthly mountain_service.tests.test_archive_system \
  analysis.snowstudy.test_study analysis.test_atmosphere analysis.test_snowfall_attribution
```

- [Experiment](qualify.py) completed on x86-64 Linux, 4,096 B OS pages, Python 3.12.14, SQLite 3.53.1. Verify `history_equal` in both runs, bounds, counts and prefix assertions. Timing, queue capacity, RSS, compression and page allocation can vary. A generated UUID and wall-clock manifest stay in scratch.
- [New tests](test_qualification.py) passed 7/7. They include three actual local code pins, a writer disappearing during a mocked fetch, payload and decompression limits, coverage/mass counterexamples and local copies of stages 0–3 with anti-fallback, clock, prefix and damaged-seal checks. An initial syntax error in the new pin test was fixed before rerunning. No unresolved test failure.
- Existing regressions ran 86, passed 84, skipped 2 (isolated Restic and privileged cross-UID Restic). Expected fault logs include unavailable, 400, paused, locked and invalid-envelope cases. The tests include process interruption, held readers, rollover publication on both sides, restart, replay, backup staging and timeouts. No UI changes or browser qualification. No real encryption, backend, root, power or ARM64 test in this run.

## Acquisition budget

The [pinned scorer review](../forecast-archive-expansion/resources.md) uses per-location weight `max(1, V/10, V/10 × days/14)` with V accounting for models/members. Each request here has one model and member, ≤14 days. No authoritative billing counter. Three, five, seven and nine fields all cost 2 units per two-point call. The unchanged GFS call costs 3.4.

| Daily planning case | IFS HTTP | HRDPS HTTP | GFS HTTP | HTTP total | Weighted total | Weighted for 31 days |
|---|---:|---:|---:|---:|---:|---:|
| 3 h points, 6 h GFS | 8 | 8 | 4 | 20 | 45.6 | 1,413.6 |
| Add 6 fully eligible batches | 14 | 14 | 10 | 38 | 90 | 2,790 |

One concurrent due set is 3 transactions, 7.4 units. GFS archival adds zero HTTP. These are volume scenarios, not ceilings on attempts. A manual success moves due times. Count retries, failures, other workloads and shared egress against the [recorded limits](fields.md) below 600/min, 5,000/h, 10,000/day, 300,000/month. Preserve single-flight, 60 s manual cooldown, persisted six early batches per UTC day, due checks, 8 s timeout, 15 s body deadline and 1 MiB body cap. Respect 401/403 stop, 429 and applicable 503 Retry-After waits (at least 300 s), exponential transient backoff capped at source interval, no redirects or forced retry.

### Synthetic sizes in bytes

Each cell is **normal / stress maximum**, excluding HTTP headers, TLS and extraneous upstream metadata. JSON is the decoded handoff. The last column includes framing. Core is uncompressed v1. Seven fields and GFS use the real contract 2 encoder. Five and nine are hypothetical size comparisons using comparable metadata and compression. Both fail the actual writer validator, as expected.

| Model, variables | Body | JSON | Datagram |
|---|---:|---:|---:|
| IFS 3 | 8,808 / 23,549 | 9,707 / 24,448 | 9,707 / 24,448 |
| IFS 5 with waters | 11,732 / 36,583 | 13,105 / 37,956 | 3,885 / 18,973 |
| **IFS 7** | 14,836 / 49,731 | 16,401 / 51,296 | 4,803 / 25,671 |
| IFS 9 with RH and direction | 18,655 / 62,422 | 20,452 / 64,219 | 6,758 / 32,489 |
| HRDPS 3 | 2,893 / 7,044 | 3,869 / 8,020 | 3,869 / 8,020 |
| HRDPS 5 | 3,897 / 10,885 | 5,347 / 12,335 | 1,712 / 6,091 |
| **HRDPS 7** | 4,924 / 14,724 | 6,566 / 16,366 | 1,998 / 8,098 |
| HRDPS 9 | 6,148 / 18,448 | 8,022 / 20,322 | 2,557 / 10,222 |
| **GFS 34** | 18,819 / 48,648 | 20,737 / 50,566 | 8,395 / 25,127 |

Mean daily synthetic body KiB including GFS for 3/5/7/9 fields were 164.40/195.09/227.23/266.53 normal and 889.64/1,119.69/1,351.50/1,575.71 stress. Seven fields add 62.83 KiB/day nominal over three. Peak supported expanded handoff used 39.2% of 65,536 B and decoded JSON 39.1% of 131,072 B. A larger real reply can still fail. Keep one bounded packet, reject truncation, trailing compressed data and overflow. Never split or silently trim.

## Coverage and interruption

[Study selector](../../analysis/snowstudy/match.py) on synthetic HRDPS Lodge captures for the Jan 20, 2027 opening. Each axis starts at retrieval hour R. Test ages 1…6 whole hours at cutoff C with ingestion 100 µs after retrieval, no interior holes and numeric zero throughout the supported prefix. For N numeric endpoints, last is R + (N−1) hours. Each cell counts complete overnight snow and both waters out of six hypothetical ages, **not an empirical probability**.

| N of 48 | Each lead 3, 6, 12, 17 and 24 h | Lead 36 | Lead 48 | Lead 72 |
|---:|---:|---:|---:|---:|
| 36 | 6 | 0 | 0 | 0 |
| 40 | 6 | 3 | 0 | 0 |
| 45 | 6 | 6 | 0 | 0 |
| 48 | 6 | 6 | 0 | 0 |

A complete 170-slot IFS axis covers all six ages even at 72 h by the same inequality. Actual axes can start ±1 h. Score actual timestamps. One missing solid bin at 08:00 in the 24-hour-lead case still leaves 23/24 common near hours, 39 numeric solids and a passing point gate. Raw 17 h snow remains usable, water does not. Another test retained synthetic positive solid with zero total. Numeric coverage passed, study validation rejected it. Report both gate and complete-window denominators.

- **Socket.** Offered 128 stress GFS datagrams of 24,988 B to one undrained local Unix socket, requested 256 KiB sender buffer. 117 refused, 11 admitted then lost on close, zero committed. Separately removed the socket during an expanded synthetic fetch. One cache success, one incompatible-writer drop, zero archive offers. Neither queue admission nor a healthy dashboard proves capture.
- **WAL.** One pinned reader allowed 25 stress writes, then the next was refused with `wal_reader_held` at 1,091,832 B WAL. Release plus the following independent 6 h due frame left 26 commits and one 12 h gap. The missed frame stayed absent. Real stop, reboot or crash may also lose unreported counters.
- **Exposure estimate.** For periodic ideal checks a pause lasting d positive hours can intersect up to `2 × ceil(d/3) + ceil(d/6)` scheduled opportunities with GFS, plus manual/retry exposure. Even a short stop can miss both point models. Archive cadence flags only at ≥2 nominal periods and can miss short holes. Between successful full backups a host loss can also lose all newer commits. No bounded loss window during an outage.

## Storage and recovery

Two seed v1 sightings, then Nov 15 through Dec 15 UTC inclusive, one rollover. Same packets submitted to both v2 layouts. The v1 control receives only the same underlying core projections. Normal uses rounded varying points, zero/wet bins, 40 HRDPS slots and existing GFS fixtures with missing samples. Stress uses changing full precision, wet points, complete point tails and six extra sets per day by count. Synthetic solid water is generated before depth. This stresses bytes, without simulating weather skill or precise scheduler timing.

| New local measurement, normal / stress | v1 control | Single v2 | Monthly v2 |
|---|---:|---:|---:|
| New sightings | 496 / 868 | 620 / 1,178 | 620 / 1,178 |
| DB growth excluding initial files, MiB | 2.27 / 7.38 | 3.41 / 23.29 | 3.43 / 23.32 |
| Peak active DB + WAL, MiB | 3.06 / 7.97 | 4.19 / 23.76 | 2.46 / 12.54 |
| Peak WAL, MiB | 1.04 / 1.05 | 1.03 / 1.05 | 1.04 / 1.08 |
| Stage / full bundle in stress, MiB | 7.41 / 7.41 | 23.32 / 23.32 | 11.30 / 23.38 |
| Mean record CPU, ms | 0.82 / 1.74 | 2.97 / 7.00 | 3.07 / 7.14 |
| Snapshot + stage checks, s | 0.060 / 0.073 | 0.059 / 0.319 | 0.035 / 0.129 |
| Local copy + manifest verify, s | 0.026 / 0.021 | 0.030 / 0.157 | 0.057 / 0.061 |
| Full audit + replay, s | 0.35 / 0.64 | 1.53 / 4.94 | 1.25 / 5.51 |

Monthly rollover took 0.037 / 0.063 s. The first segment was just 16 days. Do not use that peak as a 31-day bound. Both full v2 audits matched including UUID, prefix, stored revision digest, sighting order, gap values and clocks. Each restored v2 copy matched 12 source/cutoff probes, v1 matched eight. Copies used closed writers. Aggregate experiment peak RSS 27.5 MiB includes generator, tests and multiple connections. No Pi or independent backup RSS measurement.

### Encrypted costs are projections anchored in earlier measurements

The [prior local encrypted comparison](../forecast-archive-expansion/backup-storage.md) measured repository file lengths with Restic 0.18.0, v2 native compression and 43 retained sample snapshots. Recomputed final encrypted/logical input ratios from [its CSV](../forecast-archive-expansion/restic-growth-cycles.csv). Extrapolate 31-day DB growth linearly, then apply those sparse ratios. Ratios vary with chunk turnover, precision, total history, staging and retention. They are sensitivity cases, unsuitable for quota approval. All figures below exclude installed history, other categories and service overhead.

| Projection, normal / stress | v1 | Single v2 | Monthly v2 |
|---|---:|---:|---:|
| Annual DB MiB | 26.72 / 86.88 | 40.20 / 274.26 | 40.38 / 274.62 |
| 120-day DB MiB | 8.79 / 28.56 | 13.22 / 90.17 | 13.28 / 90.29 |
| Prior ratio | 6.43× | 10.20× | 1.58× |
| 120-day encrypted MiB | 56.49 / 183.53 | 134.86 / 919.87 | 20.97 / 142.59 |
| One complete download MiB at day 120 | 7.47 / 27.13 | 11.24 / 85.66 | 11.29 / 85.78 |
| 30 days at that size, GiB | 10.51 / 38.15 | 15.80 / 120.46 | 15.87 / 120.62 |

Download proxy = 85% / 95% of logical history from [prior qualification](../forecast-archive-expansion/production-qualification.md), 48 successful jobs/day assumed. Deduplicated uploads do not remove the need to read complete history. At day 120 the **monthly layout** requires 22.58 / 171.55 s at 0.5 MiB/s, 11.29 / 85.78 s at 1 MiB/s or 2.26 / 17.16 s at 5 MiB/s for transfer alone. Add legacy, pack amplification, metadata and actual non-transfer time. At five years the stress proxy is 1,304 MiB per restore, 261 s even at 5 MiB/s. A 300 s example callout has little margin. The independent audit also grows.

**Cadence sensitivity.** Without expiry, even 2–16 KiB of new metadata per attempt implies 11.25–90 MiB over 120 days. A deliberately adverse four 30-day month scenario that repacks the whole active file at each changed set gives ~1.37 / 18.18 GiB of upload, using `4 × sum(1…30) × daily DB growth × (8 or 14) × (0.85 or 0.95)` MiB. Actual timestamps may split sets. This is a separate sensitivity test, neither a measured forecast nor an upper bound. Require observed per-job backend bytes and kept-object growth.

**Prior actual evidence only.** [Near 480 MiB](../forecast-archive-expansion/production.md) the earlier x86 single-file test measured 447.18 MiB encrypted, 10.34 s staging, 10.89 s backup, 6.25 s local encrypted restore, 6.41 s archive checks, 181.94 s semantic audit. The [monthly five-year test](../forecast-archive-expansion/monthly.md) recovered 206.49 MiB of synthetic SQLite history, with 2.69 s restore/check and 50.25 s audit/replay. No production timing, current Restic run or change to retention here.
