# Regional mountain temperature verification

## Sources and eligibility

| Site | Identity, access and observation support |
| --- | --- |
| Redfish Creek | B.C. ASWS **2D14P**, 49.69008° N, 117.08650° W, **2,100 m** in the current station metadata. An older reference uses 2,104 m. The historical hourly temperature table explicitly labels its axis `DATE(UTC)`, its variable is air temperature in °C and the network collects hourly, transmitting via GOES. The averaging or scan support remains undocumented for this sensor. The historical export has no per-value grade or QC column. The separate current station CSV labels populated temperature grades `Undefined` in the checked sample. This is a plausibility-screened comparison against published observations with unreported QA. The B.C. catalogue applies the Open Government Licence – British Columbia to the archived TA resource. Attribution belongs to the Province of British Columbia and any named data providers. [Archived catalogue](https://open.canada.ca/data/en/dataset/5e7acd31-b242-4f09-8a64-000af872d68f) · [Station metadata](https://www.env.gov.bc.ca/wsd/data_searches/snow/asws/data/SnowAll/2D14P.csv) · [Licence](https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc) |
| Southridge | B.C. transportation station **31321**, Avalanche Canada **22 / STHRDG**, 49.41778° N, 117.16111° W, **1,990 m**. The exposed ridge is about 3 km from the provisional Lodge location. B.C. Weather Archive explicitly supports private CSV downloads for research. The normal monthly workflow returned February 2026. PR #29's independent 24-hour same-sensor overlap supports UTC−8 for this month (24/24 within 0.05°C versus 2/24 at UTC−7). Parse `PRES TEMP` in °C, which RWIS describes as top-of-hour air temperature from a shielded thermistor. `RAW` and `ST` are row types. Blank and −99 indicate missing or invalid data. No per-value grade was exposed. The one-month alignment supplies limited evidence about other months or clock changes. Permission for recurring caching, private display, redistribution and backup retention remains unresolved. [Archive](https://wa.th.gov.bc.ca/) · [RWIS data definitions](https://www.th.gov.bc.ca/RWIS/dataDef.htm) · [Station](https://avalanche.ca/weather/stations/22) · [Prior UTC check](../winter-verification/mountain-stations.md) |
| Nelson CS | ECCC **1145M29 / 6839**, 49.491389° N, 117.305278° W, **534.9 m**. Reused the previously qualified Climate Hourly contract, exact `UTC_DATE` and unflagged finite Celsius observations. [GeoMet](https://api.weather.gc.ca/collections/climate-hourly) · [ECCC terms](https://eccc-msc.github.io/open-data/licence/readme_en/) |

Redfish Creek represents a separate basin about 28 km from the Lodge. Southridge represents exposed ridge terrain. Both compare regional model performance at their own station positions and elevations. The existing Whitewater Lodge, Summit Top and snowfall plot each require their own observations and identity for direct verification.

## February 2026 results

The [fixed plan](february.json) was committed before model values arrived. It includes all 672 hours in February UTC and three previously observation-selected Nelson windows for suspected cold pooling, rapid warming and rapid cooling. Rapid cooling is clipped to February 28 23Z for the common UTC study boundary. The other 536 hours provide monthly context. This month was chosen for shared retrospective availability and the Southridge clock evidence. It is a pilot with serially correlated hours.

Six Open-Meteo Previous Runs queries covered three sites and two models. The model requests explicitly supplied each station’s latitude, longitude and adjusted elevation. The responses each had 672 UTC hours and finite Celsius values for nominal day 1. Initialization and operational publication time are unknown for this product. Returned grid locations are distinct from station locations. [Previous Runs](https://open-meteo.com/en/docs/previous-runs-api) · [Terms](https://open-meteo.com/en/terms)

| Site | IFS returned latitude, longitude | HRDPS returned latitude, longitude | Returned adjustment |
| --- | --- | --- | ---: |
| Redfish Creek | 49.73638, −117.14038 | 49.68299, −117.07855 | 2,100 m |
| Southridge | 49.45518, −117.10843 | 49.43410, −117.13471 | 1,990 m |
| Nelson CS | 49.52548, −117.31035 | 49.49755, −117.31088 | 534.9 m |

Common pairs require both forecasts and an eligible observation. Southridge had eight uncovered UTC targets at the start because its local-month CSV begins at 08Z, and four missing temperatures. Redfish and Nelson covered all targets. Signed bias is forecast minus observed. All errors are °C.

| Site | Common hours | IFS bias / MAE / RMSE | HRDPS bias / MAE / RMSE | Equal weight bias / MAE / RMSE |
| --- | ---: | ---: | ---: | ---: |
| Redfish Creek | 672 / 672 | −1.71 / 1.83 / 2.22 | −1.40 / 1.71 / 2.28 | −1.55 / 1.67 / 2.10 |
| Southridge | 660 / 672 | −0.49 / 1.53 / 1.96 | −0.23 / 1.36 / 1.82 | −0.36 / 1.25 / 1.68 |
| Nelson CS | 672 / 672 | −0.27 / 2.00 / 2.53 | +0.65 / 1.50 / 1.92 | +0.19 / 1.53 / 1.95 |

| Event | Redfish MAE IFS / HRDPS / equal | Southridge MAE IFS / HRDPS / equal | Nelson MAE IFS / HRDPS / equal |
| --- | ---: | ---: | ---: |
| Feb 11–13 suspected pooling (48 h) | 1.41 / 2.01 / 1.66 | 1.95 / 1.73 / 1.79 | 1.86 / 2.79 / 1.56 |
| Feb 23–25 rapid warming (48 h) | 2.72 / 1.79 / 2.21 | 1.49 / 0.94 / 1.11 | 1.87 / 1.29 / 1.34 |
| Feb 27–28 rapid cooling (40 h, 36 Southridge) | 2.68 / 1.04 / 1.80 | 0.90 / 0.72 / 0.64 | 1.84 / 1.97 / 1.53 |

The equal-weight mean had the lowest February MAE at both mountain sites. Redfish’s cold bias persisted after averaging. HRDPS led at both mountain sites during rapid warming and at Redfish during rapid cooling. The Nelson result adds a separate month view within the same winter studied in PR #29. Event and site dependence, ungraded mountain observations and limited retrospective provenance leave model weighting premature.

## Inversions and surface transects

Join independently timed observations at exact UTC hours. Define a diagnostic positive contrast when the mountain air is at least **1°C warmer than Nelson CS**. Requiring a margin reduces borderline sign changes; it does not resolve terrain or observation-support differences. In the suspected pooling event there were zero positive contrasts at either mountain site. HRDPS had a warm Nelson bias (+2.78°C), cold mountain biases (−2.01°C Redfish, −1.34°C Southridge) and greater MAE for the mountain-minus-valley contrast than IFS (4.78 vs 2.26°C at Redfish, 4.19 vs 1.62°C at Southridge). This event probes cold-air pooling at valley level; the end-point samples cannot rule out an inversion confined below the ridges.

Across February, Redfish recorded **7/672** positive-contrast hours over two UTC dates and Southridge **1/660**. All three guidance variants missed those observed hours and produced zero false alarms at this threshold in this sample. The two sites' positive-contrast hours did not coincide. Over all common hours, contrast MAE (IFS / HRDPS / equal) was **2.43 / 2.59 / 2.25°C** for Redfish and **1.99 / 2.07 / 1.81°C** for Southridge. Observed opposite signs occurred on 457 Redfish–Nelson hours and 455 Southridge–Nelson hours. They demonstrate frequent surface-temperature bracketing over a large height and terrain separation. A bracket indicates opposing signs at two sites. Keep the full elevation interval and independent times, without assigning it to the resort or assuming a monotonic surface temperature profile. A denser, independently timed intermediate site could test the valley-pool shape in a separate study. [Hall Creek qualifications](../forecast-intelligence-followup/stations.md#hall-creek-roadside-air-temperature)

## Reproduction and request budget

- B.C. archive metadata check, header, tail, eight 2,048-byte locating ranges and one 520,000-byte range. The temperature ranges transferred **560,960 bytes**, from a server representation of 85,916,753 bytes with ETag `"51efc51-661e3ceaa4640"`. One Southridge monthly year listing and one public workflow CSV (65,402 bytes). One current Redfish station CSV established station metadata. One ECCC Climate Hourly February export was padded and filtered back to UTC bounds. The six forecast requests had one variable each and introduced no schedule.
- Use the byte ranges and commands in the [analysis guide](../../analysis/README.md#regional-mountain-temperature-study). Retain exact edition, UTC retrieval and grid metadata in private scratch. This comparison used the open Redfish historical release and the provincial one-month research download. Keep Southridge raw observations and detailed reports ephemeral. Keep both sites' raw records and cases outside Git.
