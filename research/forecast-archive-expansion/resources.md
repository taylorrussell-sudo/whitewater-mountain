# Resource and retention qualification

## Provider cost and response bounds

No forecast endpoint was queried for this sprint. The evidence combines fixed request shapes from the pinned collector, source/code documentation and bounded numerical evidence already documented in PR #32. Open-Meteo counts weighted use across the requested locations. The pinned scorer sums `max(1, variables/10, variables/10 × days/14)` per location. The controller multiplies variable count by requested model/member count. The live service may account for requests differently from this source revision. Recheck both the terms and the effective accounting before requesting additional fields. [Pricing and API-call definition](https://open-meteo.com/en/pricing) · [Pinned weight implementation](https://github.com/open-meteo/open-meteo/blob/f562334e28342a9e923c1b619b274c24bede1cf6/Sources/App/Helper/Writer/ForecastApiResult.swift#L242-L261) · [Variable count](https://github.com/open-meteo/open-meteo/blob/f562334e28342a9e923c1b619b274c24bede1cf6/Sources/App/Controllers/ForecastapiController.swift#L301-L310)

| Existing URL shape | Proposed shape | Weight per successful request in pinned scorer | Nominal HTTP/day | Nominal weighted/day |
| --- | --- | ---: | ---: | ---: |
| IFS, 170 h, two sites, three variables, one model | Seven variables | 2 → 2 | 8 | 16 |
| HRDPS, 48 h, two sites, three variables, one model | Seven variables | 2 → 2 | 8 | 16 |
| GFS, 72 h, one grid column, 34 variables, one model | Identical URL and reply reuse | 3.4 → 3.4 | 4 | 13.6 |
| Total | All three enabled | | 20 | 45.6 |

Six fully eligible extra manual batches give an upper planning scenario of 38 HTTP and 90 weighted calls/day including the nominal schedule. Collection timing can shift following a manual success. The table excludes failed requests, automatic retries and other consumers at the same address. Keep provider 429/cooldown/stop rules and manual checks. The existing GFS request is already weighted more than one call. Adding locations, members, hours or fields beyond the scoring thresholds could increase weight without adding any HTTP transactions. No production expansion is enabled.

The largest synthetic provider-shaped bodies below include maximum requested hours and high precision across the accepted ranges. They are measurements of the projected request shape encoded as JSON. An upstream server can send larger metadata, numbers or whitespace. The hard existing response body limit remains 1 MiB with 8 s connection timeout and 15 s streaming deadline. Each successful source publishes one datagram. The hard compressed cap is 64 KiB and the decode cap is 128 KiB. Reject an over-cap response at the applicable boundary, report the affected source/type, and keep the collector operational. The stress maxima have room under both bounds. A field/payload change must rerun the envelope tests.

## Benchmark and checks

Run from the repository root on Linux with Python 3.10+ and a private temp filesystem. Use Restic 0.18.0 for the encrypted fixture. These commands create synthetic disposable state only.

```bash
RESTIC_PATH=/path/to/restic python -B -m unittest analysis.archive_expansion.test_expansion -v
python -B -m analysis.archive_expansion.benchmark
python -B -m analysis.archive_expansion.benchmark --stress
python -B -m analysis.archive_expansion.benchmark --manual 6
python -B -m analysis.archive_expansion.benchmark --stress --manual 6 --near-mib 480
```

The benchmark uses 14 simulated days by default. It creates overlapping lead times, changing editions, diurnal warming, vertical lapse rates and terrain boundaries, variable winds and precipitation, irregular missing cells and representative HRDPS tail nulls. The stress case retains full float precision, wet/dry values and nearly full lead coverage. The near-capacity option keeps adding those structured, distinct revisions to a private DB until the main file reaches 480 MiB. The manual scenarios increase the number of revisions per planning day. They leave the forecast axis anchored to a legal retrieval and retain nominal timestamp increments within each source. These measurements are capacity bounds for the modeled workload. They are not compression guarantees or a provider climatology. All payloads went through the archive encoders and v2 write transaction. The bulk workload advances the clock synthetically. The burst test deliberately fills an undrained real Unix datagram queue and then drains it.

Cloud Linux x86-64, 4 KiB OS/SQLite pages, Python 3.12.14. The shorter runs include two legacy seed sightings and one synthetic 128-offer burst. Envelope sizes are in bytes, including framing. The stress profile used in the burst can also increase the representative run's maximum **stored** revision size.

| Source | Provider-shaped JSON max, rep / stress | Decoded envelope max, rep / stress | Datagram max, rep / stress | Stress compressed revision mean / max | Mean collector / writer CPU per stress capture |
| --- | ---: | ---: | ---: | ---: | ---: |
| IFS 170 h | 14,934 / 41,198 | 16,499 / 42,763 | 4,976 / 20,488 | 20,149 / 20,449 B | 2.20 / 5.29 ms |
| HRDPS 48 h | 4,889 / 12,421 | 6,531 / 14,063 | 2,158 / 6,675 | 6,425 / 6,640 B | 0.83 / 2.00 ms |
| GFS 72 h | 18,808 / 48,618 | 20,726 / 50,536 | 8,395 / 25,124 | 24,955 / 25,090 B | 2.70 / 6.54 ms |

