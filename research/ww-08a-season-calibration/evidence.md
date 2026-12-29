# Two winter experiments · 29 December 2026 UTC

Derived calculations using [Open-Meteo](https://open-meteo.com/en/license) (ECMWF and Environment and Climate Change Canada), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Contains information licenced under the [Data Server End-use Licence of Environment and Climate Change Canada](https://eccc-msc.github.io/open-data/en/licence/). Calculations, scenarios and interpretations are ours. All times below UTC unless marked local. No raw series saved. Data editions can change.

## A. Can we recover the same storm at equal initialization?

Selected the known [December disagreement](../snowfall-attribution/events.md) deliberately to revisit the missing IFS run. This is a mechanism test with selection on disagreement. The default-versus-nearest control followed inspection of the default cells. No random storm sample or accuracy inference.

[Single Runs](https://open-meteo.com/en/docs/single-runs-api), run 2026-12-08 00Z, +0…48 hourly, both explicitly named models, GMT. Assert 49 aligned labels and discard initialization from sums. The first point mirrors the service coordinates and default cell policy. Second changes only requested height. Third changes horizontal location to Southridge latitude/longitude **at artificial 1,950 m**, holding height constant. Neither experiment locates the Summit plot. All 12 point responses had 48/48 complete accumulation hours. Across 576 point-hours including duplicates the maximum absolute difference between snowfall cm and 0.7 × solid mm rounded to five decimal places was zero.

|Model, selection, point|Returned centre north, east signed|+1…48 precip / solid mm|+1…48 snow cm|+6…47 cm|09–09 cm|16–09 cm|
|---|---|---:|---:|---:|---:|---:|
|IFS default all three and nearest both Lodge heights|49.45518, −117.10843|18.7 / 16.5|11.55|9.94|5.95|1.68|
|IFS nearest south control|49.384884, −117.21651|18.5 / 16.2|11.34|9.66|5.46|1.40|
|HRDPS default Lodge 1630|49.433323, −117.16919|26.6 / 26.6|18.62|16.66|12.46|6.79|
|HRDPS default both 1950 and nearest both Lodge heights|49.43410, −117.134705|30.2 / 30.2|21.14|19.04|13.93|7.84|
|HRDPS nearest south control|49.410843, −117.16797|25.6 / 25.6|17.92|16.24|12.32|6.09|

For Dec 9 opening (16Z), local 09–09 uses ends +17…40 and 16–09 uses +24…40. Default Lodge means are 9.205 and 4.235 cm. HRDPS alone crosses 10 and 5 cm respectively. In the nearest variant the daily mean is 9.94 cm, still below 10. Default 24 h spread 6.51 cm includes 5.95 versus 12.46, satisfying the renderer's half-of-high split. Overnight spread 5.11 cm also splits. The high daily value includes 5.67 cm before 16:00. Treating it all as overnight would misstate the decision.

At fixed nearest Lodge cell, raising height by 320 m cooled the +1…48 extrema from −6.9…−1.7 to −9.0…−3.8°C (IFS) and −8.8…−3.2 to −10.9…−5.3°C (HRDPS). Neither storm total changed. With default selection HRDPS moved cells and gained 2.52 cm. Do not call this an observed elevation gradient. In the earlier +6…47 comparison, nearest HRDPS 19.04 reproduces exactly. Replacing rolling IFS 8.26 with requested 00Z IFS 9.94 reduces the gap from 10.78 to 9.10 cm. Using default for both gives 6.72 cm. In that default window HRDPS water 23.8 versus IFS 16.4, solid 23.8 versus 14.2. The difference closes as 0.7 × (7.4 more total water + 2.2 less nonsolid water). This accounting identity differs from the earlier hourly symmetric attribution. No claim that a specific model cycle reached the dashboard.

## B. What can unknown report timing explain at Rixen Creek?

Reused the [Dec 7 published ECCC counts](../mountain-verification/snowfall.md) for 29 report dates Feb 1–Mar 1 2026 inclusive, including six trace flags. At ≥5/10/15/20 cm there were 2/1/1/0 positive reports. These nested counts imply at least 20 cm reported if the daily amounts are disjoint and valid. Edition and exact schedule could not be reverified. The observation study already exposed the counts, so this is exploratory.

[Previous Runs](https://open-meteo.com/en/docs/previous-runs-api) nominal day 1, Jan 31 through Mar 2 inclusive, explicit station elevation. Both supplied 744/744 hourly bins. We tested calendar midnight at end of date D and next morning 06, 07, 08, 09 local standard (UTC−8). These are hypotheses per the [daily guide](https://www.canada.ca/en/environment-climate-change/services/climate-change/canadian-centre-climate-services/display-download/technical-documentation-daily-data.html). For D Feb 1 at next morning 08, sum bins ending Feb 1 17Z through Feb 2 16Z. Never choose the best-fitting clock.

|Forecast at 760 m|29-day sum cm under each of five clocks|Days ≥5 in each scenario|Maximum over **all** contiguous 24 h in padded same-cell check|
|---|---:|---:|---:|
|IFS|5.95|0|2.73 cm|
|HRDPS|0.49|0|0.49 cm|
|Arithmetic mean|3.22|0|≤1.61 cm by linearity|

If counts and daily support match, for n labels, p predicted and o observed positives, hits lie in [max(0,p+o−n), min(p,o)]. Subtract from p and o for false alarms and misses. Here p=0 even at 5. Under **each hypothesized alignment** the counts would force two 5 cm misses and one each at 10 and 15, zero false alarms. These are conditional count bounds. No qualified observed pairs, exact-time score, storm attribution, prospective decision or Whitewater inference. Even perfect alignment cannot make the two signals reach 5 with a fixed 24 h cut in the control. Longer missed resets, wrong labels, trace/quality issues and changed editions remain possible.

### Follow-up control after seeing low totals

Requested the actual returned centres with nearest selection, pairing station height and elevation=nan (disable point downscaling). Matched 744 timestamps per series and identical hourly precipitation within model. The 760 m sums reproduce the original screen. This tests processing sensitivity, without establishing which phase was correct.

|Centre|Grid m|Water mm, calendar-day support|Snow cm at grid → 760 m, next morning 08 support|Max rolling 24 h grid cm|Grid days ≥5/10/15 at 08|Hourly reductions / increases across 744|
|---|---:|---:|---:|---:|---:|---:|
|IFS 49.525482, −117.46553|1101|60.1|36.26 → 5.95|12.60|1/1/0|110/0|
|HRDPS 49.495014, −117.41443|863|49.6|25.27 → 0.49|8.54|2/0/0|60/0|

Every reduction went to zero at adjusted air ≥0°C. HRDPS is only 103 m above target, close to the code's >100 m condition. The water totals use midnight boundaries, so do **not** divide the displayed snow by that water. The grid controls at different elevations cannot replace station forecasts. The contrast motivates preserving water and both temperature contexts when diagnosing joint misses. A density multiplier cannot recover zeroed hours.

## Reproduction and failure ledger

Offline from this directory, Python 3.12, standard library and existing repo modules. Run `PYTHONPATH=../.. python -B -m unittest -v`. From repository root run `python -B -m unittest analysis.test_mountain_research analysis.test_atmosphere analysis.test_snowfall_drivers analysis.test_snowfall_attribution`. Six and 31 pass. First edge test confused next-day 08 local with midnight. Corrected expected inclusive indices to 41…64 and 713…736 and corrected water output label (33…728 is midnight). No change to sampled sums. Synthetic only for ruler, timing, selection, scoring and calibration. No UI changes or UI testing.

Only for a separately chosen manual public recheck within [source limits](sources.md), from here, one command per study. No credentials. Review printed URLs and cells, stop on errors, unexpected metadata or limits. The scripts have no scheduler, retries or file output. They print aggregates and retrieval UTC, not archived payloads. [sample.py](sample.py) encodes exact requests and reuses [point_series](../../analysis/snowfall_attribution.py). [control.py](control.py) uses observed cell coordinates. Compare editions before interpreting deviations.

```sh
PYTHONPATH=../.. python -B sample.py december
python -B sample.py rixen
python -B control.py
```

- Dec 29 15:46:03 IFS default schema check 6,968 bytes. 15:46:29 default IFS/HRDPS 6,969/6,976. 15:46:44 nearest 6,968/6,976. 15:47:40–41 Rixen 18,138 each. 15:48:12–13 controls 50,939/50,503. All nine HTTP 200, body bytes before parsing. Reproduction omits redundant schema check. Request count differs from provider-weighted calls.
- Three HTTP 503 responses from [Climate Daily items](https://api.weather.gc.ca/collections/climate-daily/items) at 15:45:50, 15:46:45, 15:47:10. No current rows. All GET with CLIMATE_IDENTIFIER=114EMDM, limit=30, f=json. First datetime=2026-02-01T00:00:00Z/2026-02-28T23:59:59Z, second added properties=CLIMATE_IDENTIFIER,LOCAL_DATE,TOTAL_SNOW,TOTAL_SNOW_FLAG,TOTAL_PRECIPITATION,TOTAL_PRECIPITATION_FLAG, third replaced datetime with LOCAL_YEAR=2026 and LOCAL_MONTH=2. These February-only probes were for schema and flags. A future paired test must include Mar 1 too. Stopped without automated retries. No assertion of a general outage.
