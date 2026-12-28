# Whitewater Mountain v0.7.0 · Implementation review

**Production blocked.** The authenticated host rejects these bytes. Keep v0.6.0 installed until the [dual-version host](HOST.md) has passed independent review, installation, acceptance with v0.6.0 and targeted recovery.

[Visual index](VISUALS.md) · [Verification](TESTS.md) · [Exact fingerprints](manifest.json) · [Release and recovery](RELEASE.md) · [Approved study](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/32d58c0c5d7dd58740c44d846fc68b2d4849c237/research/ww-02-03-04-06a-v070-design)

[![Three decisions at the household wall](screens/ha.jpg)](screens/ha.jpg)

[Application commit 9d99190](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/9d991908c9292e72c94ab619a7cc8f55209aff40) changes the existing live renderer, its styles and version. The same document still supports the historical static simulation. The application uses the private service's existing API. Fixtures, the compatibility experiment and the screenshots live outside the shipped application.

## Three decisions

1. **What fell** shows Summit plot measurements at 1,950 m with a dated update, age and source state. Only a fresh report dated today with a numeric 24 h total earns a household tier. Overnight and base are separate quantities. A source can still be fresh after 17 h under its report policy.
2. **What's left overnight** uses Lodge guidance at 1,630 m. Opening is the first strictly future 09:00 in Nelson, a household reference. Start at the later of the preceding 16:00 and the next whole hour, including an exact hour. After 08:00 the partly elapsed last bin cannot answer how much remains. Show “Final hour before opening” and expose the full bin separately. No prorating or addition of Summit snow.
3. **Best upcoming snowfall** shows date, amount, agreement and type of event. The violet filled badge requires both complete models to reach 15 cm over the same entirely future 24 h ending at 09:00. Use the lower total for ranking and tier, earliest tie. An unmatched 30 cm forecast cannot grant that badge. The 5, 10, 15, 25 and 40 cm breaks are household preferences. They imply no avalanche assessment or resort operating schedule.

### Earlier Summit reports

The [previous-report example](screens/previous-dark.jpg) preserves Friday’s 22 cm and update time at 05:40 Saturday. Friday’s total carries no current powder classification. Sunday’s 15–20 cm forecast still qualifies on its own evidence.

The same report state feeds the Overview, accessible card description, detail, Forecast and Sources. Compare the official zoned timestamp with the accepted service snapshot in Nelson. At the first successful read across midnight an eligible report becomes **Previous report**, with the date, local update time, elapsed whole hours or minutes and “Awaiting today’s report”. Never predict a publishing time. Another retrieval of the same report leaves it historical. A new same-day zero is a valid measurement. Stale, absent, malformed and future reports receive distinct messages and no usable amount. No change to the service’s 30-hour eligibility policy, request cadence or budgets.

### Daytime refinement

The first chart column covers the remaining complete hours to the next opening, including daytime hours before 16:00. It competes for attention without becoming a full day. If it has ≥5 cm in an eligible model, prefer it when there is no matched full day or its matched floor equals or exceeds the best complete floor. Also prefer a ≥15 cm short signal over a full pair below joint powder. Otherwise preserve the stronger matched opportunity. Name a single-model ≥15 cm opening separately when complete pairs are absent or even their higher ranked-day amount is below watch. Without a meaningful complete candidate, allow the available short guidance. Identical overnight and remaining periods are identified on the third card. Tap any date to inspect its exact window.

| Nelson time | Whole hours to first opening | Overnight card | Decision when a 20 cm pulse ends tomorrow at 09:00 |
|---|---:|---:|---|
|08:01 or 08:29|0|Remaining amount unknown|Tomorrow can still be a complete joint day|
|09:00|24|17 h|Full joint day|
|09:01|23|17 h|Remaining period, powder possible|
|12:01|20|17 h|Remaining period|
|16:00|17|17 h|Same overnight period|
|22:10|10|10 h|Same overnight period|

[Regression cases](../../tests/decision.test.cjs) use 40, 43 and 48 usable HRDPS slots including the anchor, then remove an interior hour. The [09:01 example](screens/daytime.jpg) has 43 numeric values. A forecast just before midnight uses the same Nelson calendar as one just after midnight. Vancouver rules apply to historical timestamps before 2026-03-08 10Z. Thereafter the local offset is UTC−07. Civil endpoints and elapsed-hour iteration keep historical 16- and 18-hour nights intact.

## Amounts and agreement

Each model must supply every finite nonnegative hourly accumulation ending in (start, end]. Stale products are excluded first. Convert each decoded number's shortest round-trip decimal, including exponents, to a coefficient at the largest common decimal scale. Sum and compare integer BigInts through threshold, spread, rank, tie and doubled-gap decisions. No epsilon or pre-rounded server aggregate. Input precision lost by the provider cannot be recovered. Round once for large numerals. A positive trace below one shows <1, and 14.99 shows <15 with the lower tier. Detail preserves the supplied precision.

| Cue | First applicable rule |
|---|---|
|Insufficient data|Neither complete|
|Single model|One complete, named explicitly|
|Models split|Zero versus positive, a split at 15, or the gap is at least half the higher total when that total is ≥5|
|Moderate agreement|Any other threshold split, gap ≥5 cm, timing flag, phase caution or missing air during modeled snow|
|Strong agreement|Remaining complete pairs, including two dry forecasts|

