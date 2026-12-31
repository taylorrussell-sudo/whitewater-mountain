# WW-12A · Browser evidence

[Review and screenshots](README.md) · [Raw measurements](measurements.json) · [Layout checks](audit.js) · [Browser driver](capture.py)

## Reproduce

Verified GitHub main and merged [PR #52](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/52) at `8372fae4fe0b5f3dc18926e482027d709ab70fa0`. The initial workspace was one merge behind. The branch starts at the verified merge. Runtime files are unchanged. The dashboard script matches [WW-11A.1's manifest](../ww-11a-1/manifest.json).

From the checkout root, with Python 3.12.14, Playwright 1.62.0, system Chromium 156.0.8078.79 and Node 24.22.3 as used here, run the following. Chromium defaults to /usr/bin/chromium or use CHROMIUM_PATH. Regeneration writes only this review's snapshots, measurements and screens. No package installation is needed to view the prepared site.

```sh
node --test tests/decision.test.cjs
cd review/ww-12a
python3 -B fixtures.py
python3 -B capture.py
```

[fixtures.py](fixtures.py) extends the existing loopback review harness. The baseline serves the unmodified private dashboard logic with preview labeling and the repository's intercepted camera samples. A synthetic clock and the same generated hourly series, observation timestamps, report, station temperatures, GFS coverage and Lodge image feed both sides. [project.cjs](project.cjs) follows the existing test's source-slice method to run the unchanged snowPlan and summitReport in Node. It exports exact bar inputs, formatted endpoints, hours, categories and chosen date to [fixtures.js](fixtures.js). No model is recalculated by the prototype. For normal snow both current renders asserted 2–3 cm overnight, 14 cm fixed 72 h and Monday IFS 8 / HRDPS 10 cm. The baseline does not request the regional bulletin on Overview. Only the proposal adds the invented complete text. Current phone uses the existing standalone full-page harness. Compare the proposed sheet for content and the separate viewport for the dock.

## Results

**288 layout checks passed** — 15 static cases × 2 themes × 9 sizes plus the opening and range modes in light at each size. All 20 existing Node decision tests passed. The sweep produced zero page errors, zero attempts outside its loopback origin, zero horizontal overflow failures and zero card boundary failures. Seven buttons stayed on one row at every size. The wall had zero extra vertical pixels in all 32 checks. The two baseline shots use the existing separate local-only interceptor, including fulfilling resort image URLs from the fixture folder before network access.

| CSS viewport | Usable height | Normal content height | Bottom of regional card | Effective still width |
|---|---:|---:|---:|---:|
| 1920 × 1080 | 984 | 984 | 401 | 559 |
| 1440 × 900 | 804 | 949 | 396 | 433 |
| 1366 × 768 | 672 | 945 | 393 | 408 |
| 1024 × 768 | 672 | 1738 | 641 | 462 |
| 768 × 1024 | 928 | 1694 | 605 | 344 |
| 430 × 932 | 836 | 2134 | 747 | 386 |
| 390 × 844 | 748 | 2088 | 737 | 346 |
| 375 × 812 | 716 | 2088 | 734 | 331 |
| 320 × 640 | 544 | 2065 | 737 | 288 |

Rounded CSS pixels at device scale 1. The wall's cards end at y=935, with the footer inside the 984 px dashboard and the simulated dock beginning at y=1000. The existing 96 px reservation applies throughout. Shorter displays scroll vertically inside the dashboard. At 390 and 430 the normal first three cards fit above the dock. At 320 the regional discussion needs scrolling. The retained 2:1 image grew from 456 × 228 to about 559 × 280 on the wall, roughly 50% more visible area, and from 338 to 346 px wide at 390. The full-page sheets are separate captures. Viewport checks used the fixed dock.

* **Geometry** — measured scroll/client boxes, card text ranges, control intersections and dock separation. A one-pixel tolerance covers subpixel text and client rounding. Long regional text has intentional internal overflow with a scroll cue and full dialog. No hidden overflow exemption for ordinary card copy.
* **Targets** — smallest visible Overview control dimensions were 44 × 44 CSS px, excluding the noninteractive dock facsimile. At 320, seven contiguous 44 px day columns consume 308 px by using the card padding. The slider measurement covers its input area, not its native thumb.
* **Contrast** — measured minimum HTML text contrast 4.88 to 1 light and 6.56 to 1 dark, rounded down. Computed foregrounds and ancestor background layers were composited to sRGB with canvas and compared by relative luminance. Wall headline snow is 70 px for the normal pair and station temperatures about 37 px. Smallest sampled HTML was 12 px except 11 px narrow navigation and demo control. SVG labels at 320 are about 10 px. Keep elevation detail available at larger scale and check these small labels on hardware.
* **Behavior** — checked gallery selection, camera enlargement and stepping, Escape, theme change, opening and 48 h controls, slider endpoints, day, expert, air, report, forecast and gallery dialogs. Confirmed absent expired/blocked/missing/cold copy, complete long copy, missing hours, stale station markers, dated previous report and no ranking credit for the final hour. Simulated time does not advance.
* **Corrections** — file URLs were blocked in this Chromium environment, so rendering uses loopback. Fixed clipped header labels, unsupported arrow glyphs, top row spacing, ambiguous 72 h labeling and a date mismatch in the morning fixture. The first full sweep caught a 5 px wall overflow with the 48 h slider. Reduced spacing in that mode and let the diagram shrink. Repeated all checks successfully.

Reviewed browser images at their native CSS scale, including the normal wall, model split, powder event, inversion timeline and phone layouts. The checks do not certify physical readability in five seconds, every text collision, dynamic type, native pickers, SVG/graphic contrast, focus visibility under every theme, all dialogs, screen readers or WCAG conformance. No iOS Safari, Companion, real HA chrome, alternate inset, kiosk, Pi, memory, provider, authenticated session or recovery testing. The SVG demonstrates selected synthetic columns, gaps and two crossings. Preserve production handling of other layers, unresolved intervals and off-scale readings. No live imagery, real bulletin, runtime configuration or private records were used.
