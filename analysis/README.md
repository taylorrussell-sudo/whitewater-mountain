# Verify Nelson forecasts privately

Run the standard-library Python 3.10+ utility from a reviewed checkout on the Pi (or an authorized private analysis machine) as the account that owns the detached files. The command makes no network calls and opens the supplied archive read-only. It can run without the dashboard or the archive writer in the analysis checkout.

1. Create owner-only scratch outside the checkout and any live service or backup staging directories. Place a separately prepared, verified, standalone forecast archive copy there. Use a copy of an already prepared snapshot or a restored scratch copy from the existing [selective recovery procedure](../deploy/pi/forecast-archive.md). The SQLite copy must be a single-link regular file at mode 0600, with a mode 0700 parent, rollback journal format and no SQLite sidecars. Copying only the database file from the live WAL-backed writer can omit committed data.
2. On the Pi, download an ECCC GeoMet **Climate Hourly** GeoJSON export for Nelson CS. Use the station filter and a narrow window that covers the target hours. The endpoint's `datetime` filter can select by `LOCAL_DATE`. Pad the start by a calendar day and check that the returned `UTC_DATE` covers the half-open UTC target interval. Save all pages, following the GeoMet `next` URL if present, and use repeated `--observations` options for those files. Record the actual export timestamp. This example covers two UTC days and fits one page as long as the endpoint returns the requested limit. [Collection](https://api.weather.gc.ca/collections/climate-hourly) · [Schema](https://api.weather.gc.ca/collections/climate-hourly/schema?f=html) · [ECCC end-use licence](https://eccc-msc.github.io/open-data/licence/readme_en/)

   ```sh
   umask 077
   audit_dir=$(mktemp -d)
   # Place the detached copy at "$audit_dir/forecast.sqlite" before running the verifier.
   curl --fail --silent --show-error --get --max-time 30 \
     --user-agent 'Whitewater Mountain private forecast verification' \
     'https://api.weather.gc.ca/collections/climate-hourly/items' \
     --data-urlencode 'CLIMATE_IDENTIFIER=1145M29' \
     --data-urlencode 'datetime=2026-12-03T00:00:00Z/2026-12-06T00:00:00Z' \
     --data-urlencode 'limit=100' --data-urlencode 'f=json' \
     -o "$audit_dir/nelson.geojson" &&
   observation_export_utc=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
   ```

3. Use dates covered by both archive sources, with at least 24 hours of prior archive deliveries. The first review can use 48 target hours. The bias pilot uses 14 contiguous days and requires the observational and archive overlap in the [approved study protocol](../research/forecast-intelligence-followup/verification.md).

   ```sh
   python3 -B -m analysis.verify_nelson \
     --archive "$audit_dir/forecast.sqlite" \
     --observations "$audit_dir/nelson.geojson" \
     --observations-retrieved-at "$observation_export_utc" \
     --start 2026-12-04T00:00:00Z --end 2026-12-06T00:00:00Z \
     --output "$audit_dir/report"
   ```

The verifier expects the official GeoJSON structure, Nelson CS climate ID 1145M29, station ID 6839 and matching coordinates. The product's `TEMP` is Celsius, and its explicitly named `UTC_DATE` supplies valid time. It accepts finite plausible values with blank or null temperature and row flags. Conflicting observations for one UTC hour are excluded and counted. Identical rows across pages are deduplicated. Hours missing from the input remain targets with missing observations. Use a single export with a consistent retrieval timestamp. The verifier uses Nelson civil time for six-hour dayparts and observed temperature bands below −1°C, −1 through +1°C, and above +1°C. Those bands are diagnostic labels available after the observation.

The output directory must be new. `summary.txt` gives signed bias (forecast minus observed), MAE, RMSE, coverage, outcomes by source and selected-sighting retrieval ages. `summary.json` includes the archive inventory, per-horizon metrics, age distributions for selected and paired forecasts, subgroup metrics and a three-hour age sensitivity run. `cases.csv` records an audit row for each target hour and cutoff, including mismatches, station data, sighting IDs, retrieved UTC epoch microseconds, revision hashes, and requested/returned point metadata when eligible for inspection. Time-of-day and temperature breakdowns use the same common-pair denominator rules as the main metrics.

Check paired coverage with and without missing observations in the denominator, then review a sample join and a gap before interpreting bias. The default maximum age at cutoff is six hours. Age is cutoff minus retrieval time. The utility does not search earlier revisions for values missing from the chosen response. Archived Open-Meteo initialization remains unknown, so the 6, 12 and 24 hours label the replay cutoffs before valid time. Keep the archive, observations and all three output files private on the Pi. Share aggregate results and methods only. Keep retrospective downloads out of the prospective archive.

