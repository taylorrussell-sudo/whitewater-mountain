# v0.4.1 development verification

The baseline was an archived copy of merged commit `ee0f271d1226459e3a48583e659bf13323003474`. Checks ran on Debian 13 x86-64 with Python 3.12, Playwright 1.62, Chromium 156, Nginx 1.26.3 and Restic 0.18. The production Pi and backup repository were outside the test environment. Weather, camera payloads and configuration in the tests were synthetic.

| Suite | v0.4.0 baseline | v0.4.1 candidate |
| --- | ---: | ---: |
| Chromium static, private and embedded dashboard | 25 passed | 30 passed |
| Service, SQLite and local Nginx ingress | 31 passed | 31 passed |
| Pi upgrade utility | 16 passed | 19 passed |
| Proof of concept | 16 passed | 16 passed |
| Total | 88 passed | 96 passed |

Run from the repository root. Point the variables at the installed development executables. The Restic integration test creates and verifies an encrypted repository in temporary storage. Its service activation and rollback use simulated units and health checks.

```sh
CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s tests -v
NGINX_PATH=/usr/sbin/nginx python -B -m unittest discover -s mountain_service/tests -v
RESTIC_PATH=/usr/bin/restic python -B -m unittest discover -s deploy/pi/tests -v
python -B -m unittest discover -s poc/tests -v
```

## Checks specific to this release

- The camera tests cover loading, missing and stale synthetic images, separate sample-capture and last-check times, five official destinations, camera changes, manual refresh and modal reuse. A local HTTP server verified `If-None-Match` and 304 revalidation with stable URLs. The browser made no idle resort-image requests.
- Chromium exercised both iframe recreation and a retained frame hidden by its parent, including visibility and page lifecycle events. A cross-origin wall fixture verified scroll clearance and access to the parent navigation dock while the external address dialog was open. The actual app CSP allowed the approved parent and blocked an unrelated one. Nginx regression checks covered continued Host, Origin and refresh validation.
- The upgrade suite verified a real Restic restore and receipt alongside existing encrypted archive tests. A scratch release setup exercised preflight, successful activation, failed activation with rollback, file and configuration integrity checks, and bounded readiness.
- A scratch SQLite cache seeded by v0.4.0 reopened on v0.4.1 and again on v0.4.0. The sample record, provider backoff and four consumed weather batches survived both transitions. The candidate CLI and archived runtime were also checked on loopback with collection disabled.
- The visual review contains four 1920 × 1080 wall captures and two 430 × 932 phone captures. They show mock navigation and synthetic data only. [Visual review](README.md)

The first integrated browser run exposed three test fixture issues. The final checks use timed assertions for a hidden iframe, allow subpixel rounding at the scroll boundary, and serve the CSP test parents over actual loopback HTTP to exercise Chromium's local-network policy.

Physical touch, clipboard behavior on the actual wall, mobile Safari, production ingress and the household Restic recovery procedure remain independently reviewable on the approved deployment. Cross-origin route changes that leave the iframe visibly mounted can be unobservable to the child. No eligible provider route was found for live resort imagery, so its loading and refresh flow is exercised locally with fixtures. [Home Assistant guide](../../deploy/pi/home-assistant.md) · [Provider findings](whitewater-webcam-research.md)
