# Whitewater Mountain v0.4.1 authorized webcam integration

## Completion and release status

Completed at `2026-11-29T14:42:09-07:00` (America/Vancouver). Resumed the interrupted integration from the partial working tree on `e0b17829d3ea41ca6b12591e953f503e20941ad0`.

Repository `taylorrussell-sudo/whitewater-mountain`, branch `release/v0.4.1-candidate`. The exact implementation and test commit is `e28de9b8c814c9cbe8aefeba580ee10abe7cd8c9`. PR #16 stays in draft for independent review. Production remains at owner-reported v0.4.0, `ee0f271d1226459e3a48583e659bf13323003474`. No merge, deployment, Pages publication, launcher change, or production Pi change was performed. [Pull request #16](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/16)

## Implementation

- The owner reports verbal permission for private personal display. Written confirmation is recommended and was not independently verified. The approved private installation can opt in with `MOUNTAIN_WHITEWATER_WEBCAMS=1`. The five official images load directly in the browser. Public simulation and review previews use synthetic images. The official links remain available and the DriveBC path is unchanged. [Provider evidence](../review/v0.4.1/whitewater-webcam-research.md)
- Refresh Images is independent of Refresh Data. Entry, return, camera selection and manual refresh check only the selected image with ten-minute per-camera check spacing and ordinary browser caching. Eligible revalidation uses the stable URL with a no-CORS fetch and native image display. There is no background polling. The UI distinguishes attempted check and successful browser-load times, states capture time is unavailable, and keeps a loaded last-good frame after a known refresh failure. A passive timer marks an aged display without requesting an image. [Visual review](../review/v0.4.1/README.md)
- The enabled dashboard CSP adds only the official `/webcams/` HTTPS source to image and connection directives. The installed Nginx override needs the same two additions if it supplies the effective dashboard CSP. The existing Home Assistant framing exception, Host and Origin checks, firewall and seven collectors stay in scope. There is no Mountain image proxy, disk store, SQLite data or additional backup job. [Private activation and rollback](../deploy/pi/README.md#whitewater-camera-stills)

## Verification and limitations

- Actual Chromium showed all five official JPEGs. Raven's eligible manual refresh and retained Home Assistant iframe return sent conditional requests and received 304. Its immediate refresh reused the recent check and enlargement worked in place. Test-clock advancement exercised the spacing. The tests did not establish provider capture time or publication cadence, and no live imagery was added to the repository.
- Development checks passed 32 Chromium regressions, 5 WebKit wall and mobile regressions, and 32 service/Nginx tests. Offline HTTPS covered a changed response, failure retention, recreation, refresh isolation, and no idle image requests. Eight synthetic previews were regenerated. The upgrade and proof-of-concept implementation was unchanged and its previously completed suites were not repeated. The QA record describes the corrected test and development-environment failures. [QA results](../review/v0.4.1/qa.md)
- The production Nginx file, physical Pi and wall touchscreen, and iPhone Safari remain device acceptance items. Use the proven manual procedure until the existing System snapshot and record are verified on the Pi. Verify the pre-change CSP, environment and release record are recoverable, and restore those settings with the v0.4.0 pointer if needed. Keep launcher work separately reviewable. [Acceptance checklist](../review/v0.4.1/acceptance.md)