A synthetic 14-day Cloud x86-64 run joined 1,008 cases in 0.04 seconds with about 20 MiB peak process RSS. That small fixture used a 312 KiB archive. Real archive reads and CSV export time were outside the timing.

Run synthetic checks from the checkout with `python3 -B -m unittest analysis.test_verify_nelson`. No provider request is involved in that test.

## Repeat a fixed window after observations arrive

The convenience downloader records exact UTC bounds, provider requests, retrieval time, checksums and the eligible/expected count for one observation edition. It requests small padded GeoMet windows and applies UTC membership after each response. Missing hours remain missing. In a bounded test on December 7, 2026, the public product returned **31 of 52** eligible hours from December 5 00Z to December 7 04Z, with the latest observation valid December 6 06Z (about 22 hours before retrieval). A repeat three minutes later still had 31 eligible hours. This is an availability snapshot. A publication SLA, delay distribution and the status of each missing hour were unverified. Check again once the newest hours have had time to arrive.

Use the same archive snapshot and explicit UTC bounds for both passes. Keep the prior edition/report and write the new edition/report in new directories. This changes the observation edition only. The 6/12/24-hour cutoffs still use archived retrieval times and cannot see later forecasts. The verifier checks that the edition spans the exact requested window and that its page checksums match. A standalone reader can keep using the manual GeoJSON workflow above.

```sh
first=2026-12-04T00:00:00Z
last=2026-12-06T00:00:00Z

python3 -B -m analysis.fetch_nelson --start "$first" --end "$last" \
  --output "$audit_dir/observation-repeat" &&
python3 -B -m analysis.verify_nelson --archive "$audit_dir/forecast.sqlite" \
  --start "$first" --end "$last" \
  --observation-edition "$audit_dir/observation-repeat/edition.json" \
  --output "$audit_dir/report-repeat"
```

Compare expected and eligible hours and the statuses in both reports before interpreting changes in MAE. A changed score can reflect newly eligible hours or corrections to observations. Use two editions on their common eligible hours to isolate the effect of observation revisions. There is no scheduled refresh. The downloader stops on clipping, provider errors or page overflow. A narrowed manual date request can be used when a response exceeds the bound.

## Run the retrospective winter study

`analysis.verify_winter` has an explicit one-off `retrieve` command and a network-free `score` command. Both work with the locked [study plan](../research/winter-verification/study.json). A new plan defines non-overlapping windows with UTC start/end and diagnostic regime, the corresponding Previous Runs UTC date ranges with exclusive end, and optional Single Runs initializations. Lock the windows before opening forecast values. Whole months are useful for coverage checks. Smaller blocks suffice when both models' availability is already known.

```sh
umask 077
study_dir=$(mktemp -d)
study_plan=research/winter-verification/study.json
python3 -B -m analysis.verify_winter retrieve --plan "$study_plan" \
  --product previous --max-requests 12 --output "$study_dir/previous"
```

Collect the six Nelson CS observation ranges listed in the study plan. The example below exports one requested period when its target duration is within the downloader's 31-day limit. The February periods in this plan start on February 1 and end on March 2 UTC. Cover each separately so no batch exceeds the cap.

```sh
python3 -B -m analysis.fetch_nelson --start 2025-12-01T00:00:00Z \
  --end 2026-01-01T00:00:00Z --chunk-days 31 --output "$study_dir/2025-12"
```

Pass each edition's GeoJSON page with its own repeated `--observations` option, and supply the last observation download time for the bundle. Bash can assemble the options from date-labeled private directories before scoring. The earlier month's retrieval time remains recorded in its own `edition.json`.

```bash
obs_args=()
for page in "$study_dir"/20*/observations-*.geojson; do
  obs_args+=(--observations "$page")
done
python3 -B -m analysis.verify_winter score --plan "$study_plan" \
  --previous "$study_dir/previous/forecasts.json" "${obs_args[@]}" \
  --observations-retrieved-at '<last observation download in UTC>' --output "$study_dir/results"
```

After reviewing Previous Runs coverage, optionally retrieve the three Single Runs initializations in the plan with `--product single --max-requests 6 --output "$study_dir/single"`. Score again with `--single "$study_dir/single/forecasts.json"` and a new output directory. The report keeps nominal Previous Runs offsets and exact Single Runs leads in separate sections. Neither product's retrospective retrieval timestamp can stand in for operational delivery. The score exports contain provenance, case CSV, metrics, availability counts, near-freezing confusion counts and regime/daypart breakdowns. Reports use the exact same paired valid hours for IFS, HRDPS and equal weight. Keep raw bundles, observation editions and detailed outputs out of Git. [Study results](../research/winter-verification/results.md)
