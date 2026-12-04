# Wall layout and profile review

The captures use synthetic weather and camera stills in the existing cross-origin fixture. The child reserves 96 CSS px for the fixture dock. A 1,080 px shell therefore gives Mountain 984 CSS px, and a 900 px shell gives it 804 CSS px. All five tabs fit at both heights. At 720 px, Overview, Forecast and Webcams scroll inside the child. Screenshots of that height show the initial view.

| Tab | 1920 × 1080 dark | 1920 × 1080 light | 1920 × 900 dark | 1920 × 720 dark |
| --- | --- | --- | --- | --- |
| Overview | [Dark](1080-overview-dark.jpg) | [Light](1080-overview-light.jpg) | [900](900-overview-dark.jpg) | [720](720-overview-dark.jpg) |
| Forecast | [Dark](1080-forecast-dark.jpg) | [Light](1080-forecast-light.jpg) | [900](900-forecast-dark.jpg) | [720](720-forecast-dark.jpg) |
| Webcams | [Dark](1080-webcams-dark.jpg) | [Light](1080-webcams-light.jpg) | [900](900-webcams-dark.jpg) | [720](720-webcams-dark.jpg) |
| Avalanche | [Dark](1080-avalanche-dark.jpg) | [Light](1080-avalanche-light.jpg) | [900](900-avalanche-dark.jpg) | [720](720-avalanche-dark.jpg) |
| Sources | [Dark](1080-sources-dark.jpg) | [Light](1080-sources-light.jpg) | [900](900-sources-dark.jpg) | [720](720-sources-dark.jpg) |

The [no-crossing fixture](1080-overview-no-crossing.jpg) returns a valid GFS hour with an empty crossing list. The profile uses a neutral label that distinguishes it from unavailable coverage. The normalized payload contains neither the sign of the sampled temperatures nor enough evidence to assign one uniform state to the column.

The installed iframe's CSS dimensions, browser zoom, effective scale and dock overlap still need physical measurement. Those measurements belong to the Wall Dashboard workstream if they limit the child below the tested fit. The iframe, dock and kiosk configuration are outside this change.

Reproduce using the repository's Playwright installation.

```sh
CHROMIUM_PATH=/usr/bin/chromium python -B review/wall-layout-profile/capture-wall.py
```
