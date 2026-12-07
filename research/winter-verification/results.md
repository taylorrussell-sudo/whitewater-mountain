# Retrospective Nelson winter results

## Design fixed before forecast retrieval

Six public ECCC Climate Hourly requests covered December–February from the 2024–25 and 2025–26 winters. The narrow GeoJSON projection kept the bodies to **1.84 MB** in total. Use the UTC axis for matching and Nelson local midnight (08Z during both screened winters) as candidate boundaries. Retain only whole 48-hour candidates with complete QC-eligible temperature records. The twelve target windows, six per winter, and three selected Single Runs initializations were committed before pulling forecast data in `b81d556`. That [study plan](study.json) identifies exact half-open UTC windows. [ECCC hourly product](https://api.weather.gc.ca/collections/climate-hourly) · [Hourly documentation and flags](https://www.canada.ca/en/environment-climate-change/services/climate-change/canadian-centre-climate-services/display-download/technical-documentation-hourly-data.html)

Within each winter, select the best non-overlapping candidate in the order below, with ties going to the earliest window. These are **observation-conditioned diagnostic events**. Selection did not use forecasts or forecast errors.

| Order | Diagnostic regime and selection |
| --- | --- |
| 1 | **Sustained cold.** Lowest 48-hour mean among windows with at least 24 hours at or below −5°C. |
| 2 | **Suspected cold pooling.** Largest drop from first-day 13–16 local to second-day 03–07. Require at least 5°C cooling and at least 5°C recovery to the second-day 12–17 maximum, wind ≤5 km/h at 03–07, and zero recorded precipitation from first-day 22:00 through the second-day 07:00 observation. This is a calm low-level proxy. Temperature at a second elevation or upper-air observations would be needed to establish an inversion. |
| 3–4 | **Rapid warming and cooling.** Largest six-hour rise and largest six-hour fall anywhere in the window, each at least 5°C. |
| 5 | **Mixed winter weather.** Largest reported precipitation total among windows with positive hourly precipitation at both above-freezing and at/below-freezing observed air temperatures. Precipitation type was unverified. |
| 6 | **Near-freezing transition.** Most hours in [−1,+1]°C, with observed values on both sides of 0°C. |

Selected starts (two days per window, at 08Z):

| Regime | 2024–25 | 2025–26 |
| --- | --- | --- |
| Sustained cold | Feb 11 | Jan 25 |
| Suspected cold pooling | Feb 27 | Feb 11 |
| Rapid warming | Feb 17 | Feb 23 |
| Rapid cooling | Jan 23 | Feb 27 |
| Mixed winter weather | Jan 31 | Jan 2 |
| Near-freezing transition | Dec 6, 2024 | Dec 31, 2025 |

## Forecast and observation coverage

**Previous Runs first.** Twelve calls requested one site and one field, `temperature_2m_previous_day1`, one model per monthly period. Each model/provider response used the same 534.9 m adjusted Nelson location as the current point-forecast contract, a UTC valid axis and degrees Celsius. These are nominal 24-hour offsets. Exact initialization and actual upstream publication time remain unknown. Check coverage by populated values rather than by successful HTTP status. The February requests include March 1 UTC to cover the final February local night. [Previous Runs](https://open-meteo.com/en/docs/previous-runs-api) · [Access terms](https://open-meteo.com/en/terms)

| UTC coverage exercised | IFS finite values | HRDPS finite values |
| --- | ---: | ---: |
| Dec 2024 / Jan 2025 / Feb 2025 + Mar 1 | 0/744 · 0/744 · 0/696 | 744/744 · 744/744 · 696/696 |
| Dec 2025 / Jan 2026 / Feb 2026 + Mar 1 | 744/744 · 744/744 · 696/696 | 744/744 · 744/744 · 696/696 |

Both winters had **288/288 eligible observations** in the preselected targets. IFS and HRDPS paired on **0/288** in 2024–25 and **288/288** in 2025–26, for 50% coverage over the combined target set. HRDPS-only hours in 2024–25 cannot support a fair skill comparison with IFS. Coverage outside the tested UTC intervals remains open.

**Selective Single Runs.** Six calls tested both models at Feb 11, 2025, Jan 25, 2026 and Feb 11, 2026, all initialized at 12Z. IFS returned 36/36 UTC values in each run aligned to the exact initialization. HRDPS returned the documented run-unavailable HTTP 400 on all three. The public Single Runs docs put non-IFS archive coverage later than these windows. Consequently there were **zero common pairs** at the exact 6-, 12- or 24-hour leads. Earlier December research proved both models can return Single Runs for some later dates. Keep retrospective exact leads separate from nominal Previous Runs offsets and from operational retrieval cutoffs. [Single Runs](https://open-meteo.com/en/docs/single-runs-api) · [Earlier boundary probes](../forecast-verification/backfill.md)

## Common-pair skill

Signed bias is forecast minus observed. The equal-weight forecast is the arithmetic mean of both temperatures on the same hour. Near-freezing classification marks [−1,+1]°C, inclusive. Binary accuracy includes correctly forecast negatives. Balanced accuracy is the mean of sensitivity and specificity.

| Guidance | Bias °C | MAE °C | RMSE °C | Near-freezing accuracy | Sensitivity | Balanced accuracy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| IFS | +0.06 | 2.27 | 2.64 | 68.8% | 22% | 57.8% |
| HRDPS | +0.87 | 2.04 | 2.39 | 63.5% | 15% | 52.2% |
| Equal weight | +0.46 | 1.82 | 2.12 | 69.4% | 24% | 58.8% |

There were **100 observed near-freezing hours** and 188 negatives. IFS, HRDPS and equal weight identified 22, 15 and 24 true positives respectively and issued 12, 20 and 12 false alarms. A constant outside-band classification would score 65.3% accuracy and 0% sensitivity. That class balance helps explain why lower temperature MAE may coexist with worse detection of temperatures near freezing.

Each entry below is bias / MAE / RMSE in °C, with near-freezing accuracy in parentheses. Each regime row has 48 paired hours from one 2025–26 event. Each civil-time row has 72 paired hours distributed over six events.

| Subgroup | IFS | HRDPS | Equal weight |
| --- | --- | --- | --- |
| Sustained cold | −1.05 / 2.26 / 2.88 (88%) | +1.50 / 1.78 / 2.12 (90%) | +0.23 / 1.34 / 1.69 (92%) |
| Suspected cold pooling | −0.32 / 1.86 / 2.07 (79%) | +2.78 / 2.79 / 3.06 (54%) | +1.23 / 1.56 / 1.90 (77%) |
| Rapid warming | +0.28 / 1.87 / 2.17 (62%) | +1.04 / 1.29 / 1.58 (69%) | +0.66 / 1.34 / 1.61 (75%) |
| Rapid cooling | −1.53 / 1.61 / 2.03 (88%) | +0.11 / 2.13 / 2.45 (81%) | −0.71 / 1.56 / 1.87 (83%) |
| Mixed winter weather | +3.12 / 3.12 / 3.25 (60%) | +1.61 / 1.61 / 1.70 (60%) | +2.36 / 2.36 / 2.43 (60%) |
| Near-freezing transition | −0.16 / 2.91 / 3.14 (35%) | −1.81 / 2.62 / 3.01 (27%) | −0.99 / 2.73 / 2.90 (29%) |
| 00–05 | −1.12 / 2.54 / 2.82 (51%) | +0.82 / 2.30 / 2.58 (44%) | −0.15 / 1.70 / 2.12 (51%) |
| 06–11 | −0.41 / 2.68 / 3.02 (75%) | +0.26 / 1.98 / 2.44 (61%) | −0.08 / 2.01 / 2.35 (76%) |
| 12–17 | +1.40 / 2.15 / 2.57 (88%) | +1.03 / 1.77 / 2.05 (89%) | +1.21 / 1.95 / 2.16 (90%) |
| 18–23 | +0.37 / 1.72 / 2.05 (61%) | +1.38 / 2.10 / 2.45 (60%) | +0.88 / 1.61 / 1.80 (60%) |

### Interpretation and cost

The equal-weight baseline improved overall MAE by **0.22°C vs HRDPS** and **0.46°C vs IFS** on these cases. It had lowest MAE in three of six paired events. HRDPS led on the selected mixed, warming and near-freezing events and was warm and less accurate in the suspected pooling event. These are six selected event blocks with dependent hours, all in one winter. They justify investigating shrunk conditional correction and weight hypotheses and retaining the equal-weight comparator, with no fit or operational change. Use predictors such as civil hour, lead/cutoff, forecast-modeled wind, modeled temperature spread or contemporaneous observations known by cutoff. Observed target-time temperature, overnight evolution and labels assigned after the event are only for diagnosis. Add independent cold, storm and inversion events and use blocked forward holdout against the equal-weight and individual baselines under the [approved verification gates](../forecast-intelligence-followup/verification.md). The retrospective products have no evidence of what a collector could see at the applicable cutoff.

The two forecast bundles occupied **~163 KiB** on disk combined, including provenance and the six Single Runs responses. The projected observation bodies occupied **~1.76 MiB**. Each batch was manual and sequential, with 12 Previous Runs and six selective Single Runs requests total. The reusable tool makes no calls in score mode. Actual transport and provider-weighted quota use were unmeasured. Prefer one 7-day window per targeted verification block when coverage is already known. At this wider sampling size, monthly single-field requests test coverage with far fewer calls than day-by-day Single Runs. [Non-commercial terms and limits](https://open-meteo.com/en/terms) · [Attribution licence](https://open-meteo.com/en/licence)
