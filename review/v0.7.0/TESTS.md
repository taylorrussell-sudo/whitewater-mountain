# Qualification · 28 December 2026

[Application commit](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/9d991908c9292e72c94ab619a7cc8f55209aff40) · [Visuals](VISUALS.md) · [Mobile contract](HOST.md) · [Activation gates](RELEASE.md)

**241 tests passed, 0 failed, 1 skipped** across the listed suites. The 30 interactive render cases, hash checks and staging exercise are additional. Results refer to independent local runs, without production access.

|Suite|Passed|Failed|Skipped|
|---|---:|---:|---:|
|Service, providers, edge and archive|79|0|1|
|Pi deployment, upgrade and recovery fixtures|48|0|0|
|PoC|16|0|0|
|Offline atmospheric and snowfall attribution|19|0|0|
|UI, camera, framing, live dashboard and station regression|55|0|0|
|Shipped calculation tests in Node|18|0|0|
|Paired renderer, negative controls and real card with mock HA|6|0|0|

Debian 13 x86-64, Python 3.12.14, Playwright 1.62.0, Chromium 156.0.8078.79, Node 24.22.3, Restic 0.18.0, Rclone 1.60.1-DEV. Only disposable storage and loopback services. The test-specific binary paths below were local to the lab. The deployment tests used temporary configuration, simulated services and disposable recovery fixtures. All suites were rerun against the frozen application. Staging used the pinned operator utility and the exact candidate and rollback commits. Counts exclude focused development reruns. No backend API, deployment or archive code changed.

## Commands from the repository root

```sh
(
  export HOME=/workspace/scratch/deps
  export RESTIC_PATH=/workspace/scratch/deps/extracted/usr/bin/restic
  export NGINX_PATH=/workspace/scratch/deps/extracted/usr/sbin/nginx
  export PATH="$HOME/extracted/usr/bin:$PATH"
  python -B -m unittest discover -s mountain_service/tests -v
  python -B -m unittest discover -s deploy/pi/tests -v
  python -B -m unittest discover -s poc/tests -v
  python -B -m unittest analysis.test_atmosphere analysis.test_snowfall_attribution -v
)
CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s tests -v
node --check mountain_service/dashboard.js
node tests/decision.test.cjs
python -B review/v0.7.0/renderer.py | diff review/v0.7.0/manifest.json -
python -B review/v0.7.0/bridge_test.py
python -B review/v0.7.0/stage_test.py | diff review/v0.7.0/release.json -
python -B review/v0.7.0/capture.py
```

The bridge test defaults to a read-only sibling checkout named `infra`. Set `INFRA` to an equivalent checkout containing both the pinned infrastructure commit and documented merge. Full Mountain history is required for the two immutable staging revisions. The test-only host fixture executes reviewed sources from those pins. It is excluded from the runtime archive.

## Final report-date review

- [Node](../../tests/decision.test.cjs) verified 05:49 local publication, 22:55 on the same Nelson date despite the later UTC date, 23:59:59 → midnight, historical UTC−08 and current UTC−07 rules, leap day, month and year boundaries. Eligible totals include 0, 15, 22, 25, 40 cm and a missing value. The 30 h eligible state and the stale state one second later use the service status. Future, invalid, zone-less, impossible and absent inputs produce no confirmation.
- [Chromium](../../tests/test_live_dashboard.py) polled five times using only weather GETs. A synthetic 27 cm same-day major report remained numeric but lost its classification at midnight. At 05:40 and 05:52 the last retrieved report was still historical. At 05:57 the new 05:50 report was retrieved with a valid 0 cm. The dated forecast opportunity stayed identical across that replacement. Assertions cover the buttons’ accessible descriptions, summary, details, sources, neutral Forecast total and invalid, future, stale and missing reports. The [authenticated card fixture](bridge_test.py) also checks the previous label and independent forecast before and after recreation.
- Review found one additional issue. A selected complete-duration window with **neither** model covering it could say “Both expect snow”. The regression now requires “No complete guidance” and separately checks a genuine dry pair. The 09:00 and 09:01 eligibility rules, forecast tiers and model calculations are unchanged.

## What the regressions showed

