# Whitewater Mountain v0.5.2 review

This implementation follows [PR #25](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/25) at `cc3dd4a2720670206c78eb16a38df467d3744961`. Runtime and test commit `558b2a28b93ff992315b86eb2745d02130e26f57` was staged with the permanent Mountain utility in the development workspace. Production remains on the owner-accepted release, v0.5.1.

## Screenshots

| View | Fixture |
| --- | --- |
| [Dark Overview, 1920×1080](1080-overview-dark.jpg) | The opted-in synthetic station window has two surface estimates. The model has two separately shown atmospheric crossings. |
| [Light Overview, 1920×900](900-overview-light.jpg) | The default clock gate, whole-centimetre Overview totals, and the GFS lower sample boundary. |
| [Dark stale Overview, 1920×900](900-stale-dark.jpg) | Last-known station temperatures with their original valid times and visible stale labels. |
| [Light freezing detail, 1920×1080](1080-freezing-detail-light.jpg) | Station brackets, uphill warming and cooling, ±0.5°C endpoint sensitivity, model provenance and official links. |

All images use synthetic weather and camera fixtures and the existing cross-origin test shell. The capture script blocks off-fixture traffic. The shell reserves 96 CSS px for the dock, leaving 984 or 804 CSS px respectively for the five primary tabs. Detail dialogs can scroll. These are browser fixture dimensions. Installed v0.5.2 dimensions and physical acceptance have yet to be verified.

## Automated development checks

Debian 13 x86-64, Python 3.12.14, Chromium 156 and Playwright. Service, browser, proof-of-concept and operational tooling ran against synthetic data or temporary isolated state.

| Check | Result |
| --- | --- |
| Browser | 43 passed. All five live tabs fit both shell heights in both themes with normal, missing and extreme data, 20 model crossings in the fixture and a completed refresh. Phone tests cover down to 320 CSS px. Included the model and station status states, rounded Overview versus decimal forecast details, dock clearance, keyboard focus, the embedded official-link dialog, camera/refresh and theme regressions. |
| Service | 53 passed, 3 skipped. Includes seven new regression cases covering station group selection, missing Lodge, freshness and time limits, Celsius sensitivity, zero endpoints, atmospheric masks, pressure gaps and legacy snapshots. The isolated root drill, native Restic recovery and optional Nginx listener tests require tools or privileges unavailable in this run. |
| Permanent upgrade and archive installer | 40 passed, 2 skipped. The two native Restic tests were skipped. The permanent utility's mocked activation, rollback, recovery and archive installer regressions passed. |
| Proof of concept | 16 passed. |
| Static checks and screenshots | JavaScript syntax and Git whitespace checks passed. Four screenshots reproduced and their five-tab extents verified. |

The first browser pass caught a loss of explicit off-scale labels in the compact summary for exactly three levels. The summary now retains the original three-level limit. The first stale screenshot attempt expected a camera image under the intentionally offline fixture. The corrected capture checks both the unavailable camera and all three stale station labels.

```sh
CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s tests -v
python -B -m unittest discover -s mountain_service/tests -v
python -B -m unittest discover -s deploy/pi/tests -v
python -B -m unittest discover -s poc/tests -v
CHROMIUM_PATH=/usr/bin/chromium python -B review/v0.5.2/capture.py
node --check mountain_service/dashboard.js
git diff --check
```

## Independent archive and upgrade compatibility

- Staged the candidate and repository v0.5.1 runtime `8046ce791ff8e10f62b792d1dbda3ebd301c7a4a` separately with [the permanent utility's GitRelease.stage](../../deploy/pi/upgrade.py). Blob, mode, tree and CLI version checks passed. The v0.5.1 checkout represents the repository pin contract. The test did not query the production pin.
- Compared `forecast_archive compatibility` from each staged runtime. Both reported application ID `0x574D4641`, schema version 1 and handoff contract 1. Runtime versions were 0.5.1 and 0.5.2. The candidate collector sent accepted IFS and HRDPS snapshots to a separate v0.5.1 writer via a temporary UNIX datagram socket. Both model snapshots replayed with the prior runtime's as-of command. One synthetic GFS refresh went only to the dashboard cache. Both runtime versions read that cache and its valid GFS crossings.
- Compared all original source URLs at a fixed UTC instant, collection intervals and cache retention constants. Camera routes, collectors, cache schema and budget implementation, upgrade tool, archive modules and deployment files were byte-identical to the research merge baseline. A staged startup with collection disabled returned healthy and preserved the disabled clock gate, loopback binding, frame denial, foreign Host rejection and same-origin refresh requirement.
- Production and the encrypted recovery system were outside these development checks. The independently pinned archive, production cache, collector schedules, provider limits and operating configuration were untouched. [Archive compatibility procedure](../../deploy/pi/forecast-archive.md)

## Clock and guidance limitations

The December 4 bounded check of the official resort station tables found no UTC offset or timezone label. Civil Pacific time does not establish the controller convention. The surface estimate stays inactive until both Lodge and Summit are confirmed to use the existing interpretation, including winter dates. If they use another offset, review a parser fix first. Follow the independent review and separate approval process before setting the service option. [Source evidence](../../DATA_SOURCES.md#v052-freezing-guidance) · [API and activation contract](../../mountain_service/README.md#v052-surface-and-atmospheric-guidance)
