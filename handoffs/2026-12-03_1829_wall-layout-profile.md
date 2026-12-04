# Codex handoff · Whitewater Mountain wall fit and GFS profile

Completed **2026-12-03T18:29:15-07:00** (America/Vancouver). This correction candidate starts from merged v0.5.1 at `51c569507950dd138f81d584ddf0454529cd9e83` on `main`. Runtime commit `1f6f3b254f241b4b681be7385f684f276da544cf` is on branch `fix/wall-layout-profile`. The PR head adds this report and its pointer. The draft is pushed for review. There was no merge, deployment, production access or Pi change. [Draft PR #22](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/22)

## Changes and decisions

- Tighten the shared wall header, navigation and Overview. Preserving all primary content at full height includes a bounded refresh summary plus one Check results button for per-source outcomes. Move extended diagnostics, licensing and methodology to Sources dialogs.
- Replace the large Forecast alerts with reported and modeled 24-hour numbers, using their existing alert tiers. The lodge comparison aligns both models at the same hour for air and wind and lists the next 24, 48 and 72 h snow windows. The freezing level and observed, IFS and HRDPS inversion summaries stay on the tab. The detailed snow report, chart, hourly guidance, inversion timing and ski context remain available from touch controls.
- Draw Nelson CS (~535 m), the provisional Apex Nordic/access-road reference (~936 m), Whitewater Lodge (1,630 m) and Summit Top (2,002 m) against one elevation scale. Valid crossings, zero layers and off-scale indications retain their semantics. Complex hours with more than three levels show a count on the primary views, with all marks on the graphic and full text in the Freezing outlook.
- A valid GFS hour with an empty crossing list now shows “No crossing detected,” and a null or stale hour shows “Profile unavailable.” A local reproduction gave the same empty list for all-negative, all-positive and mixed-sign samples separated by a gap. The API retains no signed temperature samples, so the reported physical case cannot be assigned to a warm or cold column from that state alone. Existing fields cannot establish a zero crossing outside valid brackets.
- Keep the child clearance calculation, standalone and parent theme behavior, camera navigation, provider requests, archive, backup scope, deployment tooling and outer wall configuration from v0.5.1.

## Verification

Debian 13 x86-64, Python 3.12, Playwright 1.62, Chromium 156, WebKit 26.5, Nginx 1.26.3 and Restic 0.18.0. Chromium dashboard discovery **42 passed in 70.8 s with zero skips**. WebKit embedded wall suite **6 passed**. The local service and archive suite **48 passed, one skipped**. The cross-UID root recovery drill requires an isolated root environment and was outside this UI sprint. The proof-of-concept suite **16 passed**. The pinned utility staged the runtime SHA and verified CLI version `0.5.1`.

The Chromium suite covers normal conditions, heavy reported and forecast snowfall, missing data, a long unbroken source error and a completed refresh with outcomes for every source. All five primary tab scroll extents stay within the child at the full wall size in these cases. Coverage also includes modal scrolling, 320 px overflow, source freshness, camera and dock interaction, and single, multiple, exact-zero, missing and out-of-range freezing states.

The synthetic cross-origin captures include every tab at 1,080 px in both themes and at 900 and 720 px in dark. All 10 full-size captures and all five 900 px captures fit above the 96 px reservation. At 720 px, Overview, Forecast and Webcams scroll within Mountain. Early tests exposed residual Overview scroll in the 900 px fixture, an unauthorised fixture parent and outdated locators for content moved into dialogs. The compact desktop layout, explicit fixture framing and revised tests resolved those failures. [Screenshot index](../review/wall-layout-profile/README.md)

```sh
CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s tests -v
WHITEWATER_TEST_WEBKIT=1 python -B -m unittest discover -s tests -p test_home_assistant_view.py -v
NGINX_PATH="$NGINX_BIN" RESTIC_PATH="$RESTIC_BIN" python -B -m unittest discover -s mountain_service/tests -v
python -B -m unittest discover -s poc/tests -v
CHROMIUM_PATH=/usr/bin/chromium python -B review/wall-layout-profile/capture-wall.py
```

## Deployment and physical acceptance

Approval remains required before merge or production operations. Confirm actual child CSS width and height, browser zoom and display scaling, and dock overlap with the installed wall. Check tab fit during and after a real refresh, touch access to detail dialogs, dock return and the valid GFS hour. If the host supplies a shorter or narrower viewport than the verified fit, record its measurements in the Wall Dashboard workstream. This correction changes no provider, archive, backup or Home Assistant resource. Use the installed application rollback procedure and its existing verified recovery record if an approved release fails acceptance. [Persistent upgrade procedure](../deploy/pi/README.md#one-command-activation-for-a-reviewed-release)
