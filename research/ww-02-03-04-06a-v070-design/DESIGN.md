# v0.7.0 · The next ski morning

[Overview](screens/powder.jpg) · [Forecast](screens/forecast.jpg) · [Phone](screens/390-dark.jpg) · [Air](ATMOSPHERE.md) · [Station timing](STATIONS.md) · [Delivery](RELIABILITY.md) · [Cameras](WEBCAMS.md) · [Release](COMPATIBILITY.md)

## Reading the screen

Read the top row from the plot to the Lodge to the best jointly supported morning. In the main example the resort reported **11 cm in 24 h** at the higher plot. Another **6–8 cm** is forecast at the Lodge by Saturday's 09:00 reference. **Sunday Jan 17** is the powder opportunity. IFS gives 15 cm and HRDPS 20 cm in the same 24 hours ending Sunday at 09:00. Both reach 15, even though amount differs by 5. Saturday’s remainder does not belong in Sunday’s total.

Retain system type, mountain mark, slate ground, solid ice blue report, violet forecast, the five tabs and both palettes from [the existing dashboard](../../index.html#L126). Give the dated decision its own constant grid position. Only joint support at 15+ gets the filled high-contrast forecast panel. A static flake plus words and a dashed edge distinguish watch or possibility. Glow and pulse retire subject to approval. The center panel can independently signal an imminent event with a dashed edge and an explicit text strip. No animation. Color never decides meaning alone. Tapping a number opens its window, individual values, exceptions and explanation. No dashboard-wide confidence dial.

* **Wall.** Target 1920×984 content above the 96 px fixture dock and 1920×1080 standalone. Outer width capped at 1880, side insets 2vw, 14 px gutters, report and decision in approximately equal thirds. The largest report and remainder numbers are about 82 CSS px, decision about 49, opening date 28 and agreement about 22. The low row uses a common height for snow, air and the enlarged selected camera. Use the actual inner frame height. Native dock clearance is subtracted once. The authenticated host sizes its own frame. No nested competing scroll regions. Keep wind and full credits available from detail. Preserve full production guidance on Weather & Avalanche.
* **Desktop.** Tighten card spacing, graphic height and branding as vertical space shrinks. Below 1200 use two columns then a full-width decision. Under 900 stack sections with natural page scrolling. Reserve scroll for content when clocks, translations, zoom or host chrome exceed budget. Never crop exceptions to force fit.
* **Phone.** Keep report, next morning and best period together above large graphics. At 320 emphasize the dated decision first. In production align DOM order with the compact visual order so keyboard traversal is consistent. Use full width sheets, sticky Close and 44 px targets. The theme and fixture selector here facilitate review. In the integrated frame omit the fixture selector and honor the parent theme. Focus the originating control on close, preserve dialog selection on poll and announce only changed status through one polite region. Reflow long times and alert strings, including increased text sizes.
* **Five-second acceptance.** View [the small comparison](VISUALS.md) then test the full screen at the installation distance, both themes, varied lighting. Randomize five unseen sets per reviewer including split, quiet, imminent, stale and single-model. Hide scenario names. Ask unaided for amounts/sites, powder and model support first, then date, freezing/temperature and freshness. Time answers. Require the first four correct within five seconds in ≥4/5 per person, remaining three located on the same screen, no site, stale/current or safety confusion. Physical distance, glare, VoiceOver, gloves and reduced vision remain tests. CSS dimensions and thumbnail recognition are proxies only.

## Snow ledger

Use the current weather response in memory. [Engine](engine.js) operates on normalized maps. Production mapping starts at [dashboard.js](../../mountain_service/dashboard.js#L67), [API](../../mountain_service/api.py#L36) and [source metadata](../../mountain_service/sources.py#L251). Convert UTC seconds to epoch hours only after validating whole-hour endpoints. Reject duplicate or backward timestamps, negative snow, booleans, nonfinite or mismatched units, wrong site or model. Do not coerce null to zero. Point snow is delivered centimetres per **preceding** hour. Temperature is instantaneous. Never difference the snow series or rescale it by another density factor.

1. **Received** uses Whitewater 1,950 m Summit plot overnight, 24 h and base depth. Only fresh supplied 24 h earns the reported tier. Conflict or no field means unavailable. Keep 48 h, three days, seven days and provider total in report detail with update, site and cutoff caveat. These are overlapping summaries. The season reset is unconfirmed. A 17 h report may still pass the 30 h policy. Always show age and date, mark earlier dates “Previous report” and withhold current-day emphasis. Expired values are last known only. Distinguish the 2,002 m air station. Never add a report to Lodge guidance, infer snow from base change, or time accumulation from report update.
2. **Next opening** uses the first strictly future 09:00 Nelson civil reference E. This is a household plan. For server time t let B = ceil to the UTC hour (exact hour unchanged). Let S = max(B, 16:00 civil on the previous local date relative to E). Include ends S+1 h through E inclusive. Require every bin per model. Before 16, title the period “Tonight 16–09”. After 16, show remaining support. When part of a bin has elapsed exclude the entire bin. Never prorate. At zero hours say “No complete hours left”, withhold the amount, and explain the partly elapsed 08–09 bin in detail. With a positive span but missing data say “Insufficient coverage”. Never promote an old 09–09 forecast including elapsed weather. No evening vintage is available in this release.
3. **Imminent event** always retains the next-morning position. At ≥15 remaining for either complete product say “Powder possible” plus both reach, split, or name alone. At ≥25 identify major potential in detail. A shorter interval is a useful lower-duration signal and cannot receive a joint 24 h badge. The separate opening column covers all complete remaining hours from B through E including any daytime hours before 16, labeled with its own start. Show time bounds on tap. A shrinking remainder is not evidence of a model revision.
4. **Best opening.** For each of the next seven civil 09 endpoints e consider exactly (e−24 elapsed hours,e]. Require start ≥ t and complete current support at Lodge 1,630 m. Rank pairs by descending min(IFS, HRDPS), earliest end on ties. This rewards agreement at the decision threshold, avoids selecting an optimistic outlier and is conservative if one model has a low bias. It estimates neither truth nor likelihood. A short HRDPS horizon often leaves zero or one pair. Label the strongest **available** match, never the strongest storm of the week by implication. Show the best unmatched IFS period separately in Forecast and use explicitly single-model fallback in the decision position if no matches exist. If only HRDPS survives, name it in its actual interval and never assert joint support. If neither qualifies withhold the badge. Keep the next complete opening selectable even if another wins.
5. **Storm duration.** From B compare 24, 48 and 72 complete elapsed hours independently per model. No 24 h tier on 48/72. HRDPS 48 slots including an anchor generally cannot cover 48 future endings. For starts B through B+48 hourly compute all 49 rolling totals by model. Report n/49 complete pairs, largest individual valid total, its exact start/end, other model value or reason, and largest IFS without a partner anywhere, earliest ties. A 20 cm pulse at each of +24 and +47 needs the (23,47] window to show 40. HRDPS usable only through +44 makes this unmatched even with timestamps through +47. Search actual completeness, including interior holes. Never sort by a missing endpoint as if it were zero.

|Nelson clock|Counted period|Hours|
|---|---|---|
|16:00|16 → next 09|17|
|22:10|23 → next 09|10|
|00:00|00 → 09|9|
|06:15|07 → 09|2|
|08:00|08 → 09|1|
|08:01|None|0|
|09:00|16 → following 09|17|

Apply historical Vancouver rules until 2026-03-08 10Z and fixed UTC−07 thereafter, including on older iOS. Construct endpoints by local date, iterate UTC instants and show offsets for repeated local hours. Historical nights can have 16 or 18 elapsed hours. Date adjacent 24 h windows by the ending instant and expose the actual start. On a historical transition, two fixed elapsed windows can overlap or leave a gap. Do not sum them. Production uses the same clock for weather, chart and camera labels.

## Numerical contract

Sum native hourly decimal values once from the point arrays. A binary float comparison after repeated addition can demote 14 + ten tenths below 15. No broad epsilon or rounding into a higher tier. The reference JS expands each finite number's shortest round-tripping decimal string including exponent, aligns integer coefficients with BigInt, adds exactly and converts the result once to Number. Subtraction uses the same routine. Mirror with Python Decimal from strings and parity fixtures if server totals are displayed. Never mix an existing pre-rounded or sequential server result with these thresholds. For production retain scaled integer coefficients **through** ranking, differences, split checks and doubled-difference comparisons, convert only for formatting and ratios. This removes even the prototype's final binary representation edge for adversarial sub-ULP sums. Do not infer digits lost upstream. Bound exponents, inputs and array lengths to the qualified schema. Test every boundary exactly and on both sides including 0.01 and 1e−8, shifts, ties and permutation invariance.

Overview rounds to nearest whole centimetre only within the same tier. A trace above zero but below one reads “<1”. A 14.6 or 14.99 reads “<15”, detail gives the actual value. Exact 15 reads “15”. Same displayed endpoints can collapse, with the exact difference in detail. Dry equals numeric zero only. Use the same protection for the 5 cm amount flag. Positive temperature samples near zero need their sign in detail.

|24 h cm|Household tier|
|---|---|
|[0,5)|Normal|
|[5,10)|Fresh snow|
|[10,15)|Powder watch|
|[15,25)|Powder day|
|[25,40)|Major powder day|
|≥40|Exceptional snowfall|

## Stage A · Explain occurrence and amount separately

Remove stale, unavailable and incomplete products first. Require same site, field, interval, units and decision cutoff. Keep exclusion reasons, bins present/required, first absent hour, last usable snow endpoint and retrieval age. Differentiate a missing timestamp inside support, a null tail and beyond delivered axis. For the two eligible numbers display names, ordered range, absolute difference D and D/max, defined as 0 for both dry. Mark material when D≥5 and large relative when max≥5 and 2D≥max. Show the unitless ratio only in explanation. Mark every threshold where low < threshold ≤ high, leading with 15. For a full day lead with highest jointly reached powder tier. If only one reaches 15 or 25, say possible, explain threshold split, preserve joint lower tier. Distinguish both dry, dry versus snow, both expect some and an amount split. The filled decision requires both ≥15 for the same eligible 24 hours.

|IFS / HRDPS|Headline and tap interpretation|
|---|---|
|0 / 5|Dry versus snow, split at 5, large relative gap|
|9 / 13|Watch threshold split despite a 4 cm gap|
|14 / 16|Powder possible, split at 15|
|15 / 20|Both support powder, amount differs materially by 5|
|10 / 30|Major possible, only HRDPS reaches 15 and 25, D=20, ratio ≈0.67|
|35 / 40|Both major, only HRDPS exceptional|
|29 / incomplete|IFS only, show missing hours, no matched range|

For both ≥5 compare the first endpoint reaching half the total per series. Flag ≥3 h displacement. A double peak can defeat the median, so keep hourly evidence. Flag modeled snow with bin-end air within ±1°C as phase sensitive. Missing air cannot confirm phase. Both products share Open-Meteo’s 0.7 cm/mm snow-water conversion (7:1) and can share elevation and phase processing errors. Depth, density, wind redistribution and settling are uncertain. Agreement gives no calibrated probability or interval. These cues are household heuristics, independent of official avalanche ratings.

Future optional stability evidence would have to match identical model/site/window/units at predeclared earlier cutoffs, preserve provenance, distinguish repeated sightings from changes and expire independently. Future skill requires qualified co-located observations with matching cutoffs, common coverage, storm-block holdouts, uncertainty and drift checks. Neither optional line appears without verified evidence. No WW-05 dependency, new interface, writer read or provider call.

## Seven openings

One column per 09 endpoint, weekday and date, first remaining length (possibly zero) then six 24 h windows. Each column opens its precise interval. Group bars on one baseline, violet IFS left and blue HRDPS right, values above, explicit single tags below, 15 cm dashed rule. Zero has a label and zero height. Missing shows a dash, never a minimum-size bar. Scale starts at 0–30 cm and grows by shared 10 cm increments for larger events. Never normalize individual bars. Adjacent high columns and a separate 72 h total expose storm sequences. IFS temperature low/high uses **all** hourly ending instants in the indicated support. Missing even one suppresses extrema. It is a sampled range, not a calendar-day high or low.

A contiguous 170-slot axis starting at A ends at A+169. The old seventh block needs B+168 and fails at B=A+2. Seven opening endpoints usually shorten the requirement to E+144, still as late as B+168. Test every endpoint against actual availability. When short, preserve the date, show unavailable with n/24 and first gap on tap, keep any independently complete field, and never shift backward, substitute the start temperature, extrapolate or request another axis.
