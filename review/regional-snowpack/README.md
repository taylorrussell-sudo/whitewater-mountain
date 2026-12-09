# Regional snowpack · offline visual review

The prototype adds a compact Redfish Creek summary beside the existing Snow report and Snow forecast. The resort base remains in Snow report, with its Summit snow plot attribution. The synthetic weather and Redfish fixtures have independent dates. Both detail designs use the same data, chart and controls. Review code loads only through the loopback preview.

## Integration recommendation

| Design | Interaction | Trade-off |
| --- | --- | --- |
| **A · Forecast-style detail dialog (recommended)** | Open from **Season detail** on Overview or **Regional snowpack** on Forecast. The date, metric and season selection stay in the dialog when it is reopened. Close returns focus to the originating button. | Matches the existing Forecast detail structure. The readout sits next to the chart on wall and below it on mobile. The smaller wall plot has less room for day-by-day inspection than B, so the slider and exact date readout matter. |
| **B · Dedicated detail view** | The same entry points open a full-width dashboard view with Back and the existing tab bar. Back returns to the originating view. | Gives the wall chart more horizontal space. Mobile gains little chart width and uses more vertical space for the dashboard shell. Navigating to another view carries a higher interaction cost for a quick check. |

Keep the existing five tabs. Place the compact regional card after the two Whitewater snow cards and use the shared Forecast-style dialog for integration. At 900p, the Overview, Forecast and default detail fit above the 96 px wall dock. On phones, stack the cards in the same order and let the details scroll when necessary. Place general context beside or immediately after the chart and keep source, freshness and methods under an expandable disclosure. Repeat physical checks if the owner approves an integration after v0.5.3 acceptance.

Select Depth (cm) or SWE (mm), then optionally select one of the previous three water years. Tap the plot or move the **Inspect date** slider. The slider accepts arrow keys, Home and End. The readout shows the current observation and time, same-date median, percentage, signed difference, reference count and optional previous reading. **As of** returns to the fixture date. Gaps split the individual curves and the historical band. The tooltip-free readout remains available as the chart updates.

## Screenshots

Wall captures include the dock. The Overview and dedicated view phone images document the scrollable extent at 390 CSS px. Phone dialog captures show the actual 390 × 844 viewport. Details show SWE and the independent 2025–26 comparator.

| Viewport | Overview | A · Dialog | B · Dedicated view |
| --- | --- | --- | --- |
| 1920 × 1080 | [Dark](1080-overview-dark.jpg) · [Light](1080-overview-light.jpg) | [Dark](1080-dialog-dark.jpg) · [Light](1080-dialog-light.jpg) | [Dark](1080-page-dark.jpg) · [Light](1080-page-light.jpg) |
| 1920 × 900 | [Dark](900-overview-dark.jpg) · [Light](900-overview-light.jpg) | [Dark](900-dialog-dark.jpg) · [Light](900-dialog-light.jpg) | [Dark](900-page-dark.jpg) · [Light](900-page-light.jpg) |
| 390 × 844 | [Dark](phone-overview-dark.jpg) · [Light](phone-overview-light.jpg) | [Dark](phone-dialog-dark.jpg) · [Light](phone-dialog-light.jpg) | [Dark](phone-page-dark.jpg) · [Light](phone-page-light.jpg) |

## Reproduce locally

From the repo root:

```sh
python -B review/regional-snowpack/preview.py
```

Open `http://127.0.0.1:8789/` for the dashboard or `http://127.0.0.1:8790/` for the wall frame. Append `#snowpack-page` to either URL to try B. The runner serves synthetic weather and camera assets from the existing review fixture and introduces no observation fetches. The prototype uses the dashboard's existing theme tokens, standalone selector and wall theme mechanism.

```sh
python -B review/regional-snowpack/make_fixture.py > /tmp/whitewater-snowpack-fixture.json
cmp /tmp/whitewater-snowpack-fixture.json review/regional-snowpack/fixture.json
python -B -m unittest analysis.test_snowpack
CHROMIUM_PATH=/usr/bin/chromium python -B review/regional-snowpack/check_browser.py --capture
```

The last command runs screenshot and touch checks for both themes and alternatives at the three review sizes, plus the 320 px phone layout. Omit `--capture` to check without rewriting the images. It uses the existing Playwright dependency from `tests/requirements.txt`.

The generator builds fictional daily snow depth and SWE from piecewise seasonal profiles and deterministic year-to-year and day-to-day variation. The fixture deliberately includes season gaps, low historical support, a separate leap-day slot, a zero baseline and three distinct previous seasons. Station identity and site metadata come from the research. All values and availability patterns in the browser fixture are synthetic. The same comparison functions accept private previously acquired hourly source editions. [Historical findings and refresh proposal](method-and-refresh.md) · [Offline procedure](../../analysis/README.md#regional-snowpack)
