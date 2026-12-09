# Whitewater atmosphere · offline visual review

Open **Atmospheric detail** from the existing Mountain profile card or Forecast. The Overview keeps the four elevation landmarks and uses dashed lines for supported 0°C features. The adjacent model strip shows the sampled intervals, unsupported space and below-terrain mask. Mountain elevations are geometric metres. The separately labeled model features and strip use geopotential metres. Station readings have their own times and sit below the graphic. The snow report, forecast and webcam fixture retain their independent November 26 example; the atmospheric examples are dated December 9.

| Layout | Interaction | Trade-off |
| --- | --- | --- |
| **A · Shared detail (recommended)** | Overview and Forecast open the same Atmospheric detail. Inspect the chart, then scroll to surface observations and point forecasts at the same selection. | One entry and one time selector. The evidence disclosure keeps methods out of the main reading path. Surface context sits below the chart on phones. |
| **B · Separate details** | Select **B · Separate details** in the review. Overview opens **Freezing-level outlook**. Forecast has separate freezing and surface temperature buttons. The freezing dialog can open surface temperatures and return to the selected chart. | Gives station comparisons their own space. The second dialog interrupts comparison and adds navigation to see both sources. |

Both alternatives use the same chart, scenarios, time steps and source labels. Use the shared dialog in a later integration. Keep the Overview free of a new card or tab, keep the Forecast time trends as their own chart, and move production contrast timing/sky evidence and 0°C methods into disclosures. The review selector is for comparing layouts during this sprint.

## Try the fixtures

Run from the repository root:

```sh
python -B review/atmosphere/preview.py
```

On the machine running the script, open `http://127.0.0.1:8791/` for the dashboard or `http://127.0.0.1:8792/` for the wall fixture with its dock. Use **Example**, the valid-time selector or the previous/next buttons. **Profile evidence** expands the pressure brackets, missing/terrain levels, gradients and method notes. The phone detail scrolls inside the dialog. **Esc** or **Close** returns to the entry point. The runner serves synthetic camera and weather fixtures and injects its review assets only on loopback. The existing source links remain user-initiated.

The thirteen examples cover single/multiple crossings, all-warm/all-cold samples, a subzero inversion, a warm layer bounded by cold air, a missing pressure sample, model terrain masking, lower-layer gaps, an exact-zero span, a provisional positive station contrast with no profile, and stale and mismatched readings. Each has three fictional forecast valid hours. Station readings stay anchored to the scenario's as-of time when a future forecast hour is selected. The examples supply no real-event counts or skill evidence.

```sh
python -B -m unittest analysis.test_atmosphere
CHROMIUM_PATH=/usr/bin/chromium python -B review/atmosphere/check_browser.py --capture
```

Omit `--capture` to run the interaction checks without writing images. The checks use Playwright, actual Chromium touch events, keyboard disclosure and focus return, and block network requests outside the two fixture origins. Tests include both themes at 1920 × 1080, 1920 × 900 and 390 × 844, plus 320 × 740 in dark. The wall Overview fits above the existing 96 px dock.

## Screenshot matrix

The shared detail shows the warm layer between cold layers. The separate freezing view shows a missing pressure level and a split trace. Its companion surface dialog shows why time-aligned point contrasts and the pressure-profile inversion are different evidence. Phone Overview captures the scrollable page; detail images show the actual phone viewport.

| Size | Overview | A · Shared | B · Freezing | B · Surface |
| --- | --- | --- | --- | --- |
| 1920 × 1080 | [Light](1080-overview-light.jpg) · [Dark](1080-overview-dark.jpg) | [Light](1080-shared-light.jpg) · [Dark](1080-shared-dark.jpg) | [Light](1080-separate-light.jpg) · [Dark](1080-separate-dark.jpg) | [Light](1080-surface-light.jpg) · [Dark](1080-surface-dark.jpg) |
| 1920 × 900 | [Light](900-overview-light.jpg) · [Dark](900-overview-dark.jpg) | [Light](900-shared-light.jpg) · [Dark](900-shared-dark.jpg) | [Light](900-separate-light.jpg) · [Dark](900-separate-dark.jpg) | [Light](900-surface-light.jpg) · [Dark](900-surface-dark.jpg) |
| 390 × 844 | [Light](phone-overview-light.jpg) · [Dark](phone-overview-dark.jpg) | [Light](phone-shared-light.jpg) · [Dark](phone-shared-dark.jpg) | [Light](phone-separate-light.jpg) · [Dark](phone-separate-dark.jpg) | [Light](phone-surface-light.jpg) · [Dark](phone-surface-dark.jpg) |

[Method, data availability and past events](../../research/atmosphere/method.md) · [Integration roadmap](../../research/atmosphere/roadmap.md)
