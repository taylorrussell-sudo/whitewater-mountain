# Whitewater Mountain v0.5.3 release candidate

Production v0.5.1 remains operational. Merged v0.5.2 awaits its separately approved deployment and physical acceptance. This candidate starts at main `a21ea4b61e866e54bfd16da203529bee50dd493f` and incorporates the direction from PRs [#26](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/26), [#27](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/27), [#28](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/28), [#29](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/29) and [#30](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/30).

## Snowfall windows

- The private Overview displays Whitewater's own overnight, 24-hour and base-depth figures from the 1,950 m Summit snow plot. The report update timestamp records publication. The observing cutoff remains unverified.
- The Lodge forecast window is **4 p.m. to 9 a.m.** in Nelson civil time. The 9 a.m. lift opening is a dashboard assumption, including outside the ski season. Before 9 a.m. the product targets that morning. At and after 9 a.m. it targets the following morning. Before the evening starts it presents the whole window. Once the window is underway it presents the remaining complete hours, starting at the first whole-hour boundary at or after the dashboard's time. Between 8 and 9 a.m. a partial final hour can leave no usable bins.
- Snowfall values are hourly totals stamped at the end of the preceding hour. Include all bins ending **after the start and through the end**. Skip elapsed and partially elapsed bins. The display never adds any model bin to the reported snow, and it never uses the report update time as a forecast cutoff. A null, missing or invalid bin, stale model or shorter horizon suppresses that model's total. Numeric zero is valid.
- The next 24, 48 and 72 hours in Forecast start at the same whole-hour boundary for both models. A dash means a complete total could not be computed. The Overview rounds to the nearest whole centimetre. The source-labelled Forecast table displays up to one decimal place. The span shows the two model values as a measure of disagreement. It carries no calibrated probability, skill rating, weight or model preference. The pre-existing IFS-only extended outlook and rolling powder product remain separately attributed.
- Nelson civil time uses historical Pacific daylight transitions before March 8, 2026 and permanent UTC−07:00 from the March 2026 transition onward. Before the policy change, the overnight window across clock changes can have 16 or 18 whole hours. After the change an unelapsed window has 17.

## Freezing elevation and temperatures

GFS provides atmospheric dry-bulb 0°C guidance for a model column. The schematic shows resolved crossings and exact-zero bands on the station elevation scale. Hatching marks the area below the lowest usable sample when the existing diagnostics provide one. A missing crossing can reflect an unsampled layer or a profile gap. The hourly detail lists assessed intervals with their own coverage. Legacy profiles still work with the lowest sample labelled unavailable. The Whitewater observed surface-estimate clock gate remains disabled by default and requires independent station-clock evidence before activation.

Forecast shows Nelson and Lodge air temperatures on a shared time and temperature scale. Solid IFS and dashed HRDPS series preserve hourly gaps. Fresh station readings can appear as separate dots at their own valid times, and stale readings remain labelled in text. Summit Top is measured-only. The existing temperature-contrast analysis stays available in its detail dialog. [Research limits](../../research/mountain-verification/README.md)

## Visual evidence

All screenshots use synthetic loopback weather and original camera fixtures. Wall captures use the existing 96 px dock fixture. Phone captures show the full scrollable page at a 390 × 844 viewport.

| Viewport | Overview | Forecast |
| --- | --- | --- |
| 1920 × 1080 | [Light](1080-overview-light.jpg) · [Dark](1080-overview-dark.jpg) | [Light](1080-forecast-light.jpg) · [Dark](1080-forecast-dark.jpg) |
| 1920 × 900 | [Light](900-overview-light.jpg) · [Dark](900-overview-dark.jpg) | [Light](900-forecast-light.jpg) · [Dark](900-forecast-dark.jpg) |
| 390 × 844 | [Light](phone-overview-light.jpg) · [Dark](phone-overview-dark.jpg) | [Light](phone-forecast-light.jpg) · [Dark](phone-forecast-dark.jpg) |

Reproduce the captures with `CHROMIUM_PATH=/usr/bin/chromium python -B review/v0.5.3/capture.py`. The existing [fixture preview](../v0.4.1/README.md) also renders the candidate from the current checkout.

## Compatibility and recovery

The change reads the existing private dashboard API. The collector schedule, refresh budget, application database, archive schema/writer/handoff and installed configuration use their existing contracts. The independently pinned forecast archive can remain in place through an authorized app-only upgrade or rollback. The candidate proposes no backup or recovery change.

Retain the approved pre-upgrade release and verified System snapshot. Any future activation goes through the permanent upgrade utility's preflight, pending physical acceptance and verified System finalization. Follow the existing rejection procedure if acceptance fails. The release is schema-compatible, so an app rollback uses the previous release pointer and existing state. Keep the independent archive pin and its established recovery procedures. [Pi upgrade and recovery](../../deploy/pi/README.md#one-command-activation-for-a-reviewed-release) · [Forecast archive compatibility](../../deploy/pi/forecast-archive.md)
