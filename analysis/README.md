# Verify Nelson forecasts privately

For a monthly forecast archive, restore and verify a detached bundle first and pass its `forecast-archive.catalog.json` to `--archive`. Keep the required SQLite segments beside the catalog. The analysis uses the same retrieval cutoff and sighting-ID tie break across the full bundle. [Monthly recovery procedure](../deploy/pi/forecast-archive-monthly.md)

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

## Regional mountain temperature study

Use a mode-0700 scratch directory outside Git and record the actual retrieval UTC of each input. The [February plan](../research/mountain-verification/february.json) covers three preselected event windows and the remaining February hours. The same plan works for all three sites. [Source qualification and results](../research/mountain-verification/temperature.md)

- **Redfish Creek.** Use `TA_Archive.csv` from the licensed B.C. ASWS catalogue. For the exact sampled edition, the header is in bytes 0–8191 and the study month is bracketed by bytes 82281640–82801639. Make bounded Range requests with the documented edition ETag, use a ~600 KiB response cap and verify **206**, `Content-Range`, and identical ETags before stitching. Strip the first and last partial lines from the data chunk, copy the header from the first complete header line, and filter first-column UTC values to February 1 inclusive through March 1 exclusive. If the edition changed, locate new bounds with small byte probes against the new ETag and verify surrounding records. The historical parser takes the unmodified `DATE(UTC),…` header and `2D14P Redfish Creek` column. [Catalogue and licence](https://catalogue.data.gov.bc.ca/dataset/archive-automated-snow-weather-station-data)
- **Southridge.** Use the B.C. Weather Archive’s public monthly CSV workflow. Select **Southridge (31321)**, **2026**, **February**, and download that one file. The parser applies the qualified UTC−8 offset only to that station and month. It expects `PRES TEMP`, `DATE TIME`, `CODE` and `OBS TYPE` columns. Treat other months as separate qualification. [Weather Archive](https://wa.th.gov.bc.ca/)
- **Nelson.** Use `analysis.fetch_nelson --start 2026-02-01T00:00:00Z --end 2026-03-01T00:00:00Z --chunk-days 28` with a new scratch output directory. Supply the page and the manifest’s retrieved UTC to the retrospective scorer.

```sh
umask 077
plan=research/mountain-verification/february.json
# Repeat for southridge and nelson with their respective inputs and edition times.
site=redfish
python3 -B -m analysis.verify_winter retrieve --plan "$plan" --site "$site" \
  --product previous --max-requests 2 --output "$study_dir/fc-$site"
python3 -B -m analysis.verify_winter score --plan "$plan" --site "$site" \
  --previous "$study_dir/fc-$site/forecasts.json" --observations "$study_dir/red-feb.csv" \
  --observations-retrieved-at "$redfish_retrieved_utc" --output "$study_dir/report-$site"
python3 -B -m analysis.temperature_transect --valley "$study_dir/report-nelson" \
  --mountain "$study_dir/report-$site" > "$study_dir/transect-$site.json"
```

The transect joins exact common UTC hours and compares site errors, errors in the mountain-minus-valley contrast, and observed opposite signs. The ≥1°C mountain-warmer criterion is diagnostic. Keep Southridge downloads and case output in ephemeral research storage. Only aggregate reporting belongs in the pull request.

## Score qualified fresh-snow intervals

Run `python3 -B -m analysis.verify_snowfall --observations "$study_dir/snow-observed.json" --forecasts "$study_dir/snow-forecast.json"` once support is qualified. Use a separate run per site and product. Add `--start-lead-hours` for a Single Runs study. Store private input URLs, UTC retrieval and provider grid metadata beside the normalized inputs, verifying returned station adjustment, field units and UTC axis before conversion.

| File | Required normalized fields |
| --- | --- |
| Observations | `quantity: "fresh_snowfall_depth_cm"`, `site_id`, `point` with numeric `latitude`, `longitude`, `elevation` in metres, and non-empty `measurement_method`, `reporting_cutoff`, `reset_convention`, `source`, `licence`, `retrieved_utc`. Each entry in `intervals` includes whole-hour `start_utc`, `end_utc`, `status` (measured, trace or missing) and `snowfall_cm` (numeric for measured, null otherwise). Use trace when the documented category is below 5 cm. |
| Forecasts | `quantity: "preceding_hour_snowfall_depth_cm"`, the same `site_id` and `requested_point`, `product` (single or previous), and `nominal_offset_hours` for Previous Runs. Entries in `hours` include `model` (`ifs` or `hrdps`), `initialization_utc` (explicit for Single Runs, null for Previous Runs), `valid_utc` and `snowfall_cm` (nonnegative number or null). |

Use ISO UTC timestamps such as `2026-02-11T08:00:00Z`. Complete support is `(start, end]` in preceding-hour valid labels. Lead is relative to the start of the interval, so the first forecast bin ends one hour later. Single Runs uses the same exact initialization for both models across an interval. Previous Runs scores a valid-time series at a nominal offset only. Output gives denominators by interval duration, signed bias, MAE, RMSE, accumulation ratio and threshold counts on common pairs. Preserve missing and trace separately from zero. The source research explains the unmet gates for scoring the historical Rixen Creek and mountain samples. [Snowfall findings](../research/mountain-verification/snowfall.md)

## Reproduce HRDPS WCS checks

The standard-library fetch subcommand sends 15 sequential requests per valid hour, with an explicit maximum of three valid hours, and stops on an unexpected response. The offline decoder adds a dependency on Python bindings for GDAL 3 with GRIB2 and GeoTIFF support. Use a Datamart **HRDPS Continental 2.5 km rotated-grid** reference for geometry, such as the reviewed 850 hPa temperature field. The example dates are historical and may be outside the provider’s rolling service. For live research, choose an explicitly advertised initialization and valid hour and keep raw source files private. [Datamart documentation](https://eccc-msc.github.io/open-data/msc-data/nwp_hrdps/readme_hrdps-datamart_en/)

```sh
run=2026-12-07T06:00:00Z
valid=2026-12-08T00:00:00Z
python3 -B -m analysis.hrdps_wcs fetch --run "$run" --valid "$valid" --output "$study_dir/wcs"
# Run the decode command with the interpreter that has GDAL.
python3 -B -m analysis.hrdps_wcs decode --run "$run" --valid "$valid" \
  --manifest "$study_dir/wcs/manifest.jsonl" --native-grid-grib "$study_dir/native.grib2"
```

To reproduce the 00Z vs 06Z calibration, download the +24 h 00Z and +18 h 06Z native 850 hPa temperature fields from Datamart, preserving the actual UTC file times and metadata. Request the matching WCS 850 hPa raster with `crop_url("TT850", run, valid)` and compare the verified same-cell pixels in Celsius. Repeat with 12Z +12 h only when the layer is available. For the outside-footprint test pass the separate `long(-152.30,-152.14)` and `lat(27.45,27.58)` bounds to `crop_url`. Map each WCS pixel centre via `centre` and `cell_at`, and check the number inside against the raw zero and nodata counts. Use a targeted `GetCapabilities` (WMS 1.3.0, `LAYERS=HRDPS.CONTINENTAL.PRES_TT.850` or a surface field ID) and log its `reference_time` and `time` dimensions. Record positive and negative WCS checks, HTTP content types and retrieval UTC next to native file publication metadata. The general crop decoder intentionally takes only the fixed two-site geometry.

A GFS comparison can use an independently retrieved response generated with the existing `mountain_service.sources.FREEZING.url(now)` request. Append `--gfs "$study_dir/gfs.json" --gfs-retrieved-utc "$gfs_retrieved_utc"` to the decode command. It runs the same GFS normalization as the dashboard and compares exact matching valid hours. Keep the unknown GFS initialization and unlike sampling ranges visible. [WCS findings and architecture](../research/mountain-verification/atmosphere.md)

Run the offline research checks with `python3 -B -m unittest analysis.test_verify_nelson analysis.test_winter analysis.test_mountain_research`. Synthetic tests do not require provider access or GDAL.

## Regional snowpack

Use the licensed B.C. catalogue resources **Archived Hourly Snow Depth**, **Archived Hourly Snow Water Equivalent**, and the corresponding two current-season tables. Keep explicitly sized one-time downloads in private scratch, with retrieval UTC, URL, response validators, bytes and SHA-256. The qualification used HTTPS and allowed 44 MB for depth history, 59 MB for SWE history and 1.1 MB per current table. Check catalogue resource sizes before using these bounds for another edition. Do not substitute the daily archive. Do not re-fetch the provincial network-wide archive for each station. [Archive catalogue](https://catalogue.data.gov.bc.ca/dataset/archive-automated-snow-weather-station-data) · [Current catalogue](https://catalogue.data.gov.bc.ca/dataset/current-season-automated-snow-weather-station-data) · [Edition evidence and results](../research/regional-snowpack-forecast-intelligence/snowpack.md)

Use Python 3.10+ and redirect the offline report into that private directory. Reference years below are **water-year start years** and the as-of date/hour is UTC. The current file must be from the UTC water year containing that date. For later research use a separately retained current-season edition or corresponding historical water-year slice. Supply an exact header name with `--station` to reuse the tables. Set `--minimum` explicitly for a shorter sensitivity reference.

```sh
umask 077
python -B -m analysis.snowpack \
  --depth-archive "$study_dir/SD_Archive.csv" --swe-archive "$study_dir/SW_Archive.csv" \
  --depth-current "$study_dir/SD.csv" --swe-current "$study_dir/SW.csv" \
  --as-of 2026-12-08 --hour 0 --reference 2005 2024 --minimum 10 \
  > "$study_dir/redfish-report.json"
```

Read `metrics.depth` and `metrics.swe` separately. Each has edition hashes, first/last numeric times through the as-of point, water-year hourly and fixed-hour denominators, date-specific reference bins and same-date prior readings. Observed peak and seven-zero-day timing are lower-information diagnostics when the series has gaps. They cannot score fresh snow. An unexpected nonblank negative or nonfinite value is recorded as invalid. Inspect suspicious runs and any changed physical station or archive metadata independently. The CLI keeps no output in the repository.

Add `--seasonal` to produce a daily comparison export for both metrics, including an explicit UTC observation timestamp when available, three previous water years, same-date reference support, percent of median and signed departure. The 366-slot axis preserves Feb 29 as its own date. Missing values are null and insufficient reference statistics are omitted. Use archive editions spanning the selected reference years. If the current file ends before the target date within the same water year, the target row stays missing. Outputs from real source editions belong in private scratch. The browser prototype accepts its independently generated synthetic fixture. [Visual and methodological review](../review/regional-snowpack/README.md)

## Snowfall amount, phase and provider conversion

For the bounded comparison, use one saved Open-Meteo point JSON per input with GMT ISO hourly labels and `precipitation,snowfall_water_equivalent,snowfall`. The original probes also requested `rain,showers,temperature_2m,relative_humidity_2m,wet_bulb_temperature_2m,freezing_level_height`. Record the model, endpoint (Single Runs or rolling), retrieval UTC, exact request, point-selection policy, coordinates and elevation mode separately. For multipoint research select the site's one object and retain its source document in private scratch. Compare the same requested location. Use `cell_selection=nearest` and an explicit Single Runs cycle for native comparisons. For an elevation control use the same coordinates, cycle and settings with `elevation=nan`, and confirm the returned centres match.

```sh
python -B -m analysis.snowfall_drivers "$study_dir/ifs-live.json" "$study_dir/hr-actual.json" \
  --start 2026-12-08T05:00 --end 2026-12-09T23:00 > "$study_dir/snowfall-drivers.json"
```

Start is exclusive for bin-end labels and end is inclusive. Read common-hour totals with their denominator. The amount contribution per wet pair is the total-precipitation difference times the average solid fraction. The phase contribution is the solid-fraction difference times the average total precipitation. They add to the difference in solid water. One-sided dry hours and inconsistent mass partitions contribute their difference to the unassigned term. The maximum snowfall conversion residual tests the 0.7 cm/mm rule against the response. Compare source metadata and times before interpreting the diagnostics. They describe model output differences. For verification against an independent fresh-snow series use the separate qualified interval procedure above.

For a native replication, choose one available HRDPS Continental cycle and one valid bin with a previous lead. For this case, the dated Datamart path was `/20261208/WXO-DD/model_hrdps/continental/2.5km/00/{026,027}/` or its `/today/model_hrdps/continental/2.5km/00/` alias on the day. Obtain `APCP_Sfc` and `WEASN_Sfc` at each lead. At the final lead optionally obtain `APCP-Accum1h_Sfc`, `WEASN-Accum1h_Sfc`, `PTYPE_Sfc`, `TMP_AGL-2m`, and `HGT_Sfc` from native, plus `APCP-Accum1h_Sfc`, `WEASN-Accum1h_Sfc` and `HGTSNLVL_Sfc` from WEonG. This is a maximum of twelve reference files. Read per-field sizes before fetching (the pilot cap was 6.5 MB per file), check file sizes and SHA-256, and use GDAL with `analysis.hrdps_wcs.native_grid`, `cell_at` and the WGS84 traditional GIS axis order. Check that `GRIB_REF_TIME` matches your requested initialization and `GRIB_VALID_TIME` matches each chosen hour. Inspect product-definition time ranges, grid equivalence and masks before taking run total differences. Compare native and returned-grid centres independently. [Observed native and point results](../research/regional-snowpack-forecast-intelligence/snowfall-and-atmosphere.md#matched-valid-times-and-native-comparison)

For the WEonG classification reproduction, substitute `HRDPS-WEonG_2.5km_SnowLevelHeight` in the WCS request shape above, keeping explicit `TIME=2026-12-09T03:00:00Z` and `DIM_REFERENCE_TIME=2026-12-08T00:00:00Z` or a newly available cycle and matching test hour. Compare masked raw samples against the native `HGTSNLVL` in the independently mapped cell. GeoMet WMS 1.3.0 `GetFeatureInfo` with that same layer in `LAYERS` and `QUERY_LAYERS`, `CRS=CRS:84`, `BBOX=-117.33,49.41,-117.11,49.52`, `WIDTH=5`, `HEIGHT=3`, `FORMAT=image/png`, `INFO_FORMAT=application/json`, and the same time parameters provided the classifications. Sample `I=0,J=0` and `I=4,J=2`. The positive crop used both sides ±0.03° around (−116.9366368, 49.6184571), `OUTPUTCRS=EPSG:4326`, `SIZE=long(3)`, `SIZE=lat(3)` and `INTERPOLATION=NEAREST`. Trace the WCS row/column to the native cell and pair the native hourly WEonG water amount. Leave uncertain categorical values unresolved. Cache or retain the few research files outside Git. No command in the offline analysis tools contacts an upstream service.

## Reconcile the snowfall difference at a point

Use the dry-run study utility with a private saved point manifest or a verified, detached archive. The forecast interval is UTC `(start, end]`, with preceding-hour bins only.

```sh
study_dir=$(mktemp -d)
PYTHONPATH=. python -B review/snowfall-attribution/fixtures.py mixed > "$study_dir/example.json"
python -B -m analysis.snowfall_attribution "$study_dir/example.json"
```

The generated manifest shows the contract. For a real analysis, replace the synthetic envelopes with one point response per model, plus the declared requested coordinates and adjusted target elevation, accumulation support, model/product, UTC retrieval and exact UTC initialization when known. Use a null initialization for rolling products. Accept UTC ISO hourly labels without offsets (`YYYY-MM-DDTHH:MM`) or UTC Unix hour timestamps with their corresponding axis units. The optional `grid` envelopes test elevation only after the caller confirms the exact same run, processing and actual cell. `grid_id`, `cell` and `processing` describe independently verified identities. `earlier` tests same-model exact-run sensitivity. Control terms describe distinct contrasts and should not be added to the point-product ledger. The older snowfall-water-only command remains available for direct reproduction of the first study.

```sh
python -B -m analysis.snowfall_attribution --archive "$audit_dir/forecast-archive.catalog.json" \
  --site lodge --start 2026-12-08T05:00 --end 2026-12-09T23:00 --cutoff 2026-12-08T05:00
```

The times illustrate a 42-hour comparison. Use a selected window suited to the supplied archive's coverage. The reader uses the existing latest-sighting selection for both legacy SQLite and monthly catalogs. Apply the study's predeclared sighting age screen before interpretation. It retains revision digests, ages, nulls and coverage and does not query the live archive or fall back to older revisions with better coverage. Keep manifests and reports from real inputs in private scratch. [Event analysis](../research/snowfall-attribution/events.md) · [Method](../research/snowfall-attribution/README.md)

## Inspect a detached GFS profile

Use the expanded GFS archive contract. Pass a private saved envelope or a detached archive/catalog and an as-of cutoff in UTC epoch microseconds. To select an exact valid hour, use `--valid-unix` with epoch seconds. Outputs are intended for private scratch.

```sh
python -B -m analysis.atmosphere /path/to/expanded-gfs.envelope --valid-unix 1796828400
python -B -m analysis.atmosphere /path/to/detached/forecast-archive.catalog.json --cutoff-us 1796828400000000
```

The archive path selects the latest eligible GFS sighting and retains its revision digest. Output includes pressure samples, terrain/missing status, supported runs, signed 0°C features, gradients and bounded thermal interpretations. The CLI needs no station inputs or provider requests. Run the browser runner for independent synthetic surface context and examples. [Method and source limits](../research/atmosphere/method.md) · [Offline review](../review/atmosphere/README.md)
