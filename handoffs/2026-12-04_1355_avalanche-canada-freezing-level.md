# Codex handoff · Avalanche Canada weather and local freezing elevation

Completed **2026-12-04T13:55:27-07:00** (America/Vancouver). This research sprint investigated official mountain weather data and designed a local surface-air 0°C estimate for Whitewater Mountain. [Pull request #25 for independent review](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/25)

## Repository and status

Repository `taylorrussell-sudo/whitewater-mountain`. Branch `research/avalanche-canada-freezing-level` targets `main` at `6f99edd726585a3a8de4254bbc2ab0b97497cb21`. Research commit `04d6196ccfb525a0062abd2d42a89688dc9c1892` contains the evidence and proposed design. The PR also contains this report and the latest-handoff pointer. No new application version, merge, publish or deployment. The owner reports production v0.5.1 physically accepted and the independently pinned IFS/HRDPS archive installed, collecting and verified through populated encrypted recovery. Those installations were outside the development checks.

## Findings and decisions

- The documented Avalanche Canada bulletin lookup resolved a grouping that includes Ymir for the Lodge point. It returned a prose weather section. The public app describes treeline temperature and freezing-level guidance by period. Product documentation supplied the app evidence. Public docs did not establish a supported numerical weather-period feed or its reuse, rate and retention terms. Keep the Mountain Weather and experimental Sherpa meteograms as provider links.
- GeoMet HRDPS returned a 0°C bracket near 1,280 geopotential metres at Nelson in one hour. The simultaneous GFS Lodge-area sample used a different grid cell, retained no levels below about 1,480 m, and showed a sampled zero around that height. The example illustrates coverage limitations. It provides no observed validation. Keep ECCC's separately structured snow-level diagnostic distinct and screen its categorical values.
- Derive the initial surface estimate within the live cache from eligible Nelson, Lodge and Summit observations and preserve the measured inversion. The proposed 30-minute cohort, ±0.5°C near-zero screen, and wall display rounding are review decisions. Keep stale, incomplete and multiple-root cases explicit, and use the existing detail dialog for provenance and brackets. Hall Creek (860 m) is the club's linked road station. Its 24-hour sample had hourly air temperatures, but sustained quality/averaging and usage permissions are open. Apex Nordic at about 936 m remains a separate terrain reference.

The research directory contains the source assessment, contract and formulas, wall and phone placement, prioritized acceptance criteria and historical verification options. The source index, backlog, changelog and handoff pointer link to the sprint. [Research index](../research/avalanche-canada-freezing-level/README.md)

## Verification and limitations

- Development workspace, Debian 13, Python 3.12.14 and Chromium 156. Existing synthetic browser suite passed **42/42**, including wall fit, refresh, mobile and freezing display. The service suite passed **46/49 with three skips** for the isolated root drill, Restic and the optional Nginx edge smoke test. These were baseline regressions. The proposed estimation and wall presentation have no implementation in this PR.
- Checked local Markdown links and anchors, worked interpolation examples and whitespace. Bounded provider checks included the AvCan Lodge lookup, Hall Creek sample and Sherpa plot, one 24-hour GFS profile and one HRDPS time and run at two sites. Multi-layer GeoMet point queries returned a service exception, the 1×1 point geometry failed, and two initial GRIB URLs returned 404. The 10×10 one-layer point queries succeeded. Validation of Datamart delivery, MSC's preferred systematic path, and multi-event forecast quality remains open. Provider response bodies and plots were excluded from Git.
- Confirm Whitewater station clock, sensor siting and averaging before enabling live surface estimates. Resolve Hall Creek's owner and distributor terms before recurring use. The app's model, period boundaries, treeline reference and access contract still need provider confirmation if an app feed is considered. Check ECCC snow-level reference and sentinels before exposing that field.

## Dependencies, rollback and next decision

This is a Markdown-only branch. The provider limits, application code, database, collection schedules, firewall, recovery jobs and pinned archive runtime were outside the work. There are no new subscriptions or credentials. No operational rollback is needed. Close PR #25 if the proposal is declined. If this documentation is merged in a later approved turn, use a documentation revert.

Independent review should select the cache-only surface estimate and GFS coverage diagnostics first. A later approval is needed before implementation, any new provider budget or collection, long-term observation retention, archive or backup changes, and production deployment.
