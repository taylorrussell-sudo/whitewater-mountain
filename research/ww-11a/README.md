# WW-11A · What expert weather can add at Whitewater

30 December 2026 · Nelson time · Research proposal only

**Prioritize the Meteorological Service of Canada (MSC) Mountain Weather Forecast on Avalanche Canada.** Choose [Surface Analysis](https://avalanche.ca/weather/forecast), then the applicable period and **Kootenays and South Rockies**. The high-value information is where a system may intensify, when snow may start or stop and whether warming could change phase. The model map, the written weather interpretation and the avalanche bulletin have different purposes. There is no demonstrated local accuracy advantage.

| Decision | Finding |
|---|---|
| Publication | Daily in season. Three consecutive issue stamps at 16:00 PT. No verified scheduled morning issue or guarantee against revisions. The page date can be tomorrow. |
| Structured access | Avalanche forecasts are in the public API catalogue. Current docs require sign-in. No confirmed expert weather feed or Whitewater snow series. ECCC publishes usable numerical grid fields and regional precipitation periods separately. |
| Independence | Human interpretation and regional distinctions could add value. RDPS appears on Surface Analysis. Neither a second view of HRDPS nor expert judgment using overlapping data merits another model vote. |
| History | A public calendar preserves at least some regional text. [The December 29 issue](https://avalanche.ca/weather/forecast/2026-12-30) was recoverable. It did not single out Whitewater. Archive viewing conveys no extraction or retention rights. |
| Fastest improvement | Put regional weather beside the Lodge comparison through an existing official link and a route to the existing bulletin weather section. Make the time mismatch obvious. After scope confirmation, show eligible cached weather context there. Preserve both model amounts. |
| Dependency | Confirm current API migration and written scope with Avalanche Canada and MSC before ingesting new content. Keep verification history separate. |

[Evidence and December case](evidence.md) · [Implementation and permission inquiry](design.md) · [Synthetic screen review](screens.md)

## Why the date matters

At 16:00 on Tuesday the newly issued Wednesday panel began at 05:00 Wednesday. Just **four of seventeen** hours aligned with the dashboard's overnight target. The older Tuesday night panel was closer to that target but came from Monday's issue. A single “latest forecast” badge would hide the gap. Show the applicable part of each period, its issue date and any missing coverage. Never prorate regional precipitation.

## Baseline inspected

Branch point is main after PR #47, `a4e7125fdbb18bd7e35e119155c1ca6b7de66cdf`. The application files below match frozen `55bc4b5ce914e42fd554a6e4f5c9a230eef8bb65` for index, dashboard, sources and backcountry. Archive v1 `6f99edd726585a3a8de4254bbc2ab0b97497cb21` is an ancestor. The owner's accepted v0.7.1 and HA v0.3.0 status supersedes older candidate language in the root README. The reported 217 captures per model are context only. No host or capture inspection.

* [Sources](../../mountain_service/sources.py) requests two points with target elevations, explicit models and hourly snow depth increments. [Dashboard](../../mountain_service/dashboard.js) computes windows and agreement. [Markup](../../index.html) already has the snow comparison dialog and regional link.
* [Backcountry](../../mountain_service/backcountry.py), [service](../../mountain_service/api.py) and [qualification](../../review/v0.6.0/source-qualification.md) separate disposable products from the numerical archive. The old point URL in code does not prove continued keyless support.
* [December 4](../avalanche-canada-freezing-level/sources.md), [December 6](../forecast-intelligence-followup/eccc.md), [snowfall review](../regional-snowpack-forecast-intelligence/snowfall-and-atmosphere.md), [profile method](../atmosphere/method.md) and [WW-10A](../../handoffs/2026-12-30_0847_ww-10a-snowfall-replay.md) constrain what can be compared. No production, archive, tracking or deployment change is proposed on this branch.