| Workload | Sealed DB | Peak WAL | Pipeline captures/s | Peak RSS | SQLite snapshot / local selective-copy verification | Projected future DB growth, 1 / 3 / 5 years |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Representative, scheduled | 1.63 MiB | 1.05 MiB | 132 | 20.6 MiB | 0.021 / 0.005 s | 41.6 / 124.7 / 207.8 MiB |
| Stress, scheduled | 4.61 MiB | 1.05 MiB | 97 | 21.2 MiB | 0.026 / 0.011 s | 119.3 / 357.8 / 596.3 MiB |
| Representative, six manual batches | 3.17 MiB | 1.04 MiB | 173 | 21.2 MiB | 0.016 / 0.012 s | 81.9 / 245.6 / 409.4 MiB |
| Stress, six manual batches, near cap | 480.59 MiB | 1.08 MiB | 93 | 20.9 MiB | 3.865 / 1.603 s | 235.4 / 706.3 / 1,177.2 MiB |

The near-capacity run took 304 s to admit 28,310 captures, representing 745 days by count. It used **961.19 MiB** for two simultaneous standalone DB copies, apart from the active DB/WAL and free-space floor. The biggest datagram in this run was **25,182 B** (38% of 64 KiB) with **50,689 B** of decoded JSON (39% of 128 KiB). Timing covers the online copy, SQLite integrity, checksum and watermarks, and a local restored-copy verification. A separate semantic audit of every sighting and a real encrypted System transfer are outside these near-capacity timings.

Sealed DB size includes indexes, page overhead and repeated sightings. Projections subtract the initial seed and annualize measured growth. Add the existing archive DB size to obtain a total and budget WAL separately. The short burst produced 8 admissions and 120 counted queue-full drops in each run, with 8 commits, no writer drops, 0.5–1.5 ms to offer and 44–62 ms to drain. Normal forecast cadences present much smaller bursts. This synthetic sender uses the OS default send buffer. The existing v1 sender requests 256 KiB and queue capacity may differ on the Pi. Monitor the effective queue, journal counters and per-source watermarks side by side.

The Pi unit sets MemoryHigh/Max 32/64 MiB, TasksMax 4, CPUWeight 10, CPUQuota 20%, LimitFSIZE 512 MiB and a 10 s stop bound. Pipeline RSS here includes fixture generation, compression, reader and backup work in one process. The SQLite writer alone is only part of that workload. Stress CPU and projected trivial scheduled processing support an isolated Pi trial. Confirm actual cgroup RSS, CPU/latency, queue headroom, graceful stop, reader-held WAL and recovery time on ARM64 and the Pi's 16 KiB OS-page build. This benchmark does not model storage contention, Restic upload, Rclone throughput, the System stage deadline or the existing outer System job timeout. The encrypted fixture uses a small local repository.

## Capacity and retention decision

Keep the 512 MiB combined budget, 1 MiB reservation and 256 MiB free-space safeguard. A benchmark can pass wire and CPU checks while failing capacity. Five years at high precision exceeds 512 MiB before adding existing data. At representative precision, scheduled operation reaches about 208 MiB of growth in five years and steady manual use raises that to about 409 MiB. Offer an initial target of **at least one year of measured runway**, including existing history and backup working space, with a capacity review at the end of the first 30 days and quarterly thereafter. Approve a five-year target only when measured precision, revision rates and available storage support it or a separate preservation design passes recovery review.

- Compute runway from the existing DB/WAL, peak and 30-/90-day growth, per-source revision/sighting ratios, and backup/scratch headroom. Use the greater of measured peak trend and the relevant stress planning trend during early qualification. Set an early operator alert at **70%** of combined budget or below 12 months of projected runway. Escalate at **80%** or below six months and stage a reviewed decision before capacity is exhausted. Keep alerts out of this offline PR.
- At **85%** or a failed free-space or backup gate, hold expanded fields/sources first under a separately approved runtime switch, while measured runway permits the original v1 point capture cadence. Factor in existing growth even after expansion is held. Beyond the admission limit the writer pauses, and the potential loss interval must stay visible. No automatic expiry, truncation or destructive pruning. Preserve every existing revision and sighting.
- For a durable multi-year plan, review sealed, immutable verified segments in a separate milestone. Define how to keep exact chronological replay across segment boundaries, exact snapshot selection and recoverability for every retained segment with the existing encrypted System safeguards, including a documented retention hold. Keep segments until that design is independently recovery-verified. Do not delete history from the active archive solely because a backup includes it. The prototype does not implement rotation.
- Budget one full-size standalone staging copy and one selective restore copy in addition to the live DB/WAL and required free-space floor. On a shared filesystem budget both copies simultaneously. During cutover also budget the retained standalone v1 predecessor and staged v2 working file. Confirm inode and job-duration limits separately. Retain the current backup schedule and pruning policy. Missing or stale verified receipts fail an activation milestone.
