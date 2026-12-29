# WW-08B · Mountain v0.7.1

**Review only. Block activation until the authenticated host recognizes the new renderer.** The owner reports active v0.7.0 pending physical acceptance and finalization, with household integration 0.2.0 and its targeted recovery complete. No device was queried.

[Release contract and camera follow-up](HOST.md) · [Browser and test record](TESTS.md) · [Staged releases](release.json)

## Before and after

Synthetic data at 08:05 Nelson time, 29 December 2026. These are full Chromium captures. The wall uses the repository's simulated parent and dock. The camera is a bundled sample. The preview banner comes from the harness.

|View|v0.7.0|v0.7.1|
|---|---|---|
|390 × 844 dark|[Overview](screens/before-phone.jpg)|[Overview](screens/after-phone.jpg)|
|430 × 844 light|[Overview](screens/before-light.jpg)|[Overview](screens/after-light.jpg)|
|390 dark|[Forecast](screens/before-forecast.jpg)|[Forecast](screens/after-forecast.jpg)|
|390 dark|[Snow detail](screens/before-detail.jpg)|[Snow detail](screens/after-detail.jpg)|
|1920 × 1080 dark|[Wall](screens/before-wall.jpg)|[Wall](screens/after-wall.jpg)|

## Reading the dashboard

- **Snow.** Ordinary values use nearest whole centimetres. A positive trace reads <1 cm, dry reads 0 cm and an incomplete total uses a dash or Unavailable. Rounding up across 5, 10, 15, 25 or 40 cm instead shows a less-than sign. A split around 15 can therefore read “<15–15 cm”. Equal display endpoints collapse. The model breakdown still distinguishes dry, trace and incomplete data. Hourly rows, model spread, reports, accessible labels and rolling totals follow the same convention. Rounded bins need not add to displayed totals. The calculation still sums full precision before classification, comparison and display.
- **Week.** Seven equal day buttons share one zero baseline. At card widths up to 540 px, read IFS above HRDPS in legend order, followed by the bars, stacked IFS low and high, then hours. A missing model has a dash. Wider cards show the range and name a lone model. Tap for the exact interval and coverage. The shaded column with a top rule identifies the preferred opening, which need not have the tallest individual bar.
- **Scale.** The largest unrounded covered total sets the ceiling. Round it up in 1 cm increments through 5 cm, 5 cm increments through 25 cm and 10 cm increments above that. Minimum ceiling 1 cm. Heights use unrounded amounts with no artificial minimum. A very small trace can be subpixel, so the trace text matters. The 15 cm household reference appears as a line only within range. Otherwise the legend says it is above scale. The quiet example peaks at 4.9 cm on a 5 cm scale.
- **By opening.** The evening forecast starts at 16:00 or the first remaining full hour, whichever is later. Exactly 08:00 still has one future hour. Between 08:00 and 09:00 the existing full bin ending at 09:00 is shown in progress across Overview, week, model comparison and detail. No remainder estimate, prorating, ranking credit or new powder qualification. At 09:00 the target advances. The first chart day can include daytime snow before 16:00.
- **Different totals.** The best paired full opening uses the higher of the competing *lower* model totals, with the existing imminent and single-model rules. Fixed totals start at the first whole hour at or after the check. Rolling peaks can start at any of 49 hourly positions. The paired peak maximizes the higher forecast among complete pairs. The individual comparison can also use unpaired windows. IFS-only guidance is identified. Agreement still describes two deterministic products sharing a conversion assumption. It cannot measure accuracy.
- **Phone and details.** Refresh shares the header. Check time, status counts, station exceptions, errors, budget and refresh results remain accessible. Model cells keep units with amounts. Selected results and timing precede expandable coverage, other periods and methodology. The Summit report button still jumps to the dated report. Air detail explains multiple crossings and unsampled elevations. The existing illustration and timeline retain their elevation scale. Summit shows station context and eligible wind without a fabricated forecast. Weather & Avalanche reuses the selected, dated GFS air assessment with a snowline caution. Ratings, validity, regional descriptions and official sources remain independent.

## Why advancing mountain observations can stay stale

The [parser](../../mountain_service/whitewater.py) reads offset-free month/day/hour/minute labels under its existing Pacific convention. It considers the current and previous local year and accepts nonfuture observations at most 48 hours old. It checks column names and units, skips misaligned rows and rows with no usable temperature, speed or direction, and takes the newest usable time per station. A newer wind-only row can win. Duplicate timestamps or schema rejection can prevent a new snapshot. The [source](../../mountain_service/sources.py) is hourly subject to spacing, cooldown and backoff. A check just before publication can reuse an older row for another cycle.

The [API](../../mountain_service/api.py) ages each station from valid time. Exactly 120 minutes is fresh, 120 minutes plus one second is stale. Aggregate station status follows the youngest eligible row. The [synthetic reproduction](../../tests/test_station_clock.py) successfully saves new data with already-old rows. At 08:05, 06:00 and 05:00 are 125 and 185 minutes old. At 08:19 they are 139 and 199 minutes old. Independent 07:55 Nelson CS is only 10–24 minutes old. The renderer retains last-known temperatures but suppresses stale wind even when the sample contains speed. Missing wind alone cannot diagnose a parser fault.

The [December source notes](../../DATA_SOURCES.md#v052-freezing-guidance) do not establish the controller timezone. If labels actually used UTC−08 instead of the assumed UTC−07, the apparent ages would be inflated by one hour. That hypothesis alone would still leave the 05:00 row stale at 08:05. Publication lag, end versus start of an averaging interval, collection phase, rejection or collection failure remain possible. No clock, gate, cadence or freshness change is justified.

**Smallest later diagnostic, under separate approval.** Locally compare two consecutive normally scheduled checks. Record only the service UTC time and Nelson offset, check and last successful retrieval times, outcome category and retry delay, and per station the normalized label, UTC valid time, age, status and field-presence flags. If the selected label lags, compare with the newest two source time labels and row rejection reasons transiently during an already scheduled read if available. No forced requests, page copies, logs, URLs, identifiers or retained new data. Seek independent confirmation of clock, averaging and publication convention before any correction.
