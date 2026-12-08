# Redfish Creek regional snowpack

## Source and qualification

The Province lists active Redfish Creek **2D14P**, operated by ENV at **49.69008° N, 117.08650° W and 2,100 m**. An older reference reports 2,104 m. Redfish is a separate basin roughly 28 km from the provisional Lodge coordinates. The Province's network description gives hourly GOES reporting, hydrostatic snow pillows for SWE and overhead ultrasonic ranging referenced to a summer zero for depth. It also describes secondary sensors at some sites. The public inventory and hourly exports identify the station and primary fields, with no verified Redfish instrument model, configuration, relocation, calibration or replacement history. Treat the 4 m discrepancy as unresolved metadata. The large SWE coverage improvement around 2015–16 and the later depth coverage decline merit segmentation checks before any trend analysis. They establish changes in data availability. [Station inventory](https://www2.gov.bc.ca/gov/content/environment/air-land-water/water/water-science-data/water-data-tools/snow-survey-data/automated-snow-weather-stations-list) · [Network methods](https://www2.gov.bc.ca/gov/content/environment/air-land-water/water/water-science-data/water-data-tools/snow-survey-data/automated-snow-weather-stations) · [Earlier metadata comparison](../mountain-verification/temperature.md)

The provincial catalogue licenses the listed current and archived hourly exports under the Open Government Licence – British Columbia. Credit the Province and any identified data provider, link the licence and identify computed summaries. The hourly archive resource description still states a 2011–16 range. The inspected tables have station columns and explicit `DATE(UTC)` labels from October 2003 through September 2026. Depth is cm and SWE is mm of water in the standing pack. Sampling/averaging support within the hour is undocumented. The older daily product describes SWE as the value at the end of the climatological observing day, 08:00 standard time the next day, with codes including E estimated, R revised, L missing 08:00 measurement, A subsequently available and M missing. Those are daily codes. This study uses the hourly archive only and does not splice daily and hourly values. [Hourly and daily catalogue](https://catalogue.data.gov.bc.ca/dataset/archive-automated-snow-weather-station-data) · [Current-season catalogue](https://catalogue.data.gov.bc.ca/dataset/current-season-automated-snow-weather-station-data) · [Licence](https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc)

The hourly tables carry no per-value QA, edits or version flags. Blanks are missing, zero is a published numeric reading, and no negative or non-numeric nonblank Redfish values occurred in these editions. The separate rolling station export matched **47/47** exact-hour values for each snow variable to the licensed current tables. Both fields were `Undefined` grade for all 47 rows. Use that export for bounded qualification only. Its independent licence/cadence and the meaning of the grade for operational use remain open. All numeric results below are screening-level descriptions of published values with unreported QA. The input digests identify editions and support future revision checks. A changed value under the same UTC label needs an edition-aware comparison and a retained original. Two follow-up checks returned the same current editions, byte-for-byte, with 1,637/1,637 unchanged hourly labels per table. This checks repeatability within an edition. The historical catalogue does not expose an hourly revision ledger. The inventory's station-specific Data Access link returned no usable metadata in the bounded check. [Station export](https://www.env.gov.bc.ca/wsd/data_searches/snow/asws/data/SnowAll/2D14P.csv) · [Earlier rights review](../../DATA_SOURCES.md#redfish-creek)

## Coverage and reference

Archived coverage uses the full expected clock grid from Oct 1, 2003 through Sep 30, 2026, including the years before depth began. A blank station field and a missing table row are counted separately. The current window starts Oct 1, 2026 and ends at the selected sample on Dec 8 00Z. The files extended to Dec 8 04Z, with the last numeric Redfish fields at 03Z.

| Metric | First numeric UTC | Numeric historical hours | Blank / absent hours | Numeric at 00Z, history | Numeric at 00Z, current |
| --- | --- | ---: | ---: | ---: | ---: |
| Depth | 2004-11-17 05Z | 168,802/201,624 (83.7%) | 32,558 / 264 | 7,152/8,401 (85.1%) | 67/69 |
| SWE | 2003-10-01 09Z | 178,386/201,624 (88.5%) | 22,964 / 274 | 7,475/8,401 (89.0%) | 69/69 |

Reference **2005–06 through 2024–25**, 20 completed Oct–Sep water years after both fields began, reserves the most recent completed season as an independent comparator. Use the same **00:00 UTC** observation for each calendar date, with an equal contribution from each available year. This is a reproducible evening snapshot in B.C. civil time. Label the UTC timestamp in retrospective results. The calendar-date method uses linear empirical p10 and p90 (index `(n−1) × q`), median and arithmetic mean with at least 10 valid years. Suppress reference ratios when the denominator is zero or coverage is insufficient. Feb 29 stands alone and fails the 10-year threshold. Allow no borrowing from adjacent dates or partial days. The percent of median and percent of mean are value ratios and have no percentile interpretation.

SWE missingness is strongly seasonal before water year 2016–17. In the first 11 reference years, August had **107/341** and September **56/330** numeric 00Z samples. In the last nine years those months had **278/279** and **266/270**. Depth availability decreased at some times. It had **331/341** January samples in the first 11 years and **245/279** in the last nine. Missingness can bias date quantiles when seasons or parts of seasons are underrepresented. A shorter 2016–17 through 2024–25 sensitivity reference, requiring seven of nine years, gives Dec 8 medians of **129 cm** and **420 mm**, or **67%** and **54%** for the current sample. Both values remain below the shorter reference's p10. Keep the longer period and show date-specific counts and the sensitivity finding when reviewing norms. This is a station reference period.

## Representative aggregate results

| 00Z calendar date | Depth p10 / median / p90 (cm) | Depth n | SWE p10 / median / p90 (mm) | SWE n |
| --- | ---: | ---: | ---: | ---: |
| Nov 1 | 17.5 / 42.5 / 77.3 | 18 | 58.3 / 93 / 186.3 | 20 |
| Dec 8 | 106.6 / 139 / 197.4 | 19 | 286 / 437 / 572.4 | 19 |
| Jan 1 | 172 / 202.5 / 272 | 16 | 398.6 / 641.5 / 724.1 | 20 |
| Mar 1 | 239.5 / 323 / 351.1 | 18 | 901 / 1,068 / 1,243.9 | 20 |
| Apr 1 | 260.1 / 348 / 416.5 | 18 | 1,109.2 / 1,379 / 1,606.1 | 20 |
| May 1 | 240.6 / 292 / 380.1 | 18 | 1,160.3 / 1,501 / 1,778.3 | 20 |
| Jun 1 | 128.7 / 192 / 326.2 | 20 | 837.2 / 1,208.5 / 1,714.2 | 20 |
| Jul 1 | 2.7 / 39 / 212.2 | 20 | 2.4 / 368 / 1,172.4 | 19 |

The representative curve builds through winter. By May 1 median depth is already below its April 1 value while median SWE is higher. The studies can detect seasonal storage and melt differences in the population of measured pack states. The depth and SWE samples have potentially different contributing years. In 2025–26 the highest sampled daily depth occurred in March, the highest sampled daily SWE in April, and each series first recorded seven consecutive post-peak zeros starting from late June or early July. Gaps can obscure an actual peak or earlier melt-out. Do not use these dates as exact phenological thresholds. Depth is affected by settlement, wind redistribution, melt and changing load. Neither depth nor SWE change supplies independent fresh snowfall.

| Dec 8 00Z comparison | Depth | SWE |
| --- | ---: | ---: |
| 2026–27, as of Dec 8 | 86 cm | 227 mm |
| Percent of same-date 20-year median | 62% | 52% |
| Percent of same-date mean (152.4 cm / 441.7 mm) | 56% | 51% |
| Previous season, 2025–26 outside reference | 95 cm | 322 mm |
| 2024–25 within reference | 129 cm | 422 mm |
| 2023–24 within reference | 101 cm | 290 mm |

Both current measures fall below the reference p10. The sample describes Redfish Creek's pack. Whitewater's reported base depth belongs to its own Summit snow plot at 1,950 m. Preserve both identities and their independent observation times.

## Additional stations

| Candidate | Result using the same editions and Dec 8 UTC reference | Recommendation |
| --- | --- | --- |
| Gray Creek Upper, **2D10P**, ENV, **1,930 m**, ~40 km from Lodge | Archive fields first populated in 2020. Dec 8 had only **4/20 depth** and **5/20 SWE** reference seasons. Current-season 00Z coverage **68/69 depth**, **69/69 SWE**. | Best complementary field study here for a nearer elevation and an east-side basin. Compare overlapping storm and melt evolution with Redfish, with station-specific QA. Hold off on a long-reference percentage or regional blend. |
| Moyie Mountain, **2C10P**, BC Hydro, **1,835 m**, ~102 km from Lodge | Dec 8 coverage **16/20 depth**, **19/20 SWE**. At **52%** of depth median and **45%** of SWE median, it also shows a below-p10 pack in the farther southeastern basin. | An independent broader-region sensitivity check. The distance, elevation and exposure reduce relevance to the resort. Verify source notices and current clock support separately. |

An exploratory **five-winter** SWE check used Jan–Jun 00Z observations in 2021–22 through 2025–26. For each held-out winter/date, compute each site's departure from its own same-date median of the other four winters. Require at least three other winters with data and baselines >50 mm at both sites. Redfish vs Gray had **833** common daily anomalies, pooled Pearson **r = 0.55**. Redfish vs Moyie had **632** and **r = 0.38**. Median common-date SWE anomalies in 2025–26 were **+45% Redfish vs +7% Gray** and **+47% Redfish vs +20% Moyie** on the separate pair supports. Serially correlated days and short baselines make these descriptive similarities. The differences argue for checking a second basin when regional conclusions matter. No direct Whitewater reference is available to quantify improved representation at the resort. Keep Redfish primary and Gray a candidate secondary context series. Study independent storms and melt events with effective-dated metadata before proposing a regional blend. A licensed manual snow course can cross-check monthly pack states after matching site identity and date support. [Station inventory](https://www2.gov.bc.ca/gov/content/environment/air-land-water/water/water-science-data/water-data-tools/snow-survey-data/automated-snow-weather-stations-list) · [Manual survey catalogue](https://catalogue.data.gov.bc.ca/dataset/archive-manual-snow-survey-data)

## Reproduction and source editions

Use the offline [analysis procedure](../../analysis/README.md#regional-snowpack) and save outputs alongside private input editions. The initial run transferred 103,398,556 CSV body bytes across four complete network tables. One HEAD per table and one additional archived daily SWE HEAD verified response caps and candidate access. Current tables were rechecked twice for edition comparison. Catalogue metadata, network/inventory pages and three short station CSVs provided source context. Archive and current files refer to different water years and have no hourly overlap to test archive processing revisions.

| File | Initial Last-Modified (UTC) | ETag | Bytes |
| --- | --- | --- | ---: |
| SD_Archive.csv | Dec 5 12:21:17 | `"299bbd3-661e207862940"` | 43,629,523 |
| SW_Archive.csv | Dec 5 11:35:40 | `"37a0d70-661e16462db00"` | 58,330,480 |
| SD.csv | Dec 8 04:14:50 | `"db95d-66217955e0280"` | 899,421 |
| SW.csv | Dec 8 04:15:04 | `"839fc-662179633a200"` | 539,132 |
