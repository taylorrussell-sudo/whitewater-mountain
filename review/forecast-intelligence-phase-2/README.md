# Forecast Intelligence Phase 2 archive

The archive records the successful, validated Open-Meteo responses for ECMWF IFS HRES and Canadian HRDPS Continental at the existing Lodge and Nelson points. The dashboard keeps its original SQLite cache, request cadence, provider controls, API and state retention. The collector offers a copy of the normalized response only after its successful cache transaction. Existing forecasts, observations and manual refresh continue to use the cache.

## Identity and provenance

The separate SQLite database has application ID `0x574D4641` (WMFA), schema version 1 and a randomly generated per-database UUID. Schema validation checks the expected DDL and UUID. There are three tables.

| Table | Contents |
| --- | --- |
| `archive_identity` | Stable UUID. Online snapshots and restored databases preserve it. |
| `revision` | SHA-256 of canonical normalized JSON as the primary key, plus the same JSON compressed with zlib level 1. Identity covers source key, exact existing request URL, model, provenance and the entire pair of point series. Byte-identical normalized responses share a revision. |
| `sighting` | One row per successful archived capture, with source, revision FK, retrieval and ingestion UTC epoch microseconds, and any preceding cadence gap. The replay index orders each source by retrieval time and then capture row ID. |

Revision contract 1 includes the provider, original model operator in the credit, model ID and resolution, product documentation, licence link, live collection path, exact fixed request URL, requested and returned coordinates and elevation in metres, requested elevation adjustment, and each point’s own UTC valid axis. The model initialization field is explicitly null. The live endpoint gives no authoritative model initialization or upstream publication clock. The request has no credentials. The archive discards raw payloads, unrecognized fields and volatile generation duration. A future credential-bearing request requires a redacted request identity before it can be admitted.

Temperature at 2 m (°C) and wind speed at 10 m (km/h) are instantaneous values at each Unix-second valid time. Snowfall (cm) uses accumulation over the preceding hour, ending at the stated time. The JSON interval offsets in seconds are relative to each valid time. A zero is a measured model output distinct from null. An omitted provider column normalizes to a null column. Missing hours and null tails stay missing. The two point series are preserved as returned. Returned elevation reflects provider adjustment; treat these as point forecasts with terrain limitations. [Phase 1 source evidence](../../research/forecast-intelligence-phase-1/forecasts.md)

## Local operation and replay

The sidecar is optional. Ingestion requires both the writer and an explicit absolute `MOUNTAIN_FORECAST_ARCHIVE_SOCKET` setting in the dashboard service, plus existing source opt-ins. There is no archive listener exposed to the network or API. An owner-only Unix datagram socket lets one non-blocking send offer a normalized envelope of at most 64 KiB. The kernel bounds queued datagrams and send-buffer memory, with a requested sender buffer of 256 KiB and the kernel’s normal accounting multiplier. Verify actual queue limits on the Pi. Unlike a durable spool, any pending capture may be lost during process or host interruption. Unavailable writer, full queue and malformed or oversized data use journal drop summaries, grouped by source and reason, at most once a minute from the collector. Drops pending in this process’s counters can be lost on exit. The writer reports its own drop reasons since its process started. It never delays the next provider request to recover a dropped capture.

As the archive owner, run the commands below from the reviewed runtime. Use owner-only scratch for any output containing data.

```sh
python3 -B -m mountain_service.forecast_archive status "$ARCHIVE_DB"
python3 -B -m mountain_service.forecast_archive as-of "$ARCHIVE_DB" ifs "$CUTOFF_UTC_MICROSECONDS"
```

Status includes archive-only health, source capture counts and watermarks, last successful ingestion time, writer drop totals, file bytes and disk free bytes. The minute heartbeat includes a stale indicator and exits nonzero when missing, stale or the writer reports a fault. Inspect the writer and dashboard journals for the corresponding fixed failure codes. A cadence gap is flagged after two nominal three-hour intervals between consecutive archived captures or since the last capture. It signals missing coverage without inferring whether upstream failed, the source was disabled or an archive handoff was lost. The exact number of missed responses during a process outage is unknown. Cumulative committed captures and interval gaps are reconstructed from SQLite at writer start. Check `backup-status.json` separately for the last verified System snapshot and archive watermark.

Replay uses retrieval time, recorded after decoding the successful provider response, and selects only sightings retrieved by the cutoff. It returns the entire latest response for that model, even if a requested forecast hour is unavailable. It does not borrow values from any other revision or model. When an older content revision is served again, its later sighting takes precedence. Ingestion time records when the writer handled the transaction. A sighting may become queryable after its retrieval cut, which represents what the collector had retrieved at the cut. Equal retrieval timestamps are ordered by capture ID. Keep the host clock synchronized and record any clock incidents before interpreting replay. This is prospective evidence of delivery to the collector. No lead-time or initialization claim is possible from these responses.

## Resource limits and trade-offs

WAL mode uses a single writer lock, short transactions, full synchronous commits and a 250 ms SQLite busy timeout. The writer attempts WAL truncation at roughly 1 MiB and checks database-plus-WAL size before each write. SQLite's main-file page limit plus a 1 MiB transaction reserve make ingestion pause below the provisional 512 MiB combined budget. The reserve assumes one bounded revision and sighting transaction at a time. Stop the writer before any external maintenance that can allocate pages. Long readers can pin the WAL and temporarily prevent writes below the configured main-file limit. The writer pauses before it consumes the last 256 MiB of free disk, with additional transaction headroom. Use shared filesystem monitoring for concurrent usage and inodes. Backup staging and restore have separate headroom checks. History is never automatically deleted.

Separate processes and limits keep SQLite work, corruption, archive file-size signals and backup off the dashboard path. The cost is a lossy in-memory boundary, two process health signals and separate lifecycle coordination. v1 stores a compressed whole response for each distinct revision. It optimizes storage and snapshot/replay by response while requiring JSON decoding for per-variable analysis. Model weighting, historical imports, other sources, full historical data retention policy and coverage repair are outside this release. Review storage after the first approved pilot week and month. [Resource measurements and verification](verification.md) · [Pi installation and recovery procedure](../../deploy/pi/forecast-archive.md)
