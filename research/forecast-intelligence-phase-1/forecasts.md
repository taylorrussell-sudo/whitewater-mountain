# Historical forecast feasibility

## Bounded probes on 2026-12-03

These were anonymous single-run or one-valid-day queries, with 18-second request timeouts and a 350 kB response cap. All times and lead intervals below use UTC. The existing requested points are Lodge **49.443, −117.146 at 1,630 m** and Nelson **49.491389, −117.305278 at 534.9 m**. Both locations had the same coverage counts for each sample. Single Runs returned temperature at 2 m in °C, snowfall in cm and wind speed at 10 m in km/h. At initialization the snowfall value was null on every populated run tested. Subsequent snowfall values represent the preceding hour. Sum complete windows using the hour-end timestamps. Preserve valid zeroes and nulls separately. Temperature is an hourly point value. [Production source contract](../../mountain_service/sources.py) · [Single Runs](https://open-meteo.com/en/docs/single-runs-api) · [Hourly parameter definitions](https://open-meteo.com/en/docs#hourly_parameter_definition)

### Single Runs

| Model | Requested initialization | HTTP | Evidence at both existing points |
| --- | --- | --- | --- |
| IFS HRES (`ecmwf_ifs`) | 2024-02-29 12Z and 2024-03-01 00Z | 400 | Provider reported run unavailable. |
| IFS HRES | 2024-03-14 00Z and 12Z | 200 | 24 requested slots. Temperature and wind populated at +0 through +23 h, snowfall +1 through +23 h. |
| IFS HRES | 2025-01-15 12Z | 200 | Default 168 slots. Temperature and wind +0 through +167 h, snowfall +1 through +167 h. |
| IFS HRES | 2026-12-02 00Z and 12Z | 200 | With 361 slots requested, temperature and wind through +360 h, snowfall +1 through +360 h. |
| IFS HRES | 2026-12-02 06Z and 18Z | 200 | Default 168 slots, temperature and wind through +144 h, snowfall +1 through +144 h, then null padding. |
| HRDPS Continental (`gem_hrdps_continental`, backend `cmc_gem_hrdps`) | 2026-04-01 12Z, 04-02 00Z and 12Z, 04-03 00Z | 400 | Provider reported run unavailable. The advertised April start needs model-specific confirmation. |
| HRDPS Continental | 2026-07-01 00Z and 11-15 00Z | 200 | 49 requested slots. Temperature and wind +0 through +48 h, snowfall +1 through +48 h. |
| HRDPS Continental | 2026-12-02 00Z, 06Z, 12Z and 18Z | 200 | Default 168 slots. Temperature and wind +0 through +48 h, snowfall +1 through +48 h, then null padding. |
| HRDPS Continental | 2026-12-02 03Z | 400 | Provider reported run unavailable. |

IFS documentation identifies March 14, 2024 as the start of native 9 km coverage and identifies early data as Cycle 49R1 hindcasts. It specifies Cycle 50R1 from May 12, 2026 at 06Z. Track data vintage and distinguish hindcasts from operational forecasts. HRDPS's earliest working sampled cycle is July 1, 2026. The exact start, holes between sample dates and long-term upstream retention are unverified. Record end lead from populated data by variable and point. [Single Runs API](https://open-meteo.com/en/docs/single-runs-api) · [GEM models](https://open-meteo.com/en/docs/gem-api)

### Previous Runs

One UTC valid day per request. Each listed offset had all 24 hourly temperature **and** snow values at both locations. Other queried offsets returned all null. All eight requests returned 200, so HTTP success alone would overstate coverage.

| Valid day | IFS populated offsets (days) | HRDPS populated offsets (days) |
| --- | --- | --- |
| 2024-01-15 | 0 | 0 |
| 2025-01-15 | 0 | 0, 1 |
| 2026-01-15 | 0, 1, 2, 3, 7 | 0, 1 |
| 2026-11-30 | 0, 1, 2, 3, 7 | 0, 1 |

The API generalizes coverage to January 2024 with model-specific exceptions. The suffix `_previous_dayN` expresses a nominal fixed lead on a continuous valid-time series. Treat the returned day-0 series as a best-available model timeline and store offset series under their own product identity. Keep initialization nullable because the response lacked per-value run identity. Use Single Runs for named cycles. [Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api)

### Reproduce a bounded sample

Use these as individual research requests. Substituting the model and dates from the tables reproduces the request shape.

```sh
curl --max-time 18 --max-filesize 350000 --get \
  'https://single-runs-api.open-meteo.com/v1/forecast' \
  --data-urlencode 'latitude=49.443,49.491389' \
  --data-urlencode 'longitude=-117.146,-117.305278' \
  --data-urlencode 'elevation=1630,534.9' \
  --data-urlencode 'models=gem_hrdps_continental' \
  --data-urlencode 'hourly=temperature_2m,snowfall,wind_speed_10m' \
  --data-urlencode 'timezone=GMT' \
  --data-urlencode 'run=2026-12-02T00:00' \
  --data-urlencode 'forecast_hours=49'
```

For Previous Runs, use `https://previous-runs-api.open-meteo.com/v1/forecast`, remove `run` and `forecast_hours`, and set `start_date` and `end_date` to the same valid day. For each of `temperature_2m` and `snowfall`, the sample selected the bare name and suffixes `_previous_day1`, `_previous_day2`, `_previous_day3` and `_previous_day7`. Inspect `hourly_units`, alignment and non-null counts before using the result.

## Additional forecast points

| Point | Requested latitude, longitude, elevation | Role |
| --- | --- | --- |
| Whitewater Summit snow plot proxy | 49.43726, −117.15547, 1,950 m | Resort confirms elevation. Coordinates approximate the top of Summit Chair using a published third-party waypoint. Confirm actual plot coordinates and exposure with the resort. |
| Southridge 31321 | 49.41778, −117.16111, 1,990 m | Independent exposed ridge station for temperature, wind and potentially snowfall after qualification. |
| Glory Basin 31308 | 49.44028, −117.15833, 1,920 m | Near-resort historical manual comparator, separate operator and exposure. |
| Redfish Creek 2D14P | 49.69008, −117.08650, 2,100 m | Independent high-elevation regional temperature and snowpack context. |

Both models returned 48 requested hourly slots at each of the four candidate points for 2026-12-02 00Z, with temperature in all 48 and snowfall in 47. Explicit elevation was returned as requested. The IFS default sample mapped Lodge, the plot proxy, Southridge and Glory Basin to the same returned centre **49.45518, −117.10843**. HRDPS mapped the plot proxy and Glory Basin together at **49.456585, −117.135895** and Southridge separately at **49.43410, −117.134705**. Treat multiple station observations within one cell as independent measurements with spatial correlation. This terrain and distance limit the interpretation of a forecast point as a station forecast. [Resort plot](https://whitewatermountainresort.com/conditions/) · [Chair waypoint](https://turncarver.com/_TCProd/_Custom%20Pages/MountainConditions/SEBC-Mtn-Conditions-Whitewater.html) · [Provincial station inventory](https://prdoas6.pub-apps.th.gov.bc.ca/saw-paws/weatherstation?format=pdf&page=stationList) · [Redfish station CSV](https://www.env.gov.bc.ca/wsd/data_searches/snow/asws/data/SnowAll/2D14P.csv)

A matched-cell comparison at the plot proxy, with `cell_selection=nearest` and explicit elevation versus `elevation=nan`, kept each model's centre fixed and returned grid terrain of 1,747 m (IFS) and 1,696 m (HRDPS). Record both requested and returned coordinates, selection mode, adjustment setting and terrain/reference elevation. All 48 paired temperatures differed for each model, while all paired snowfall and wind values matched in this sample. The temperature adjustment is a model post-processing choice. Snowfall remains model guidance, sensitive to grid topography, precipitation phase and density assumptions. Preserve the provider output and evaluate any snowline or ratio modification separately. [Elevation parameter](https://open-meteo.com/en/docs#api_form) · [Open-Meteo snowfall definition](https://open-meteo.com/en/docs#hourly_parameter_definition)

## Availability and permissions

Store model initialization (or null), provider publication and modification timestamps when independently available, retrieval completion and valid UTC times. The weather responses contain `generationtime_ms` for API processing duration and no run publication timestamp. The live forecast can stitch across runs. Preserve it as the delivered product, with unknown model initialization. Single Runs documentation gives typical post-initialization delays of 4–6 h for global models and 1–3 h for regional models. The model-update API distinguishes initialization, completed conversion and availability on an API server, and documents eventual consistency with a further 10-minute allowance. A latest-model timestamp alone cannot certify the exact run used for every value in an earlier or stitched response. [Single Runs timing](https://open-meteo.com/en/docs/single-runs-api) · [Model update metadata](https://open-meteo.com/en/docs/model-updates)

A one-off check of each documented model metadata resource on December 3 found the following values for the same 12Z initialization. The response fields describe the latest run at that endpoint. The corresponding live forecast responses still carried no explicit run IDs.

| Model | Init | Converted | Available | Init to availability |
| --- | --- | --- | --- | --- |
| IFS HRES | 12:00:00Z | 18:26:57Z | 18:51:46Z | 6 h 51 m 46 s |
| HRDPS | 12:00:00Z | 15:27:05Z | 15:51:21Z | 3 h 51 m 21 s |

[IFS metadata endpoint](https://api.open-meteo.com/data/ecmwf_ifs/static/meta.json) · [HRDPS metadata endpoint](https://api.open-meteo.com/data/cmc_gem_hrdps/static/meta.json)

For strict prospective replay, require successful retrieval of that revision by the cutoff and select eligible forecasts for the intended valid window. Treat first-seen time as a defensible upper bound on public availability to this collector. For historical Single Runs use an availability timestamp only if a trustworthy historical publication record identifies the exact product vintage. Otherwise report lead-time verification separately or use explicitly labeled publication-lag sensitivity scenarios. Exclude hindcasts from claims about operational real-time decisions. Never assign initialization or `valid − nominal lead` as availability. Archive revisions of verifying observations separately so any observation actually used as an input also meets its own as-of cutoff.

Open-Meteo data are CC BY 4.0, allowing private durable copies and backups with source and licence metadata. Carry Open-Meteo and originating model attribution and mark adaptations in any display or derived export. Open access covers private non-commercial use and both historical APIs. Stay below 600 calls/minute, 5,000/hour and 10,000/day. Pricing also lists 300,000/month. Long time spans and extra variables can count as fractional/multiple calls, and point and model counts affect planning. No guaranteed upstream archive persistence or free-tier uptime was established. For any later backfill, limit batches and count weighted calls, leave room for live traffic, stop on 401/403, honor 429 and `Retry-After`, and use bounded retry for transient failures. [Terms](https://open-meteo.com/en/terms) · [Licence](https://open-meteo.com/en/licence) · [Call accounting](https://open-meteo.com/en/pricing)
