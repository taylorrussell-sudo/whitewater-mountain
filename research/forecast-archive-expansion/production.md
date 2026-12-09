# Production archive expansion development

The candidate starts at merged PR #33, `23ae0d3df24aad40b07b823f7dbfe30ce18d9091`. The installed v1 architecture remains the operator's reported baseline. The new writer and backup integration support mixed revisions in the same SQLite archive after a verified version stamp. The production milestone follows independently accepted dashboard v0.5.3. [Prototype decision and compatibility](README.md) · [Migration and recovery](../../deploy/pi/forecast-archive-v2.md)

## Provider qualification

On December 8, 2026 at 14:01 Pacific (21:01 UTC), the development client made one request for `ecmwf_ifs` at 170 forecast hours and one for `gem_hrdps_continental` at 48 forecast hours. Each requested Lodge and Nelson with the existing downscaling elevations, GMT Unix hourly axes and the exact seven-field production candidate URL. Both returned two matching sites and continuous UTC hourly axes. The test retained coverage counts only. It made no GFS request.

| Field | Returned unit and support | IFS Lodge and Nelson, each | HRDPS Lodge and Nelson, each |
| --- | --- | --- | --- |
| Total precipitation | mm, preceding hour | 170 numeric, 0 null | 40 numeric, 8 null |
| Snowfall water equivalent | mm, preceding hour | 170 numeric, 0 null | 40 numeric, 8 null |
| Rain | mm, preceding hour | 170 numeric, 0 null | 40 numeric, 8 null |
| Wet-bulb temperature at 2 m | °C, instantaneous at valid hour | 170 numeric, 0 null | 40 numeric, 8 null |

HRDPS returned 48 axis slots with nulls in slots 41–48 for each new field at both sites. These two responses establish the tested request shape, units and observed support. Availability varies with the provider/model cycle. The adapter distinguishes omitted, all-null, returned and invalid optional columns and retains original numbers and nulls using the declared support intervals. Initializations remain unknown. [Open-Meteo forecast documentation](https://open-meteo.com/en/docs) · [Provider model documentation](https://open-meteo.com/en/docs/gem-api)

The documented pinned scorer sums `max(1, variables/10, variables/10 × days/14)` per result location after accounting for model/member count. Both shapes cost two units per successful HTTP request with three or seven variables, two sites, one model and at most 170 hours. GFS remains one 34-variable, one-site request with weight 3.4 and its original model, fields, 72-hour horizon and cadence. Nominal weighted use stays 45.6/day across the three streams, with an upper planning case of 90/day including six fully eligible additional manual batches. The two qualification calls total four units under that scorer. The public responses did not expose an authoritative per-account billing counter. The scheduler test confirms that a rejected expanded request performs one fetch, reverts at the next eligible check, and persists the decision across restart. Existing 401/403 stops, 429/503 provider waits, cadence, manual budget and error backoff are still authoritative. [Pricing](https://open-meteo.com/en/pricing) · [Pinned scorer](https://github.com/open-meteo/open-meteo/blob/f562334e28342a9e923c1b619b274c24bede1cf6/Sources/App/Helper/Writer/ForecastApiResult.swift#L242-L261)

For a future bounded recheck, run `python -B -m analysis.archive_expansion.provider_qualification --one-shot`. It uses at most two forecast requests and stops on the first HTTP or transport failure. It prints field coverage and saves no original responses. Run this separately from the dashboard and only within the approved provider budget.

## Near-capacity encrypted recovery

The x86-64 fixture used synthetic full-precision point and pressure forecasts at their ordinary cadences, through the production encoder, write transaction, online snapshot, local encrypted Restic 0.18.0 repository and restored manifest gate. The archive held 29,360 sightings, occupying 503,443,456 bytes (480.12 MiB) against the unchanged 512 MiB production limit.

| Operation | Measured |
| --- | ---: |
| Encrypted repository file bytes after one checked snapshot | 468,906,575 B (447.18 MiB) |
| Snapshot and standalone verification staging | 10.34 s |
| Encrypted Restic backup | 10.89 s |
| Targeted encrypted restore with Restic file verification | 6.25 s |
| Archive manifest, file digest, watermarks and SQLite verification | 6.41 s |
| Full semantic audit of restored revisions and sightings | 181.94 s |
| Six earliest/latest exact as-of comparisons | 0.065 s |
| Simultaneous staged and restored file bytes | 1,006,888,460 B (960.24 MiB) |

These are local encrypted fixture timings under concurrent development workload. The semantic audit dominated the operations and runs as a bounded, separate acceptance or recovery step. The recurring System job keeps its existing deadline and performs exact selection, checksum and SQLite checks. ARM64 and actual repo throughput are production gates. Use the local measurement to budget transient space and rehearsal time, and avoid treating SQLite copying as a proxy for the complete recovery audit.

```sh
python -B -m analysis.archive_expansion.restic_growth --restic /path/to/restic --near-mib 480
```

## Development acceptance

| Check | Result |
| --- | --- |
| Chromium dashboard, framing and webcam regressions | 46 passed |
| Mountain service and production archive tests | 60 passed, 2 optional environment-specific drills skipped |
| Pi archive adapter and upgrade utility tests with isolated Restic | 44 passed |
| PR #33 expansion regressions with isolated Restic | 19 passed |
| Offline forecast verification and research regressions | 31 passed |
| Proof-of-concept regression suite | 16 passed |
| Rendered v2 writer unit and shell examples | User-mode systemd verification and Bash syntax passed |

The tests cover malformed and incompatible envelopes, strict pressure-array retention, queue saturation and loss, writer restart, held SQLite WAL readers, disk and capacity pauses, both sides of database publication, post-cutover preservation, corrupted snapshot contents, exact mixed System recovery and failed verification with an intact prior receipt. The x86-64 container could not start system-wide unit verification because its service-manager directory is read-only. The user-mode unit check, isolated script and archive tests and simulated service transitions cover development only. ARM64 resource, root cross-UID, installed-host and production encrypted recovery gates remain independently reviewable. [ARM64 checklist and activation gates](../../deploy/pi/forecast-archive-v2.md)

The restic-growth experiment counts physical encrypted repository file bytes independently of logical snapshot inputs. [Backup growth and segmentation recommendation](backup-storage.md)

## Independent review corrections

Draft PR #34 now requires exact encrypted acceptance after each of four stages. The sequence moves from paused v2 to core point capture, then adds GFS and finally adds the four expanded point variables. A completed stage receipt binds the pin, archive UUID, effective features and activation epoch to one exact Restic snapshot. The latest eligible records in that restore must meet the point and GFS coverage criteria. A legacy fallback, stale snapshot or incomplete transition cannot authorize the next stage. A concurrent pause prevents an in-progress verification from committing acceptance. [Activation matrix and coverage thresholds](../../deploy/pi/forecast-archive-v2.md#intake-and-verification)

The correction reran 66 service checks, 11 archive adapter checks including the full local encrypted stage sequence, 34 Pi upgrade checks and 19 prototype archive checks. Two optional environment-specific service checks were skipped. Both runbook shell blocks passed Bash syntax checks. The synthetic recovery drills used isolated local Restic. The storage comparison and near-capacity recovery evidence carry forward because the archive schema, collector, writer and standard backup and restore path are unchanged. [Measured storage and recovery](backup-storage.md)
