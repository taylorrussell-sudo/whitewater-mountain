# Offline Forecast snowfall attribution

Open **Forecast → Snow and report detail**. The loopback runner adds a synthetic comparison to the existing modal. The seven examples illustrate amount, cold agreement, mixed phase, warming, a separate GFS warm layer, missing inputs and conversion sensitivity. They describe an example forecast window independent of the underlying dashboard's synthetic outlook. The existing Overview, observed report and Forecast controls come from the unchanged v0.5.3 page.

| Viewport | Dark | Light |
| --- | --- | --- |
| Wall, 1920 × 1080 with dock | [Expanded evidence](wall-dark.jpg) | [Expanded evidence](wall-light.jpg) |
| Mobile, 390 × 844 | [Collapsed evidence](mobile-dark.jpg) | [Collapsed evidence](mobile-light.jpg) |

From the repository root:

```sh
python -B review/snowfall-attribution/preview.py
```

Use `http://127.0.0.1:8786/` for the dashboard and `http://127.0.0.1:8787/` for the wall frame on the machine running the preview. All forecast and observation values served by this runner are synthetic. The app displays one accumulation window at a time with the same required support for both models.

```sh
CHROMIUM_PATH=/usr/bin/chromium python -B review/snowfall-attribution/check_browser.py
```

The capture script blocks external browser requests. It verifies that Overview has no attribution card, the Forecast control opens the existing modal, all seven fixtures are selectable, and expanding evidence and dismissing the modal work with the keyboard. It checks touch target height, light/dark mode and horizontal fit at 320, 390 and 1920 CSS px. The prototype provides qualitative model agreement and does not score forecast accuracy. [Method and research](../../research/snowfall-attribution/README.md)
