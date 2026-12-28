# WW-02 · Snow decisions and uncertainty

## Ledger of what the current numbers mean

Use d114cfc mountain_service/dashboard.js (D), index.html (H), mountain_service/whitewater.py (W) and poc/sources.py (P). D:362–406 takes server as_of, not device time. The public simulation distributes daily values over illustrative bins (H:904–920), so it cannot test the private dashboard.

|Display|Support and implementation|Interpretation|
|---|---|---|
|Summit plot overnight and last 24 h, base and report details|W:17–20,85–129, D:391–399,417–423. Fresh reported fields only. 48 h, three days, seven days and provider total in details. 24 h summary fallback or blank on conflict.|Independent provider measures. Do not sum nested periods. Base is snowpack. “Season snowfall” assumes reset, prefer “reported total” until verified. Report updated is not measured-through. 30 h eligibility can carry yesterday's number.|
|New snow by 9 a.m.|D:67–127,374–406. Whole future hours in 16→09 window, ceil to next hour unless exact. Earlier of the two relevant civil dates chosen by hour <9. Opening reference assumed.|This is remaining complete bins, not a fixed overnight forecast. At 09:00 the reference rolls to tomorrow. A missing last hour and no whole hours remaining deserve different labels.|
|Next 24, 48, 72 h|D:107–111,434–465, P:105–126. Same ceiling boundary for each model. HRDPS detail uses server totals. No fill, overlap or prorating.|48 HRDPS timestamps including the anchor normally cannot cover even 48 future endings. 72 is out of range. Say “beyond horizon” when known. Distinguish holes within support.|
|Peak 24 h|D:129–163. 49 starts from boundary through +48 h. Restrict to complete pairs if any, else strongest eligible single. Maximize larger model, earliest near-tie. Extended IFS searched separately beyond **last short timestamp**, only when a match exists.|H:927–934 reports actual tier and D:148–159 accents forecast by maximum, even in disagreement. The live peak has no explicit forecast tier text. P:116–126 suppresses server maximum unless all 49 are complete. Client finds best available and does not consume that maximum. Name the sample support.|
|Seven-day outlook|D:165–169,387–389,424–430, H:1091–1106. Consecutive 24 elapsed hours from boundary, IFS, rounded cm, start-instant temperature, local start date. Bar scale normalized to largest period, minimum 1 cm.|A block beginning 23:00 mainly covers the next date. Temperature is neither mean nor high. A single 1 cm bar can look as tall as a storm week. Missing is distinct from dry. With 170 slots starting 0, block seven needs end 168, 169 or **170** at offsets 0, 1 or 2. Third case fails even on an otherwise fresh run.|

### Independent boundary replay

One cm in each full preceding-hour bin, at the **end** timestamp. Sentinel 99 in first axis slot excluded. December 10–11 2026 local, UTC−07. All complete next 24/48/72 synthetic totals stayed 24/48/72. A deliberately long fixture checks the arithmetic, not HRDPS availability. [Script and output](evidence.md).

|Viewed|Included forecast interval, local|First and last bin ends|Result|
|---|---|---|---|
|16:00|16→09 next day|17, 09|17 cm|
|22:10|23→09 next day|00, 09|10 cm|
|00:00|00→09|01, 09|9 cm|
|06:15|07→09|08, 09|2 cm|
|08:01|09→09|none|no complete hours, unknown amount|
|09:00|16→09 following day|17, 09|17 cm|

For start s, end e, include t such that s < t ≤ e in hourly steps. Exact 08:00 includes 08→09. At 08:01 dropping that bin is intentional. No data and null both suppress a model total, numeric zero survives. Spring 2025 gave 16 hours, autumn 18, March 2026 16, autumn 2026 17. The decreasing amount needs **no meteorological revision**. A claim like “forecast fell 15 cm” from those displays would be wrong.

