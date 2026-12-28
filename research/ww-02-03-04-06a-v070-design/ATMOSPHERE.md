# WW-03 · Air above the mountain

[Cold](screens/powder.jpg) · [Warm](screens/warm.jpg) · [One level](screens/single.jpg) · [Several](screens/contrast.jpg) · [Zero band](screens/band.jpg) · [Gaps](screens/broken.jpg) · [Station latency](STATIONS.md)

## One axis, three time choices

Retain a quiet silhouette with **vertical** position proportional to elevation. Horizontal separation is schematic. The study maps 400–2,200 m into 216 SVG units with y = 216 − 0.12(z − 400). Mark Nelson CS 535, Apex Nordic/access road approximately 936, Lodge 1,630 and Summit Top 2,002 m. Survey heights and model geopotential metres share an approximate reference axis. No conversion of delivered GFS heights by gravity. Keep Summit snow plot 1,950 m in snow only. No inferred road or Summit forecast.

* Now shows floor(server as-of UTC hour) explicitly and independent latest measured temperatures with individual time and availability. Detail retains the actual pair's date and both valid times even when different from latest stations. Production keeps available measured wind, provider names and measurement provenance. The study focuses on air temperatures.
* Next opening uses the exact next Nelson 09:00, no nearest-hour substitution. Show IFS and HRDPS signed Lodge minus Nelson temperatures at that instant. Keep observations at their original time in detail. Never move a station to a forecast instant.
* Next 48 h opens the shared sheet. The 49 instants include now through +48. Slide or step by one UTC hour. Printed date/time and selected state accompany the marks. Outlined unsupported slots, striped zero features, cool and warm spans. The current short product often ends early. Retain each supported series independently. On change preserve selection by UTC if still in horizon, otherwise announce and return to Now. Use one shared controller from Overview and Forecast. Avoid silently replacing a gap with the closest valid forecast.

## Rendering contract

Use [profile_coverage](../../mountain_service/sources.py#L119) at the exact index of `data.times`. Read `hourly_coverage` and `crossings` together. The derived 17-level GFS product masks levels at/below grid terrain, breaks across missing samples, rejects non-increasing heights and interpolates adjacent opposite signs. For brackets, z₀=z₁+(z₂−z₁)(−T₁)/(T₂−T₁). Exact zeros are separate features. The browser consumes results, without reconstructing absent raw temperatures. One nearest 0.25° pressure column cannot resolve all valley pools.

|Evidence in order|Draw and say|
|---|---|
|Stale snapshot, unavailable, missing index or null features|Withhold active shading and lines. Differentiate stale GFS, unavailable forecast and insufficient coverage from the state/reason. Retain independently qualified observations.|
|No adjacent usable pair|Insufficient sampled layers. Isolated dots, if shown, do not span a layer.|
|Empty features, contiguous assessed interval, all_below_zero or all_above_zero|Blue or warm wash over sampled span only. “All samples below freezing” or “All samples above freezing”. Give bottom and top. No inferred freezing height. A missing valley remains unresolved.|
|Disconnected intervals|Hatch between runs, below floor and above ceiling. Label each interval with its own sign if known. “Gap between cold and warm samples” only if opposite signatures exist. Suppress continuous all-column interpretation.|
|One linear_bracket|One dashed approximate 0°C line with rounded height. Neutral mixed shading either side unless direction independently encoded.|
|Multiple linear brackets|Show every line, heights in order, distinct leaders for collisions. “Multiple freezing levels”. An elevated warm layer is one explanation. The same pair of heights is also compatible with an elevated cold layer.|
|sampled_zero with equal bounds|Mark a sample at zero. Do not infer a sign change, even with other crossings.|
|sampled_zero with unequal bounds|Band from lower to upper with both edges and numeric range. Describe as consecutive samples at 0°C. Mixed features retain method labels individually in detail.|
|Legacy features without diagnostics|Keep supported positions, omit sign shading, state sample limits unknown. Never paint above/below the entire mountain from an empty legacy list.|

The implementation should clip to axis, print off-scale arrows and heights, use compact numbered markers with a text list for crowded crossings, and list terrain, pressure gaps, sample counts, retrieval, valid time and issue availability in detail. Attributes for SVG and equivalent text must expose these states at narrow widths. Respect the payload's sign limitation. A **confirmed** elevated warm nose needs independently resolved cold–warm–cold evidence in one continuous column. A future verified derivation could provide ordered signed subintervals. Today's `contains_zero_or_mixed` cannot supply this and the prototype deliberately shows uncertainty. Do not draw an invented warm lens, lapse curve or blanket “above mountain” line. Even all-warm samples do not establish a crossing overhead. Atmospheric colors apply to the sky. Land gives terrain context only.

## Contrast, qualification and time

Use the exact server pair rather than subtracting latest labels. [Station timing](STATIONS.md) specifies the two-hour validity, closest-within-30-minute gate, clock ambiguity and stale behavior. Label the pair “timing provisional” until resolved. No underlying pair means no difference. Keep observed surface interpolation off. A positive contrast means warmer at the Lodge, across about 13 km horizontal separation and 1,095 m elevation difference. Exposure, advection and cold drainage can all contribute. A negative contrast cannot exclude an intervening inversion. Even a completely subzero profile can have temperature increasing with height.

For forecast temperatures intersect exact finite UTC instants per model. Keep signed Δ in the selected time view. Show any peak only in detail with model, calendar date, start/end of search, matched hour count and earliest maximum. Restrict the default search to 48 h. Keep the extended horizon explicitly separate. Preserve existing provisional weak, notable and strong bins (>0, ≥3 and ≥6°C) as explained household contrasts only, pending owner review. Bracket onset and dissipation only at adjacent valid samples changing sign around the same positive run. Duration requires both brackets. No gap bridging, sunny Lodge, fog, road or snow quality prediction from Δ alone.

A dry-bulb zero aloft, surface freezing, a vertical inversion, wet-bulb zero, precipitation phase and the accumulating snowline are different quantities. Moisture, melting depth, refreezing, wind transport and ground conditions matter. A crossing near Lodge or air near 0°C during snow is a sensitivity cue. It cannot establish rain, a fixed snowline offset or travel safety.
