# December 2026 observation audit

Checks on Dec 29–30, 2026. All table times UTC. These are derived **coverage counts**, with no snow amounts, private records or archived observations. Access failures apply to the tested path and time only. Prior results are identified separately.

## Cases and exclusion ledger

[B.C. civil time](https://news.gov.bc.ca/releases/2026AG0013-000209) (checked Dec 29) and [the study contract](../../analysis/snowstudy/contract.md) place the assumed 09:00 opening at 16Z on each date. For a prior 09:00 decision the whole day uses 24 hour ends, the overnight 17. An observation must identify both boundaries as actual events. Dec 30 was checked around 15:32Z, before opening. No wait, polling or extrapolation.

|Opening|Full day (start, end]|Overnight (start, end]|Disposition for **both** windows|
|---|---|---|---|
|Dec 9|Dec 8 16Z → Dec 9 16Z|Dec 8 23Z → Dec 9 16Z|No dated resort event pair recovered. No verified Lodge board or Summit plot label. **0/2** matchable.|
|Dec 30|Dec 29 16Z → Dec 30 16Z|Dec 29 23Z → Dec 30 16Z|Current Summit report available before end. Actual clear, continuity, final read and rights unverified. No Lodge label. **0/2** matchable at review.|

These four decisions are two overlapping pairs, not four independent storms. [Resort evidence](whitewater.md) applies throughout. Even a witnessed prior-day 15:30 civil clear would be 22:30Z, half an hour before the night begins. A hypothetical 09:00 read gives 17½ hours, failing the whole-hour contract. An unverified 09:00 fixed UTC−8 logger would give 17Z. Do not move the reading one hour to fit. A 21:00 decision needs a fresh clear at 04Z and a 06:00 decision one at 13Z, with the same 16Z end. No such remainder labels recovered.

**Forecast interface only.** [WW-08A published Dec 8 00Z run evidence](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/30fec8003189371b0face436b819e22eb5ec50df/research/ww-08a-season-calibration/evidence.md) established complete Lodge IFS and HRDPS hourly support through +48. Dec 9 requires +17…40 for day and +24…40 for night. These are retrospective model bins. The [older attribution comparison](../snowfall-attribution/events.md) involved a rolling IFS series and a different interval. Neither source supplies a measured outcome, release history or a plot run. No Dec 30 run availability inferred, no new model retrieval or archive inspection. Stop before computing errors, even if forecast reconstruction succeeds independently. No snow study score or calibration result.

## Southridge · transport ridge proxy

[Station 22](https://avalanche.ca/weather/stations/22) and [metadata](https://weather.prod.avalanche.ca/stations/22) checked Dec 29. BC Ministry of Transportation & Infrastructure, STHRDG, 49.41778, −117.16111, 1,990 m, America/Vancouver display zone. About 3 km from provisional Lodge. The [provincial inventory, p. 4](https://prdoas6.pub-apps.th.gov.bc.ca/saw-paws/weatherstation?format=pdf&page=stationList#page=4) returned 503 directly on Dec 29. Indexed PDF text checked Dec 30 confirms RAWS 31321, SW ridge, start 2000-10-01. This inventory date differs from the first listed archive year 2001 in [prior work](../winter-verification/mountain-stations.md). The feeds may describe the same sensor. Never count them as independent replicates.

[Weather API documentation](https://avalanche.ca/api-docs) and [earlier API qualification](../forecast-intelligence-phase-1/sources.md). On Dec 30 two bounded GETs returned 200, station ID 22, explicit Z labels, distinct row counts below. Count JSON numbers, excluding booleans, nulls and omitted keys. The night subset uses times strictly after prior 23Z. No per-value QC or reset evidence in the observed keys.

|Requested inclusive UTC labels|Rows / distinct|Mean air / mean wind speed / RH|snowHeight|newSnow|
|---|---:|---:|---:|---:|
|[Dec 8 17Z – Dec 9 16Z](https://weather.prod.avalanche.ca/stations/22/measurements?fromDate=2026-12-08T17:00:00Z&toDate=2026-12-09T16:00:00Z) · 5,055 bytes|24 / 24|24 / 24 / 24|19|3|
|Night subset|17 / 17|17 / 17 / 17|12|1|
|[Dec 29 16Z – Dec 30 15Z](https://weather.prod.avalanche.ca/stations/22/measurements?fromDate=2026-12-29T16:00:00Z&toDate=2026-12-30T15:00:00Z) · 5,127 bytes|24 / 24|24 / 24 / 24|23|6|
|Night subset through 15Z|16 / 16|16 / 16 / 16|15|4|

The second request deliberately includes the **start** sample and lacks the opening end. Do not read it as 24 completed day bins. The first date was also screened Dec 29 with a [start-inclusive query](https://weather.prod.avalanche.ca/stations/22/measurements?fromDate=2026-12-08T16:00:00Z&toDate=2026-12-09T16:00:00Z) yielding 25 distinct labels, 20 numeric heights and 3 numeric newSnow fields. No additional events implied.

- [Weather Archive FAQ](https://wa.th.gov.bc.ca/) (Dec 29–30) allows monthly research CSVs via station → year → month. Electronic NEW SNOW is pack height change since a standard observation. Manual INT SNOW and STORM SNOW have different boards. [RWIS](https://www.th.gov.bc.ca/RWIS/dataDef.htm) describes legacy temperature-adjusted settlement estimates since 06/18 and newer present-weather instrumentation. This is a warning about multiple methods, not proof of the RAWS algorithm. Even the [station UI](https://avalanche.ca/weather/stations/22) heading suggesting hourly snow cannot establish how the API maps to either method. Unknown reset side, source edition, averaging, QC and missing versus dry. Never sum repeated totals or zero-fill omissions.
- [PCIC MoTIe 31321 metadata](https://services.pacificclimate.org/met-data-portal-pcds/api/data/dap/raw/MoTIe/31321.html) (Dec 29) includes point depth fields and separate snowfall and standard snow names. No bounded row sample repeated after [prior throttling](../forecast-intelligence-phase-1/sources.md). No December monthly transport file requested. Dynamic availability unverified. [February 2026](../mountain-verification/snowfall.md) had numeric NEW SNOW on 52/56 standard and 588/616 other rows. February temperature overlap at UTC−8 cannot resolve December CSV or resort clocks.
- The same inventory identifies inactive **WHITEWATER 31309** (49.44306, −117.14722, 1,640 m, access road, 1978-12-05 to 2001-04-30) and **Glory Basin 31308** (49.44028, −117.15833, 1,920 m, 1980-12-15 to 1991-04-05). [Earlier January 1991 sample](../forecast-intelligence-phase-1/sources.md) found 41 standard manual entries with snow fields. Strong historical lead for method study only. Neither overlaps these winters. Regional Kootenay Pass 39121 and Stagleap 39123 are separate exposures about 44 km away. No transfer.

## Redfish Creek · snowpack context

[Current BC catalogue](https://catalogue.data.gov.bc.ca/api/3/action/package_show?id=current-season-automated-snow-weather-station-data) checked Dec 29 and [archive catalogue](https://catalogue.data.gov.bc.ca/api/3/action/package_show?id=archive-automated-snow-weather-station-data) Dec 30. [Station metadata](https://www.env.gov.bc.ca/wsd/data_searches/snow/asws/data/SnowAll/2D14P.csv) checked Dec 30 identifies 2D14P, 49.69008, −117.08650, 2,100 m, about 28 km away. Offset +00:00 and undefined snow grades seen. [Older metadata, p. 10](https://engage.gov.bc.ca/app/uploads/sites/6/2021/06/CBRAC-May-25-BC-Hydro-Operations-Update-Presentation-v2.pdf#page=10) indexed Dec 30 give 49.694721, −117.084724 and 2,104 m. Verify survey or relocation history before combining editions. The province's station list returned 503 Dec 29. [Earlier series audit](../regional-snowpack-forecast-intelligence/snowpack.md) found hourly numeric coverage 83.7% depth and 88.5% SWE over Oct 2003–Sep 2026, lacking per-value grades in those tables.

On Dec 30 at 15:32Z, bounded HTTP 206 ranges from the licensed tables showed these counts for UTC ends **after** the stated start. Day and night use the same end. Truncate Dec 30 at 15Z. Both files ended at 14Z. Each cell gives **numeric / blank / absent label**.

|Date, through|Expected day / night|Depth cm day|Depth night|SWE mm day|SWE night|
|---|---:|---:|---:|---:|---:|
|Dec 9 16Z|24 / 17|23 / 1 / 0|16 / 1 / 0|24 / 0 / 0|17 / 0 / 0|
|Dec 30 15Z|23 / 16|19 / 3 / 1|12 / 3 / 1|21 / 1 / 1|14 / 1 / 1|

**How to audit the counts.** For the Dec 30 editions the inclusive byte ranges below identify exactly which excerpts were used. These are mutable files. Check Content-Range, ETag and size before comparison. Stop on 200 instead of 206 or changed edition. No bulk fallback. The Dec 29 header probes and Dec 30 small locating ranges were for offsets only.

|Table|ETag / total bytes|Header / Dec 9 / Dec 30 ranges|Zero-based column|
|---|---|---|---:|
|[SD](https://www.env.gov.bc.ca/wsd/data_searches/snow/asws/data/SD.csv)|`1338bb-663da8f82d380` / 1,259,707|0–3499 / 902000–936999 / 1239707–1259706|60|
|[SW](https://www.env.gov.bc.ca/wsd/data_searches/snow/asws/data/SW.csv)|`c0836-663da9189a000` / 788,534|0–3499 / 547000–571999 / 775534–788533|63|

Parse the first header line as CSV, locate `2D14P Redfish Creek` independently. Skip the initial fragment of each data range. Take complete rows with header width and unique DATE(UTC) minute labels. Generate each expected hour in (start,end], count absent keys, empty station cells and numeric cells separately. Reject unexpected nonnumeric cells. Never difference these counts into snow. Hourly labels do not establish within-hour sensor support. Ultrasonic depth integrates settling, melt and redistribution. Pillow SWE is stored water. Reset-aware cumulative gauge differences would give precipitation water with phase and catch uncertainty. Neither pack series measures new board depth.

## Federal checks · foothill proxy and valley context

- **Nelson Rixen Creek 114EMDM** (49.51233, −117.39881, 760 m). [Prior GeoMet evidence](../mountain-verification/snowfall.md) showed daily inventory July 1990–Dec 5, 2026, no hourly series, 29/29 populated TOTAL_SNOW dates Feb 1–Mar 1, 2026 with six traces. That inventory end is a prior snapshot. [Station lookup](https://api.weather.gc.ca/collections/climate-stations/items?CLIMATE_IDENTIFIER=114EMDM&limit=1&f=json) unavailable in the web tool Dec 30. [December month query](https://api.weather.gc.ca/collections/climate-daily/items?CLIMATE_IDENTIFIER=114EMDM&LOCAL_YEAR=2026&LOCAL_MONTH=12&limit=31&f=json) Dec 29 and [bounded Dec 8–30 selection](https://api.weather.gc.ca/collections/climate-daily/items?CLIMATE_IDENTIFIER=114EMDM&datetime=2026-12-08T00:00:00Z/2026-12-30T23:59:59Z&limit=23&f=json) Dec 30 returned HTTP 503. [Historical search](https://climate.weather.gc.ca/historical_data/search_historic_data_e.html) and [MSC daily directory](https://dd.weather.gc.ca/today/climate/observations/daily/csv/) also 503 Dec 29. **Both dates unknown**. A blocked or failed request establishes no absence.
- [ECCC daily guide](https://www.canada.ca/en/environment-climate-change/services/climate-change/canadian-centre-climate-services/display-download/technical-documentation-daily-data.html) and [MSC documentation](https://eccc-msc.github.io/open-data/en/msc-data/climate_obs/readme_climateobs-datamart/) checked Dec 29–30. A non-hourly precipitation day can end next morning or follow the calendar at once-daily stations. Seek dated inspection and observer metadata, actual reset/read exceptions and time convention before assigning UTC. Preserve LOCAL_DATE, TOTAL_SNOW in cm and its flag, distinguish trace from zero, exclude missing/suspect, separate estimates and revisions. Never select the closest clock to the forecast. Even then this is an independent foothill study.
- [Earlier Nelson CS evidence](../mountain-verification/snowfall.md) at 534.9 m, 1145M29, showed 0/29 fresh snow but 29/29 precipitation. Snow on ground is a state. No December refresh claimed. ECCC Kootenay Pass 1144413 ended in 1989. [US NOAA daily summaries API](https://www.ncei.noaa.gov/support/access-data-service-api-user-documentation) Dec 30 exploratory [candidate Rixen ID query](https://www.ncei.noaa.gov/access/services/data/v1?dataset=daily-summaries&stations=CA00114EMDM&startDate=2026-12-08&endDate=2026-12-30&dataTypes=SNOW,SNWD,PRCP&includeAttributes=true&includeStationName=true&includeStationLocation=true&units=metric&format=json) returned 200 empty and [station detail](https://www.ncei.noaa.gov/cdo-web/datasets/GHCND/stations/GHCND:CA00114EMDM/detail) 404. Crosswalk unverified. No inference about ECCC coverage or independent replication.

## Rights by release

Checked Dec 29–30. Access, permitted analysis, durable copies and backup each need a decision. No new store or backup authorized here.

|Source|Access and analysis|Retention, encrypted backup and restore|
|---|---|---|
|Resort, professional exchanges, third-party summaries|See [resort review](whitewater.md). No blanket permission for historical use.|Hold all study copies and derived retention pending express review.|
|BC Weather Archive, PCIC, Avalanche Canada|Monthly BC research CSV option. [Sharing policy](https://avalanche.ca/data-sharing-policy) invites API exploration. [Developer terms](https://avalanche.ca/developers/terms) not readable in the checked text. No generalized grant inferred from public station access, provincial ownership or prior bulletin permission.|Confirm each holder's terms for automation, frequency, normalization, analysis beyond exploration, reuse, storage, backup, display and redistribution. No recurring access.|
|BC catalogue ASWS releases|Listed exports under [OGL-BC](https://pub.data.gov.bc.ca/license/OGL-vbc2.0.pdf), indexed licence text checked Dec 30 after current HTML 503. Credited copy and analysis supported.|Perpetual copy grant supports private retained and encrypted recovery copies subject to applicable edition, exceptions and notices. No extension assumed to separate station CSV, other rights or unlimited traffic.|
|MSC licensed releases|[End-use licence v2.1.1](https://eccc-msc.github.io/open-data/en/licence/) permits attributed use and modification of covered climate data. Check originator and product notices separately.|Perpetual grant supports copies including private encrypted recovery subject to terms. No extrapolation to separately licensed portal products, third-party rights or personal information.|

Contains information licensed under the Open Government License – British Columbia. Data Source: Environment and Climate Change Canada. Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. Calculations and judgments are ours. No endorsement implied.
