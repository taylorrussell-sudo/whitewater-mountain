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