- [Calculation cases](../../tests/decision.test.cjs) run the actual production functions with no debug endpoint. All seven requested time boundaries plus midnight passed for 40, 43 and 48 available slots and interior gaps. Exact, sub-threshold and above-threshold examples include exponent, permutation and sub-ULP cases. Cases cover dry pairs, split thresholds, relative gaps, phase/timing, HRDPS alone, joint floor ranking, a shifted 40 cm IFS-only event and day-seven exhaustion. The [browser suite](../../tests/test_live_dashboard.py) also exercises historical time changes.
- [Station test](../../tests/test_station_clock.py) uses two advancing synthetic batches nine hours apart. The newest usable row wins in each table. One station remains stale on arrival, the other at 120 minutes is fresh and at 120 minutes plus one second becomes stale. Aggregate freshness, absence of a measured pair and the clock gate are asserted separately. Existing tests exercise eligible measured pairs, gaps and clock behavior.
- The browser suite checks hidden/visible and persisted returns, one local read, zero automatic POSTs, late generation rejection, regressing service time, failure and recovery, PNG failure then same-cycle success, unchanged reuse, a corrected file, expiry and a decode completing after close. The corrected-file test changes update and cache metadata while retaining the same cycle URL. The [TLS camera fixture](../../tests/test_whitewater_browser.py) tests actual browser cache/revalidation, failure, restoration, saved choices, swipe controls and focus after the time-lapse dialog. The capture script checks all five selected addresses.
- The [adapter experiment](bridge_test.py) loaded the original reviewed compiler, card and bridge. It confirmed the current compiler rejects the candidate, accepted the two original pairs unchanged and the two pinned candidate pairs in the fixture, rejected mixed releases and mutated inputs, and exercised a real sandboxed iframe with simulated HA calls, recreation, tab restore, authenticated numeric Sherpa delivery and 403 teardown. The reviewed HA Core lab was inspected, not executed or installed.
- [Staging](stage_test.py) validated the pinned upgrade utility's Git archive and CLI paths in both directions of release selection. Each of three fresh archives (0.6 → 0.7 → 0.6) served both webcam states through the production loopback HTTP handler. All 12 responses matched their expected media types, lengths, camera policy and hashes. Separate system sha256sum and Python hashlib checks agree on the served hashes and both adapter blocks. See [release.json](release.json). System activation was outside the experiment.

## Visual checks

[30 cases](layout.log) produced [34 JPEGs](VISUALS.md) including three full-page phone captures and the external dialog. Each log row lists document width, dashboard scroll and client height, header, navigation, metrics, lower grid, air, camera and footer heights followed by page errors. Zero card heights on the Forecast tab denote hidden Overview panels. Synthetic capture labels and the synthetic image overlay come from the existing preview harness. It serves the candidate code and replaces resort media with local samples. The framed captures use a separate loopback origin and the repository's HA shell and dock. The host experiment is a separate opaque-frame test.

- The dashboard fit 1920×1080 standalone and both 1920×984 and 1920×804 usable frame heights. All five primary tabs passed both themes with normal, extreme plus completed refresh and missing fixtures. The 1366×768 Overview measured 760 px. Phones have intentional vertical scroll. Narrow widths passed the horizontal extent checks.
- Capture checks cover visible Overview links/buttons ≥44×44 CSS px, nonempty bar heights, dialog width and absence of page errors. Existing browser cases cover keyboard, focus, touch, reduced motion and theme/session behavior. On the wall the primary amount reaches about 79 CSS px and the decision about 44 px. Real viewing distance and touch acceptance remain open.
- WCAG relative luminance spot checks for the five decision colors over dark `#211f3a` and light `#f5f2fc` were ≥8.12 and ≥5.08 respectively. The white supported headline measured 7.69 against the brighter `#57459b` end. These checks do not constitute a full accessibility audit.

The [previous-report renders](VISUALS.md) used a separate synthetic 22 cm total. Both wall themes used 981 px of 1080, with the same 251 px metrics row as the ordinary report. The dock case fit exactly in 804 px. The 390 px phone retained the same 561 px metrics stack and all three decisions fit above the fold. The longer summary wrapped one more line on the phone (2551 vs 2532 px total page length). There is no added scrolling region, horizontal overflow or clipping. The first layout probe treated normal line-box overhang on visible large numerals as clipping. The final probe checks the text ranges against the containing card and accounts for actual overflow visibility.

## Corrections and limits

Initial browser runs exposed dock overflow, obsolete copy assertions and a CSS collision that hid bars. Revised layout, scoped bar styling, sign-specific assertions and retained stale-label checks passed the rerun. Early recovery fixtures needed an asynchronous metadata check and a CSP-safe decode signal. The first host stub omitted the real JSON status/body envelope. Correcting the fixture reproduced authenticated image success without changing production CSP.

The privileged cross-UID archive restore drill was skipped because it requires an explicit isolated root environment. No native Companion, real HA Core, Pi performance, sustained model collection, forecast skill, physical return control or encrypted household recovery claim follows. These remain separate [acceptance gates](RELEASE.md).
