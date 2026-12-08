# Regional snowpack and forecast intelligence · 2026-12-08 UTC

Development starts at main `04f1b68b1f3c36e91571a2a0674195e0703ea527`. Production v0.5.1 remains operational per the owner. v0.5.3 incorporates v0.5.2 and is merged. Physical acceptance and deployment await the owner's return. The owner reports that the independent point archive continues collecting.

| Study | Result |
| --- | --- |
| [Redfish Creek snowpack](snowpack.md) | At Dec 8 00Z, 86 cm depth and 227 mm SWE were 62% and 52% of their 20-year date-specific medians. Both were below p10. A second basin can provide complementary regional context, with limited evidence for Whitewater representation. |
| [Snowfall and atmosphere](snowfall-and-atmosphere.md) | Open-Meteo uses a fixed 7:1 conversion in both sampled products. Matched native HRDPS identified a large elevation-dependent change in the phase returned at Nelson. A Lodge IFS/HRDPS comparison showed that precipitation amount explained most of the difference in that one event. WCS and WMS corroborated both WEonG melting categories in wet cells. |
| [Archive coverage and priorities](archive-coverage.md) | Preserve already sighted forecasts. Future admission priorities are otherwise discarded GFS profiles, point precipitation/solid water and a qualified independent fresh-snow observation. Prefer licensed backfill where it preserves the needed support. |

## Prior work carried forward

- [#25](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/25) qualified Avalanche Canada weather information for link-only use and identified the separate ECCC column and snow-level paths.
- [#26](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/26) implemented visible GFS coverage and a clock-gated surface estimate. The clock gate stays disabled.
- [#27](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/27) left Whitewater clock and Hall Creek recurring terms unresolved, and scoped compact WCS, WEonG field checks and Nelson verification.
- [#28](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/28) added an offline archive-copy verifier and documented WCS footprint/metadata gaps.
- [#29](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/29) documented retrospective product gaps and event-dependent model behavior in Nelson.
- [#30](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/30) found complementary temperature performance at mountain sites and left fresh-snow interval qualification and compact-WCS acceptance open.
- [#31](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/31) merged the before-lifts product, matched snowfall windows, GFS coverage and temperature trends. No new forecast weighting is proposed.

## Future dashboard, after v0.5.3 physical acceptance

- Keep the Whitewater snow report in its current position and add **Regional snowpack · Redfish Creek, 2,100 m** as a secondary Forecast detail. Use station valid time and data freshness. Show depth and SWE in their own units with a simple current-season trace, daily median and p10–p90 band. Overlay at most one complete previous season initially, with an option to inspect other seasons. Break lines at missing dates, show sample count/reference period and explicitly label **% of historical median**. Keep percent of mean in details only if needed. Identify current data as provisional. Withhold the badge when the selected date or reference is unavailable. Put source credit and the location caveat in the detail. No fresh-snow totals derived from pack changes.
- Keep the v0.5.3 matched before-lifts and next 24/48/72 h windows. In a snowfall detail row for each model, place cm alongside total and solid water, with modeled air and wet-bulb temperatures where useful, the adjusted elevation and time support. Explain the fixed 7:1 conversion and qualify phase when either model is near freezing or the phase differs. Show unavailable for incomplete windows and avoid averaging models. Present any verified native phase or melting-height guidance as a separate source and retain existing link-only options.
- On the elevation schematic, preserve GFS atmospheric dry-bulb crossings, open gaps and sampled range. Keep a future wet-bulb or phase or WEonG diagnostic in separate labelled detail with a wet gate and explicit category/valid time. Measured surface contrasts stay distinct. Avoid packing another top-level card onto the wall until embedded layout and touch acceptance can be repeated. An inversion signal does not set precipitation phase or snow quality.

The recommendations require further source qualification, implementation review and separate approval. This PR contains offline code and research only. [Offline procedure](../../analysis/README.md#regional-snowpack) · [Backlog](../../BACKLOG.md)