**Confirmed arithmetic defect.** D:79–88 sequential addition gives 4.9999999999999964 for 4 + ten 0.1 and 14.999999999999996 for 14 + ten 0.1. H:904 and D:120–125,148 compare raw floats, giving Normal and Watch respectively and suppressing a 5 cm spread against zero. Also 14.6 rounds to 15 in Overview without meeting a 15 threshold. Adopt one stable decimal precision policy based on qualified source precision or compensated summation with a small numerical tolerance (test ±1e−8 cm vs actual one-hundredth changes). Apply uniformly to thresholds, peak ties and server/browser comparisons, before display rounding. Show boundary decimals when needed to explain the decision.

**Confirmed selection limitation.** Synthetic IFS 10 vs HRDPS 30 gets the 25+ tier. With HRDPS times 0–47 and last usable 44, IFS pulses 20 at hours 24 and 47, the true IFS peak is 40 in (23,47]. It is unmatched and skipped by the extended search. Best extended displays 20. This follows the documented axis rule but hides a materially larger unpaired interval. Report unmatched coverage explicitly, including interior gaps. Do not let a later one-model maximum compete for a supported badge.

## Preferred decision windows

1. **Received** at 1,950 m. Show overnight and 24 h with report update date and age. Threshold only the reported 24 h. “Reported powder total · 22 cm / 24 h · Summit plot”. After local date rollover say “previous report” even if technically fresh. If overdue or missing, no positive current badge. No extrapolation from base depth.
2. **Still expected** at Lodge 1,630 m. “07–09 · 2 full hours left · current hour excluded”. Before 16 use “Tonight 16–09”. After 08:00 when no whole bin remains say so and expose the 09-ending full-bin amount only in detail as partly elapsed. After opening put tomorrow's date first. Confirm 09 assumption for the operating calendar. No automatic “open”.
3. **Evening plan** freeze the last eligible forecast retrieved by 16:00 for the fixed local 16→09 interval. Preserve its retrieval time and exact window. Call it “as seen by 16:00” or “available by 16:00” unless issue is known. Next update shows remaining complete bins separately. Compare revisions only on identical support, e.g. both vintages for 07–09. Do not patch elapsed bins with later retrospective forecasts. No snapshot implies “evening baseline unavailable”. Pilot from detached v1. A live card needs separate approved read design, no dependency on private writer and no new retention in MVP.
4. **Best upcoming opening** predeclare 09-ending 24 h windows, dated and labeled Lodge. Show the strongest jointly supported period using larger **minimum** of the two complete totals, earliest on ties. This ranks joint support, not an estimator of the true amount. Require full future support, so today's partly elapsed 24 h cannot qualify. Show shorter overnight as its own opportunity and extended IFS separately. A later 09 may be the first eligible 24 h end. Keep the existing rolling maximum as “highest model potential” with window, n/49 matched and individual values, never an optimization over verifications. Use fixed 24/48/72 as storm context. Require owner approval for changing emphasis in REQUIREMENTS.md:11–13,38–39.

A max over two noisy estimates is (A+B+|A−B|)/2. Even unbiased errors give a positive expected increment of half the mean absolute difference above their mean. Searching many correlated moving periods adds opportunity for selection, though windows are not independent trials and the actual storm can genuinely peak. A pointwise average, minimum or maximum is not automatically optimal. Score the predeclared decision and the retrospective peak separately.

## Household tiers and wording

Retain provisional continuous intervals [0,5), [5,10), [10,15), [15,25), [25,40), ≥40 cm for 24 h. Normal, Fresh snow, Powder watch, Powder day, Major powder day and Exceptional snowfall describe preferences. Below 5 may still be icy or dangerous, so prefer “under 5 cm” to “normal conditions”. Differentiate **reported qualifying** plot snow, **supported forecast** (both ≥15 in same complete future 24 h), **potential** (one reaches threshold, or a shorter window is large), **single model** (name it), **extended outlook** (outside common support) and **insufficient data**. Never let potential pulse like confirmation. Separate coincident observed and predicted alerts by site, time and visual treatment. A 5 or 10 cm cue still helps planning. No claim about powder density, lift operations, highway condition or avalanche safety.

