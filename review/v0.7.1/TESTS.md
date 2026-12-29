# WW-08B validation · 29 December 2026

[Visual comparison](README.md) · [Authenticated host](HOST.md) · [Simulated mobile header and dock](screens/after-embedded.jpg)

Debian 13 x86-64, Python 3.12.14, Node 24.22.3, Playwright 1.62.0, Chromium 156.0.8078.79 and WebKit 26.5. Browser, provider and deployment fixtures ran locally with synthetic content. Temporary test binaries included Restic 0.18.0, Nginx 1.26.3 and the WebKit shared libraries. No household services, real HA Core instance, credentials, provider media or records were used.

## Regression record

|Suite|Passed|Skipped|
|---|---:|---:|
|Service, providers, edge and archive|79|1|
|Pi upgrade, rollback and recovery fixtures|48|0|
|PoC|16|0|
|Offline atmospheric and attribution tests|19|0|
|UI, station, camera, refresh, wall and framing|57|0|
|Shipped calculation functions|20|0|
|Pinned host compiler and simulated household card|2|0|

241 passing, one skipped. The explicit cross-UID Restic drill requires an isolated root environment. Counts exclude reruns, layout checks, syntax checks and release staging. Temporary deployment fixtures exercised the unchanged upgrade utility. The frozen release staging test separately used the exact v0.7.0 and v0.7.1 application commits. Three clean stages in rollback order served both webcam variants over loopback. All 12 HTTP responses passed MIME, no-store, camera policy, length and digest checks. The two independent hash paths matched. Review-only commits must leave the three runtime paths identical.

## Browser matrix

|Surface|Chromium|WebKit|
|---|---|---|
|320, 360, 375, 390, 393, 414, 430 × 844 CSS px|Dark quiet and light synthetic sweep|Same|
|390 × 844 standalone and framed with 96 px dock, additional 56 px mock header run|Touch, isolated opening, return and fallback|Same|
|430 × 844 light|Quiet, full capture|Quiet|
|1366 × 768 desktop|Dark quiet|Dark quiet|
|1920 × 1080 with 96 px dock|Dark quiet, zero excess scroll|Same|
|1920 × 1080 and 1920 × 900, 96 px dock, all five tabs|Both themes, ordinary, extreme plus refresh and missing|Outside this additional sweep|
|Opaque household sandbox, mock HA, real pinned card|Recreation, tab return, authenticated graphic and 403 teardown|Outside this additional test|

The [capture harness](capture.py) uses synthetic API responses at a fixed December 29 clock. The week crosses into January with negative low/high temperatures, one partial day, paired then IFS-only coverage and the reported quiet pattern. The sweep includes missing, dry, trace, 3, just below 15, 15, 25, 40 and 120–135 cm. Each width checks equal button widths, a single row, aligned baselines, child bounds, zero horizontal overflow, ceiling, guide presence and proportional heights. Day buttons are full-column height with at least 32 px width at the narrowest normal setting. Seven separate 44 px widths plus gutters cannot fit at 320. A larger detail entry is available from Forecast. Existing camera touch checks use 44 px. No claim of accessibility certification.

The 390 px full-page Overview went from 2555 to 2326 CSS px. At 430 it went from 2465 to 2247. Phone scrolling is vertical. The screenshot banner is supplied by the synthetic preview. The additional mock header run exercises all five enlarged time-lapse targets. The standalone new tab is intercepted at the browser context before the first destination request. Framed and TLS fixtures check address selection, focus, swipe, cached still refresh, failure, return and absence of GIF fetches.

The [opening tests](../../tests/decision.test.cjs) cover the seconds before, at and after 08:00 and 09:00, threshold splits, trace, equal endpoints, selection, interior gaps and single coverage. [Browser regressions](../../tests/test_live_dashboard.py) exercise the 08:05 dry pair, differing values, one or both models absent, detail, keyboard return, historical civil boundaries, stale reports, manual refresh, recovery, profiles and active warnings. The station regression passes through the real parser, SQLite and API. Theme, reduced motion, origin and lifecycle checks remain in the suite.

Development runs exposed a missing station binding, legacy chart rules affecting the new grid, an off-scale guide, uneven date and temperature stacks, dock overflow and clipped Unavailable text on narrow Forecast cards. The revisions address these before the final runs. An initial test expected a split below 5 cm. The unchanged rule needs one amount at least 5 cm for the relative spread trigger. The corrected cold-air fixture tests both sides. A temporary WebKit installation needed extra shared libraries before browser launch.

## Reproduction

Run from the repository root with browser dependencies installed and full Git history. Set CHROMIUM_PATH, RESTIC_PATH and NGINX_PATH to local binaries if needed. Set ACCESS to the read-only wall/whitewater-access subtree at the [reviewed infrastructure commit](HOST.md). Use only disposable local fixtures.

```sh
python -B -m unittest discover -s mountain_service/tests -v
python -B -m unittest discover -s deploy/pi/tests -v
python -B -m unittest discover -s poc/tests -v
python -B -m unittest analysis.test_atmosphere analysis.test_snowfall_attribution
python -B -m unittest discover -s tests -v
node --check mountain_service/dashboard.js
node tests/decision.test.cjs
python -B review/v0.7.0/renderer.py | diff review/v0.7.1/manifest.json -
python -B review/v0.7.1/stage_test.py | diff review/v0.7.1/release.json -
python -B review/v0.7.1/host_test.py
python -B review/v0.7.1/capture.py
python -B review/v0.7.1/capture.py framed
git diff --exit-code 55bc4b5ce914e42fd554a6e4f5c9a230eef8bb65 HEAD -- index.html mountain_service poc
```

For the baseline, copy just capture.py into review/v0.7.1 with an empty screens directory in an isolated export of 481401899a6d2604eb058b3e0f75baf20e6358a5 and pass before. The harness uses the v0.7.0 preview helpers in that tree. Real Pi touch, native return control, viewing distance, font enlargement, iPhone Safari, Companion, provider publication convention, host installation and paired encrypted recovery remain open.
