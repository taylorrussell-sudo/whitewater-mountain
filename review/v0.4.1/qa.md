# v0.4.1 development verification

## Authorized webcam integration

The starting branch was `e0b17829d3ea41ca6b12591e953f503e20941ad0`. The partial controller, private enablement, CSP tests and preview work were preserved. Final checks used Chromium 156, Playwright 1.62, WebKit 26.5 for the wall lifecycle suite, and Nginx 1.26.3.

| Check | Result |
| --- | --- |
| Actual provider JPEG display | All five decoded from their official HTTPS destinations in the local private dashboard. The browser reported HTTP 200 and a 600-second cache lifetime for each. |
| Actual provider refresh | Raven's recent check was reused. The eligible manual refresh and retained iframe return each sent a conditional request and received 304. The development clock advanced for the interval checks. The loaded still enlarged and closed in place. |
| Chromium browser regressions | 32 passed, including the new offline HTTPS test for the direct private browser path. |
| WebKit wall and mobile regressions | 5 passed. Actual provider loading and device Safari require their own acceptance. |
| Service and Nginx ingress | 32 passed, including opt-in document CSP, default denial, asset scope and existing refresh validation. |
| Preview captures | Eight synthetic previews regenerated. The capture script supplied every resort image from the local fixture files. |
| Upgrade and proof-of-concept suites | Intentionally omitted in this round. The corresponding implementation is unchanged from the previous tested candidate. |

The network checks first exposed a direct-egress refusal and an untrusted certificate in the development proxy. The actual test used the environment's proxy and pinned the development certificate after verifying it against the environment trust bundle and camera hostname. Production Chromium requires its normal valid HTTPS connection. The first five-camera run decoded every image, then exposed that a no-CORS fetch rejects an explicit non-follow redirect mode. The corrected fetch performed both Raven conditional checks. No live image files or screenshots were published.

The offline test maps the official hostname to loopback and pins an ephemeral certificate. It verifies stable URLs, a conditional 304, a changed 200 and display of the changed bytes, 503 last-good retention, restored selection after iframe recreation, no referrer, independent weather and image refresh, and idle staleness without image requests. A first full run exposed an overly broad stale-status locator, corrected by selecting the marked stale label. An initial live-shaped capture also clipped part of the fallback row above the dock. The final layout leaves the row accessible.

See the independent review results below for the previously verified Restic/Rclone path and launcher proof. The physical Pi, existing proxy override, Home Assistant wall and iPhone Safari have separate acceptance gates. [Provider details](whitewater-webcam-research.md) · [Device acceptance](acceptance.md)

## Previous independent review corrections

This round addresses the independent review of `3dd14c92240661b947c895c73a0d0b32ff0d3b62`. Checks used Debian 13 x86-64, Python 3.12, Playwright 1.62, Chromium 156, WebKit 26.5, Nginx 1.26.3, Restic 0.18 and Rclone 1.60. All test data and backup contents were synthetic.

| Check | Result in this round |
| --- | --- |
| Chromium dashboard regressions | 31 passed |
| WebKit mobile and wall checks | 5 passed |
| Service, SQLite and Nginx ingress | 31 passed |
| Upgrader and mixed Restic System snapshot via Rclone | 22 passed |
| Chromium top-level viewing proposal | Four fixture destinations passed |
| Proof-of-concept suite | Unchanged and intentionally omitted this round. 16 passed at the previously reviewed candidate. |

Run from the repository root. Set executable paths to match the development host. The Restic integration test requires Rclone on `PATH` and uses a temporary encrypted repository with a local Rclone remote.

```sh
CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s tests -v
WHITEWATER_TEST_WEBKIT=1 python -B -m unittest discover -s tests -p 'test_home_assistant_view.py' -v
NGINX_PATH=/usr/sbin/nginx python -B -m unittest discover -s mountain_service/tests -v
RESTIC_PATH=/usr/bin/restic python -B -m unittest discover -s deploy/pi/tests -v
CHROMIUM_PATH=/usr/bin/chromium python -B review/v0.4.1/wall-external-viewing.py --check
```

## What the tests established

- A same-origin fixture HTTP server recorded a selected-image 200 on entry and conditional 304 on return to a retained cross-origin iframe. Recreation restored the saved selection and checked only that image. Overlapping lifecycle and visibility events caused one image check. Manual image refresh caused no weather POST, and Refresh Data caused no image request. The first successful image remained available after a 503. The server recorded no hidden or idle image polling. [Camera regression](../../tests/test_camera_gallery.py)
- The browser layout checks exercised touch targets, dock access, portrait and landscape enlargement, internal scrolling, light and dark themes and the retained and recreated frame paths. A separate WebKit smoke check exercised the private sample fallback, fixture refresh, rotation and dismissal. WebKit initially exposed a fractional-pixel test-boundary mismatch. The corrected assertion allows one CSS pixel of rounding. Visual review also found that the first wall modal reduced the displayed image size. The final layout enlarged an approximately 800 × 400 gallery image to 1574 × 787 pixels above the dock. [Visual review](README.md)
- The first full Chromium run failed all six scenarios in the standalone 1920 × 1080 Overview test after increasing link touch targets. The corrected rule scopes the larger links to the private dashboard. All six standalone scenarios fit again, and the private touch targets retain their dimensions.
- A WebKit setup attempt stopped before running tests because Playwright's host dependency scan missed libraries in the scratch bundle. The prepared WebKit launcher ran the five tests successfully with its bundled library path.
- A headed Chromium run on an isolated X11 development display returned to the pinned Home Assistant fixture tab using the native tab strip while the external tab remained open. The chrome took 87 vertical pixels in that setup. The loopback proof also checked separate origin, framing denial, redirects and unavailable content without provider requests. [Wall viewing proposal](../../deploy/pi/wall-external-viewing.md)
- The real Restic/Rclone regression selected Mountain files from a mixed synthetic snapshot, left unrelated files outside scratch, and verified exact restored configuration and the authoritative `release.txt`. Simulated services exercised preflight, atomic activation, bounded health, and rollback of the pointer and record. The household Google Drive backend and installed staging paths were unavailable to development. [Pi backup and restore](../../deploy/pi/README.md#6-backup-and-restore)
- The SQLite store, collectors, provenance and budget code, loopback UI polling, Nginx proxy and firewall templates match the v0.4.0 baseline. Source and ingress tests cover the seven source integrations and preserve both refresh validation and the scoped Home Assistant framing policy. The archived candidate passed source-disabled loopback startup, and an existing synthetic cache reopened on v0.4.1 and again on v0.4.0.

Actual Whitewater in-dashboard retrieval remains unverified because no eligible five-camera route is established. Physical touch, iPhone Safari, the installed framing configuration, wall startup and the household System restore remain acceptance checks. [Provider findings](whitewater-webcam-research.md) · [Pi acceptance](acceptance.md)