The icons and labels accompany color. A 15/20 pair supports powder with moderate agreement on amount. A 15/30 pair supports powder despite a large amount split. At 10/30 only one model reaches either 15 or 25. The range is descriptive. Tap to see the gap, gap divided by the larger forecast (zero for dry pairs), crossed thresholds, retrieval time, hours available, first gap, last usable endpoint, time bounds and time to start. At ≥5 cm each, compare first half-total endpoints and flag differences of at least three hours. Multiple pulses can hide timing differences. Air within ±1°C during a snowy hour raises a phase caution. Both products share a 7:1 conversion and can be wrong together. No probability, calibrated accuracy or forecast-history input.

Seven dates share one scale with a 30 cm minimum ceiling and a 15 cm guide. IFS low/high requires all bin-end temperatures independently of snow. Date seven remains visible if an aging 170-slot IFS axis falls short. Missing values stay distinct from zero. A stronger [later IFS opportunity](screens/later.jpg) is labeled separately. Forecast and detail preserve fixed 24/48/72 h totals, 49 rolling 24 h starts within 72 h, maximum matched and individual potential and unmatched IFS, including interior gaps.

## Air and station clocks

The selected UTC hour updates the chart, valid time, sampled states and same-hour model contrasts. Now follows the current hour. Next opening follows the civil boundary. Next 48 h adds a 49-position timeline from the current hour through +48. Cold or warm requires evidence across one continuous multi-sample interval. Show resolved crossings and zero layers on the common scale, mark off-scale features and hatch unsupported terrain, gaps and model limits. The detail preserves exact intervals and provenance. Multiple levels can indicate an elevated warm layer. Crossing direction, precipitation type and snowline cannot be reconstructed from these diagnostics.

Measured contrast uses only the service-provided pair. The API requires fresh Lodge and Nelson and searches for a Nelson reading within 30 minutes. Summit freshness is independent. Current observations stay dated when the forecast moves. The 48-hour peak is dated in Forecast and each model is paired only on matching timestamps. Geographically separated thermometers cannot establish a vertical profile.

The [station regression](../../tests/test_station_clock.py) feeds descending and advancing synthetic rows into the actual parser and SQLite/API path. The newest usable timestamp wins, even if some metrics are missing. Offset-free labels still use Nelson civil time. A station already older than two hours at every retrieval can remain stale indefinitely as rows advance. Aggregate freshness follows the youngest station. Neither finding proves the offset's cause. The two-hour cutoff is inclusive. Keep the clock gate off. To resolve the cause, seek provider confirmation of timezone, averaging interval, timestamp meaning and normal publication delay. If separately authorized, compare the newest two redacted labels at the existing check cadence against parsed UTC, server receipt and display ages. Check for malformed, future and wind-only rows before attributing a lag to a sensor. No additional polling, retained diagnostics or correction here.

## Refresh and graphics

- Visibility, intersecting frame return, persisted page return, browser resume, network restoration and long timer gaps converge on one local weather/status GET pair. A 100 ms debounce and 500 ms wake guard reduce duplicates. Generation changes cancel publication from old reads and manual refreshes. A failed read clears active data. Polling recovers on the ordinary interval. Status checks during existing cooldowns remain local.
- Within a page, reject regressing service time, responses at least 15 seconds late and snapshots falling more than a minute behind elapsed time. This assumes the first no-store response has a valid service clock. Significant clock skew needs operator investigation. Only the explicit Refresh Data action can POST. No provider budgets changed.
- Guidance stays on demand. Clear on exit and expiry. Use service cache lifetime minus client elapsed time. Sherpa identity includes path, cycle, file update and cache deadline. Validate the numeric cycle path, MIME, size and dimensions, decode in memory, draw only the current generation and close the bitmap. Hide and clear failed pixels. Retry after 15/30/60 seconds at the next eligible metadata check. A change in file time under the same cycle forces a reload. Identical metadata cannot prove content changed. Retain official fallback links and no durable Avalanche Canada content.

## Webcams

Current keeps the selected still. Refresh respects the existing ten-minute per-camera reuse period. Browser load time describes the retrieval. Capture time remains unknown. Preserve direct selection, enlargement, horizontal swipe, focus return, saved camera and separate DriveBC treatment. The five opted-in time-lapse destinations use only the following official fixed mapping.

| Camera | External destination |
|---|---|
|Lodge|https://webcams.skiwhitewater.com/webcams/time-lapse/lodge.gif|
|Summit|https://webcams.skiwhitewater.com/webcams/time-lapse/summit.gif|
|Glory|https://webcams.skiwhitewater.com/webcams/time-lapse/glory.gif|
|Snow Plot|https://webcams.skiwhitewater.com/webcams/time-lapse/weatherstick.gif|
|Raven|https://webcams.skiwhitewater.com/webcams/time-lapse/raven.gif|

Normal standalone tabs use a user-activated external anchor with opener and referrer isolation. Fullscreen and embedded surfaces retain the address/copy dialog and the selected still. No automatic GIF request, proxy, archive, recording or assumption that the filmed ruler is the reported board. The [physical return path](../../deploy/pi/wall-external-viewing.md) still needs launcher and Companion qualification.
