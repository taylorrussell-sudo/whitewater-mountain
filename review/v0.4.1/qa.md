# v0.4.1 development verification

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
