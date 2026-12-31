# WW-11B · Whitewater snowfall research · 30 December 2026

**First test the conversion from forecast solid water to new depth at a matched board.** Keep both model products intact. The common 7:1 conversion makes a low bias plausible in cold, light snow. It cannot establish the sign of the seasonal error. A board at another height, a shifted storm or a misclassified wet hour can produce the same apparent miss. The most useful January experiment holds the water forecast fixed and varies only the conversion. Diagnose phase alongside it.

[Calculation audit](audit.md) · [Literature, grid controls and archive priorities](evidence.md) · [January scorecard and product order](january.md) · [Synthetic prototype](shadow.py) · [Tests](test_shadow.py)

## December 30 interpretation framework

Apply privately to the [WW-10A case definition](../../analysis/snowstudy/investigation.md). No owner measurements, operational replay series or fitted coefficients here. This is a hypothesis-generating case selected after seeing the outcome. Exclude it from any holdout.

1. Lock the **target** before looking at errors. Prior 09:00–09:00 daily and 16:00–09:00 overnight are 24 and 17 hours. A decision at 16:00 can cover the entire overnight while covering only part of the daily interval. Earlier releases need coverage through opening. Later forecasts describe remaining hours. Compare revisions on a fixed common future interval, never add successive remaining totals or treat them as independent trials.
2. Match actual clear to actual pre-clear read. A published 15:30 routine is not a verified event reset. The report update does not establish observation time. Avoid prorating half an hour, equating a webcam ruler to the board, or substituting the opening for an earlier morning read. Evaluate alternative start/end brackets as sensitivity only. Separate overnight, daily, base and summed subreads. Unknown support means no residual for scoring.
3. With v1, inspect unrounded Lodge amounts, null masks, wet-bin timing, half-total shifts, air and wind by vintage, cutoff and cell. Compare expected snow before versus after each plausible read boundary. A model peak forecast after the reading cannot explain snow already on the board. Use independent observed timing to establish a timing error. Stale, asynchronous air readings cannot locate the melting layer. A cold summit can coexist with mixed lower slopes or a warm layer aloft.
4. With expanded fields, compare total water P first, then solid S, partition, conversion and wet-hour thermal flags on identical support. Low P in both models could reflect missed moisture or lift. Test with a wind-corrected gauge and multiple exposures. Similar P but low S suggests a phase problem if independently observed solid. Compare native and processed fields at one cell/run to isolate a filter. Correct S but low depth directs attention to density, transport or protocol. A fresh-layer core and repeated readings help distinguish these. Settling alone usually **reduces** board depth relative to freshly deposited thickness. Drifting, delayed clears or a different interval can inflate it.
5. Hold water and phase fixed for sensitivity. If D came exactly from the 7:1 rule, hypothetical depth is D × R/7. This conditional identity does not reconstruct archived water or restore suppressed snowfall. Never store inferred S as an observation or v1 input. The average of two simultaneous depths is illustrative arithmetic only.

**Synthetic example.** Two invented full-window forecasts with 3 and 5 mm of solid water, no further precipitation. No evidence of actual skill.

|R|Model A cm|Model B cm|Arithmetic midpoint cm|
|---:|---:|---:|---:|
|7|2.1|3.5|2.8|
|10|3.0|5.0|4.0|
|12|3.6|6.0|4.8|
|15|4.5|7.5|6.0|
|20|6.0|10.0|8.0|

The same 6 cm can come from 4 mm at 15:1 or 6 mm at 10:1, even before accounting for settlement. A close match selected from this table cannot identify density. Use a supplied solid field in any prospective test.

## Reproduce from repository root

Python 3.11+ with current America/Vancouver tzdata. No data files, network, database, package downloads or credentials required.

```sh
PYTHONPATH=. python -B research/ww-11b-snowfall/shadow.py
python -B -m unittest discover -s research/ww-11b-snowfall -v
python -B -m unittest analysis.test_atmosphere analysis.test_snowfall_attribution analysis.snowstudy.test_study analysis.snowstudy.test_replay
```

The demo constructs one UTC-keyed series per fictional site with 16 dry hours and one wet hour over year-end. In cell X the 1500 m example has 3 mm water, zero delivered snow and a phase sensitivity of 0–3 cm at 10:1. The 1900 m example in X has the same water, 2.1 cm delivered, 2.7 cm wet-bulb scenario and 2.1–6 cm fixed span. Cell Y at the same 1900 m has only 2 mm, 1.4 cm delivered and about 1.15 cm with the wind formula. These are constructed inputs, not a model of grid selection. A higher target label by itself changes no numbers. A separate fixed-cell test reproduces the audited 100 m filter boundary with synthetic native inputs. It does not simulate cell choice or infer native water. The site match helper assumes a previously qualified edition and clocks. It is no substitute for the [observation contract](../../analysis/snowstudy/contract.md).

* Preserve each raw cm series and sum. Use [existing candidates](../../analysis/snowstudy/match.py) with separate S, convert km/h ÷ 3.6, retain the 7:1 check and both fresh density formulas. Missing bins suppress whole-window results. Absent candidate keys mean insufficient inputs. If S>P, quarantine the water comparison even though arithmetic density sensitivities remain inspectable. Investigate any nonzero conversion residual before interpreting results.
* **Wet-bulb thought experiment**, deliberately unvalidated. Per wet hour on consistent water, R = 7 + clamp(−Tw,0,5) with Tw in °C. This limited ramp tests whether colder wet hours warrant more depth. Its endpoints are scenario choices. It cannot create S. Compare to fixed 7 and 12 before crediting the temperature dependence.
* **Phase alternative** keeps 10:1 fixed. If |Tw|≤1°C, 0<S<P or partition contradicts bulb sign outside that band, allow 0…P solid for that hour. Otherwise retain S. Sum lower and upper separately. Missing wet bulb in wet hours withholds both bulb products. Distinguish this from the 7…20 density span on unchanged S. Neither span has calibrated coverage, captures all physical extremes or includes model precipitation errors. No operational probabilities.
* [Profile tests](test_shadow.py) reuse the contiguous, terrain-masked atmospheric analyzer. A warm nose prompts review only. No cross-model rephasing. Static test cases cannot determine a winning method.
