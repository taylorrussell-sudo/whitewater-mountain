# Whitewater Mountain v0.5.0 visual review

The screenshots use API-shaped synthetic weather, synthetic road and resort stills, and the cross-origin wall fixture. No provider receives a request during capture. The fixture dock represents the existing parent navigation.

| View | Light | Dark |
| --- | --- | --- |
| 1920 × 1080 wall, 96 px dock clearance | [Light](wall-light.png) | [Dark](wall-dark.png) |
| 1920 × 900 frame, 96 px dock clearance | [Light](iframe-900-light.png) | [Dark](iframe-900-dark.png) |
| 1920 × 720 frame, 96 px dock clearance | [Light](iframe-720-light.png) | [Dark](iframe-720-dark.png) |
| 390 × 844 phone, full-page capture | [Light](phone-light.png) | [Dark](phone-dark.png) |

The 1080 px wall fits the normal Overview above the dock. The reduced-height frames scroll inside Mountain. The phone stacks the Overview cards. Wall captures use the child’s standalone theme fallback and a matching preview dock. The Home Assistant authority and resume paths are exercised separately by the wall theme tests.

The enlarged gallery captures show Summit after moving from Lodge with Next. Browser tests additionally drive horizontal touch input, Previous, keyboard arrows, direct selection and Refresh Images against an offline HTTPS fixture, while checking which camera URLs are requested. [Wall gallery](wall-gallery-dark.png) · [Phone portrait](phone-gallery-dark.png) · [Phone landscape](phone-landscape-gallery-dark.png) · [Fixture assertions](../../tests/test_whitewater_browser.py)

To reproduce from the repository root with Playwright installed, run:

```sh
CHROMIUM_PATH=/usr/bin/chromium python -B review/v0.5.0/capture-redesign.py
```