Treat skiing conditions as a separate optional context. Overnight timing versus daytime traffic, near-zero rain followed by refreeze, wind scour/loading and warmth can all alter quality. v1 supplies some model air and wind history only. No inference of a crust from one above-zero temperature, no measured density from a fixed ratio, and no automatic safety rating. Keep Avalanche Canada's official regional product independent.

# Agreement specification

**A · v0.7.0.** Gate each model on fresh usable data, same site, units and entire interval. Show model names and actual totals. Use Δ=|a−b| and r=Δ/max(a,b) for nonnegative amounts (both zero → 0). Keep Δ≥5 as an amount flag, add a threshold-straddle flag for 5/10/15/25/40 on 24 h windows. Give 15 priority. For smaller amounts use “dry vs snow” when one is zero, avoid tiny relative alarms. Proposed large relative split when max≥5 and r≥0.5. These are transparent heuristics. They have no calibrated weights. On non-24 h totals show values and split cues without assigning a 24 h tier. No percentages on the wall.

|Same 24 h Lodge cm|Current caption|r rounded, for audit|Preferred primary readout, amounts remain visible|
|---|---|---:|---|
|0 / 5|Models disagree|1.00|Dry vs fresh snow · 5 cm spread|
|2 / 7|Models disagree|0.71|Fresh threshold split · large relative gap|
|9 / 13|Model range|0.31|Watch threshold split|
|14 / 16|Model range|0.13|Powder possible · split at 15|
|15 / 20|Models disagree|0.25|Both reach powder · 5 cm apart|
|25 / 30|Models disagree|0.17|Both reach major · 5 cm apart|
|35 / 40|Models disagree|0.13|Both major or more · exceptional split|
|10 / 30|Models disagree|0.67|Powder possible · 20 cm apart, no joint powder|

**Precedence.** Remove stale model first, retain excluded reason. No eligible totals → insufficient. One → “IFS only · HRDPS missing 08:00” or “HRDPS stale”. Both → decision threshold first, then spread and timing flags. 0/0 “both dry”, 17/18 “both reach powder · similar amounts”. 16/16 centered six hours apart “same total · timing differs” where hourly support exists. Compare precipitation-weighted median snow time (first crossing half total) per wet series with a provisional ≥3 h flag. Require both totals ≥5 cm, inspect multimodal events in detail. State “shared snow conversion · skill unverified” once. Values are scenarios, never statistical bounds.

**B · subsequent qualification.** Compare same-window revisions across cutoffs, e.g. 21→12 cm over 6 h for the same interval triggers “changed across 15”. Repeated sightings do not count as stability. Report initialization unknown and age, avoid “stable” if only the remaining window shrank. Lead is time to start, distinguish 0–12, >12–24, >24–48, later. Where matched hours show near-zero air (illustrative ±1°C) with modeled snow or a supported GFS crossing within ~200 gpm of Lodge, add “phase sensitive” or “freezing height near Lodge”, even if depths match. Missing coverage cannot reassure. Do not infer rain from zero snow. With qualified additional fields require wet intervals and inspect wet-bulb, rain and snow water. Track site mismatch and vertical extrapolation. Show warnings beside agreement, do not compute a confidence score.

**C · empirical.** Only qualified common site/window observations and held-out validation can support local skill statements or probabilities. Predeclare event, lead, model generation, ensemble membership and fallback population. Compare raw ensemble frequency, simple climatology and calibrated probabilities with [verification gates](verification.md). Pool or withhold sparse groups, withdraw after source or site shifts until revalidated. Ensemble dispersion is input evidence, not a guarantee. Two deterministic products never supply a probability distribution.
