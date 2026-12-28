# WW-01 · Whitewater Mountain independent audit

**Review decision · 27 December 2026 Pacific / 28 December UTC**

Keep the present numerical models and independent v1 archive. Make the next release about **what fell, what remains and what the models jointly support at a named opening**. Fix the reproducible numerical and image defects. Show the time and vertical limits of the air guidance. Do not add a model, run a new collector, calibrate snow, record cameras or commission archive expansion as part of that release.

The owner’s apparent freeze has several credible explanations. Identical cold and warm graphics were reproduced with a working renderer. A late forecast peak can dominate the inversion display for days. A separate Sherpa failure can actually stick. There is no basis here to diagnose a stopped Pi scheduler. Likewise the archive protocol works in synthetic replay, but continuity and local skill are **unverified**. Review [the four targeted evidence requests](release.md#essential-read-only-questions-for-the-operator) before considering operational changes.

## Read in decision order

1. [Snow accounting, powder rules and confidence stages](snow.md) · [annotated wall and phone review](ux.md)
2. [Atmosphere, station clocks and Sherpa](atmosphere.md) · [source register and refresh](pipeline.md)
3. [Model suitability, processing and alternatives](models.md) · [archive, pilot and statistical design](verification.md)
4. [Official webcam qualification](webcams.md) · [integration, Pi performance, roadmap and recovery](release.md)
5. [Offline evidence and commands](evidence.md) · [external references](references.md) · [dated handoff](handoff.md)

## Baseline and scope

Repository taylorrussell-sudo/whitewater-mountain. Remote HEAD and main verified at **d114cfc567e660edf4edf35c2a7982280dad5a2c**, merge #40, v0.6.0, the supplied accepted runtime. README.md, REQUIREMENTS.md, BACKLOG.md, CHANGELOG.md and the [December 10 handoff](../../handoffs/2026-12-10_1002_v0-6-0-upgrade-activation.md) describe earlier review status. Later acceptance is owner evidence. Git history cannot prove the installed binary.

|Boundary|Status|
|---|---|
|Rollback application|v0.5.3 · 04f1b68b1f3c36e91571a2a0674195e0703ea527 (#31), separate arguments and host qualification required.|
|Independent v1 writer|6f99edd726585a3a8de4254bbc2ab0b97497cb21 (#24), owner-reported installed. The current tree's writer is not an inventory of the Pi.|
|Operator utility|1724982bb75d56945974917da0bad5a0eb4ce558 (#17), owner-reported installed.|
|Merged work|#25–30 provider, forecast intelligence and verification research plus earlier display work. #32 regional research. #33–36 expanded archive prototype, dual format, monthly segmentation and recovery qualification. #37 regional season view, #38 attribution and #39 full atmosphere prototype are offline. #40 uses selected ideas in live code. Raw profile curves, new archive streams and calibration are not established as live.|
|Authenticated host|[Infrastructure #8](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/pull/8) merged at reviewed head, owner reports installed and iPhone success. Physical kiosk acceptance pending.|
|WW-01|codex/ww-01-comprehensive-whitewater-audit · research, synthetic demonstrations and handoff only. WW-02 through WW-06 are proposals. No runtime edits, deployment, collection, production access, migration, backup changes or change to main.|

## Prioritized findings register

P0 blocks a future rollout. P1 affects immediate interpretation or reliability. P2 is qualification or improvement. D = mountain_service/dashboard.js, S = mountain_service/sources.py, A = mountain_service/api.py, H = index.html at the base SHA. Each linked chapter gives the full evidence, caveats and corrective criteria. The first ten rows are the decision shortlist.

|ID|Priority and class|Finding and action|Evidence|
|---|---|---|---|
|01|P0 · Confirmed limitation|Companion compiler accepts exact v0.6.0 hashes and substitutions. Coordinate a dual-compatible host before any visible release.|[Integration](release.md), host C/view.py:7–45, A:317–336|
|02|P1 · Confirmed defect|Failed native Sherpa image keeps its src, so same-cycle retries and corrected files can be suppressed. Reset failed state, revalidate file identity.|[Sherpa](atmosphere.md#sherpa-has-a-separate-failure), D:575–617|
|03|P1 · Confirmed defect|Sequential decimal sums can miss exact 5 and 15 cm thresholds. Normalize numerical comparisons before display rounding.|[Arithmetic](snow.md), D:79–88,120–125,148, H:904|
|04|P1 · Confirmed limitation|Opposite-sign no-crossing hours can have identical Overview graphics. Use existing signed intervals, times and gaps.|[Profile](atmosphere.md), S:119–178, D:210–275, H:1130–1177|
|05|P1 · Confirmed limitation|Forecast contrast can peak six days later, while a provisional station contrast is spatially separated. Label date and limit peak horizon. Retain clock gate.|[Contrast](atmosphere.md#temperature-evidence), D:171–205, H:969–997, A:118–144|
|06|P1 · Confirmed limitation|Before-opening forecast shrinks to two whole hours at 06:15 and none at 08:01. Separate received, remaining and evening plan.|[Windows](snow.md), D:91–112,391–406|
|07|P1 · Confirmed limitation|Higher-model peak drives tier and null tails can hide the strongest unmatched window. Distinguish potential from support.|[Peak](snow.md), D:129–163|
|08|P1 · Meteorological uncertainty|Both depths share 7:1 conversion and can share elevation-based phase suppression. Two agreeing numbers cannot certify powder or calibrated confidence.|[Models](models.md), [provider code](references.md#independent-public-code-check)|
|09|P1 · Confirmed limitation|Successful checks can refresh age with identical data. Neither initialization nor decision-window completeness follows from “fresh”. Show field coverage and change separately.|[Pipeline](pipeline.md), S:103–116,205–212, A:68–109, D:472–483|
|10|P1 · Confirmed limitation|v1 can replay point guidance, not prove continuity or score Summit snow. Start with matched Nelson temperature using existing eligible copies.|[Verification](verification.md), pinned archive.py:163–254|
|11|P1 · Design opportunity|Report and forecast colors work, but qualifying powder text and dated joint opportunity are absent from Overview. Shift from small generic disagreement to named totals and threshold support.|[UX](ux.md), H:551–590, D:391–417|
|12|P1 · Probable issue requiring live evidence|Native timer-only weather resumption can leave old data visible. Replayed events initiated no reads with poll timer held. Actual sleep duration, throttling and host recreation unmeasured.|[Refresh](pipeline.md), D:669–714, H:1818–1844|
|13|P1 · Confirmed limitation|A report can remain fresh for 30 h and an aggregate mountain source can hide a stale station. Display reporting day and individual times.|S:267–272, A:76–88|
|14|P2 · Design opportunity|Five official GIFs reachable by HEAD. Use selected external links only. 15:30 plot clearing does not establish a filmed reset or loop coverage.|[Camera qualification](webcams.md), H:1192–1204|
|15|P2 · Probable issue requiring live evidence|Opaque revalidation and Image loading may show unchanged pixels. Distinguish cooldown, browser success and actual scene change.|H:1469–1566, [webcams](webcams.md)|
|16|P2 · Confirmed limitation|Rolling blocks are labeled by start date. Day seven can disappear with an aging 170-slot axis. Make boundaries and gaps visible.|D:165–169,424–430, H:1091–1106|
|17|P2 · Confirmed limitation|Older civil clock folds, logger offsets and platform camera time can diverge. Do not infer sensor clocks from province policy.|[Time](pipeline.md#time-audit), mountain_service/whitewater.py:93–143, H:1211–1214|
|18|P2 · No defect found|Complete preceding-hour bin convention, opening DST boundaries, missing versus zero and 30-minute station gate behaved as specified in fixtures.|[Evidence](evidence.md), D:79–112, A:118–132|
|19|P2 · No defect found|Masking, crossing interpolation, missing-level breaks and measured/forecast site separation are defensible within sampled limits.|S:119–178, D:299–319, [profile](atmosphere.md)|
|20|P2 · No defect found|Tested frame fit, read recovery after 503, isolated edge controls and synthetic history replay passed. Physical performance and recovery remain separate.|[Test ledger](evidence.md)|

## Owner decisions before work

- Approve the jointly supported 09-ending 24 h badge, retained highest-model potential in detail, date rules and household 15 cm threshold. Is 09 still the desired planning reference outside normal operations?
- Approve the single Overview direction and staged agreement language. Confirm whether external viewing and the existing wall handoff meet the time-lapse need.
- Authorize a separate critical host compatibility review before any application upgrade. Keep prior pins recoverable. Decide whether existing private copies can be used in a later verification task.
- Seek station/board method and permission evidence if pursuing local snowfall scores. Defer any new retention, enhanced archive, animation embedding or probabilistic program until separately approved.
