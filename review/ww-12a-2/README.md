# WW-12A.2 · Mountain v0.8.0 review

[Approved design](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/643ca877717fc46f5a41106a2ce5bc3cf769bdf4/review/ww-12a) · [Automatic guidance proposal](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/643ca877717fc46f5a41106a2ce5bc3cf769bdf4/review/ww-12a/automatic) · [Required HA update and rollback](HOST.md)

Implementation from verified main `8372fae4fe0b5f3dc18926e482027d709ab70fa0`. Draft #53 remains the design record. These are synthetic inputs and imagery in the private renderer. No provider or household access, public release or deployment.

![Light wall with the Summit observation, Lodge forecast and regional bulletin above seven dates, station readings and the Lodge camera](screens/1920-light-light.jpg)

|Viewport|Light|Dark|
|---|---|---|
|1920 × 1080, fixed dock|[Wall](screens/1920-light-light.jpg)|[Wall](screens/1920-dark-light.jpg)|
|1440 × 900|[Desktop](screens/1440-light-light.jpg)|[Desktop](screens/1440-dark-light.jpg)|
|430 × 932|[Phone](screens/430-light-light.jpg)|[Phone](screens/430-dark-light.jpg)|
|390 × 844|[Phone](screens/390-light-light.jpg)|[Phone](screens/390-dark-light.jpg)|
|320 × 640|[Phone](screens/320-light-light.jpg)|[Phone](screens/320-dark-light.jpg)|

[08:01 and previous report](screens/1920-dark-final.jpg) · [Remaining hours](screens/1920-dark-remaining.jpg) · [Powder](screens/1920-dark-powder.jpg) · [Model split](screens/1920-dark-split.jpg) · [Coverage gap](screens/1920-dark-gap.jpg) · [Stale stations](screens/1920-dark-stale.jpg)

## Comparison with WW-12A

The same Saturday case shows **3 cm overnight**, **2–3 cm by the next opening**, and **8–10 cm on Monday**. Blue Summit observations, violet Lodge guidance and teal regional text retain their order. The week, simplified mountain profile and uncropped still occupy the second row. The live renderer keeps real navigation, source status, theme controls and dialogs. The harness labels the synthetic footer and intercepts stills locally. Smaller screenshots show the full scrollable page.

|1920 × 1080 light case, CSS px|Approved|Candidate|
|---|---:|---:|
|Usable height above dock|984|984|
|Bottom of cards|934.88|935.02|
|Bottom of regional card|400.88|401.02|
|Visible image width|559.17|559.17|
|Minimum Overview control|44 × 44|44 × 44|

[Approved measurements](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/643ca877717fc46f5a41106a2ce5bc3cf769bdf4/review/ww-12a/measurements.json) · [Candidate measurements](measurements.json) · [Assertions](audit.js)

The embedded wall reserves 96 px and has no page scroll. Card bottoms leave 49 px for the footer and spacing. Long regional wording scrolls inside its card. The wall uses 70 px report figures, approximately 37 px station temperatures and 19 px discussion text. Checks compare geometry and content with design targets, without a pixel identity requirement. All 126 combinations passed across nine scenarios, both themes and seven sizes including 1024 × 768 and 768 × 1024. Seven dates stay aligned at every width. Measured text contrast in the Overview was at least 5.47:1. Desktop Chromium touch emulation cannot establish physical readability or iOS behavior.

* The Summit time, age, previous-report date and stale or unavailable states are independent of model windows. The Lodge opening retains overnight, remaining and complete periods. The final hour includes the full 08–09 bin. Trace plus exactly 1 cm displays “Up to 1 cm”. A higher endpoint rounding down to 1 instead shows “Trace to 1 cm”. Dry, missing, disagreement and incomplete coverage remain distinct. No model, ranking arithmetic, archive precision or calibration change.
* Each measured station retains its own time and quality. Unresolved air below the lowest sample stays hatched. Now, next opening and all 49 hourly positions control only the GFS profile. Air opens full detail. Existing measured inversion comparability rules remain in force.
* Camera selection, refresh, enlargement, attribution, gallery and existing external fallback remain available. Tests check all five resort GIF addresses without loading them, DriveBC exclusion, focus and enlargement. No viewer, allowlist, storage, proxy or bridge changes. WW-12B remains independent.

## Bulletin lifecycle

**Default behavior stays explicit.** See the [two switches](../../mountain_service/README.md#automatic-bulletin-display). Owner-reported private household permission does not expressly address repeated unattended retrieval or guarantee future API access. Keep automatic demand disabled wherever existing rights do not cover it. No new permission request, correspondence or source validation. [Prior source review](../ww-11a-1/SOURCES.md)

* When both switches are present, active Overview in a visible app shares the same read with Discussion, expanded Forecast guidance and Weather & Avalanche. Plain Forecast, refresh, passive session creation and hidden tabs add no automatic demand. The service snapshots checking, due time, content and validity under one lock. Older readers can ignore new fields. An absent capability or incompatible schedule falls back to explicit use. No extra operation, background collector, storage or archive.
* One fixed point operation, at most one start every 7200 seconds per uninterrupted process with a stable clock. Failures count. Longer Retry-After takes precedence and 401/403 stop for the process lifetime. No busy retry bypass. The document follows up locally six times at 700 ms then after 1.5, 3, 6 and 15 seconds. Exhaustion or local transport failure defers 60 seconds. A settled compatible result waits for server eligibility. Sherpa remains separately gated.
* A settled edition ends at the earlier of official expiry and start + 7230 seconds. The client charges the entire read and uses elapsed wall and monotonic clocks, clearing all visible copies and edition links on expiry. During a check, stale responses and superseded editions cannot restore old wording. A correction at the same issue and URL can increase the version. Conflicting identities, older issues and version regressions fail closed. A later issue may reset the version.
* **Known rollover**. If validity ends up to five minutes after the next eligible start, automatic mode reserves that slot until official expiry for all readers, including older clients. This can delay explicit rechecking by up to five minutes. At the five-minute boundary the cache still drops after 30 seconds of grace. In the simulated case the gap was **4½ minutes** plus retrieval time. There is no promise a replacement will have appeared.
* **Cold discovery**. If the first fetch itself returns an edition with five minutes left, the remaining **115 minutes** after expiry cannot be recovered inside the two-hour floor. Keep official access visible. Corrections can take around two hours or longer under delay, absence or backoff. An upstream delay can exceed the five-second reading goal.
* Leaving, hiding, losing health or disconnecting clears private text. A running check may finish once. Visible return revalidates. A transparent restart between healthy polls can go undetected until the next read. Restart loses process-local limits, stops, content and edition history. Never use restarts to clear provider stops.

Only the official regional weather field is rendered, as plain text in original order. Navigation scrolls within it. Ordered explicit PT intervals may identify current or next. Consecutive issue-anchored weekday headings, including independent heading lines, punctuation and mixed inline paragraphs, identify the literal local day without inferring a night cutoff. Vancouver calendar rules handle year changes and historical offsets. Unsupported prose, shared qualifications detected by the parser, overlaps or uncertain dates start at the beginning. Plain text cannot prove every section is independent. Discussion retains the full field with attribution, region, issue, expiry and version. Danger, problems and confidence stay separate. Regional wording never contributes to Lodge totals or safety classification.

## Resource evidence

[Raw comparison](resources.json) · [19 synthetic lifecycle traces](counts.json)

|Headless Chromium at 1920 × 1080|v0.7.2|v0.8.0 with automatic demand|
|---|---:|---:|
|Uncompressed HTML off + script, bytes|212388|244575|
|Cold JS used after GC, bytes|1754232|1822668|
|JS after five returns, bytes|2069864|2180124|
|Three renderer processes, summed RSS after returns, KiB|238820|234172|
|Document count / listeners, cold and after returns|1 / 48|1 / 53|

One Linux x86-64 run with 4096-byte pages, same synthetic weather and cameras off. RSS can double-count shared pages and varies between launches. The difference does not establish a memory saving. The candidate made six local bulletin reads across initial entry and five returns. Python tracemalloc measured 115539 peak and 21211 retained bytes for feed construction, parsing a preallocated 100000-byte JSON fixture padded with whitespace, timer and status. This excludes networking, process baseline and worker stack. No sustained hardware load, ARM64 16 KiB page, GPU, HA or 4 GB Pi capacity claim.

Twelve simultaneous cold reads plus subsequent reads and 100 reopens produced one upstream start. One and three continuously visible clients both produced 12 starts over 24 simulated hours, at most 1.2 MB of response bodies before overhead. No Sherpa starts. An actual process restart can cause an extra start.

## Reproduction and results

From the repository root with Python 3.12.14, Playwright 1.62.0, Chromium 156.0.8078.79 and Node 24.22.3. For deploy and archive fixtures, set RESTIC_PATH and NGINX_PATH to isolated executables and put Restic on PATH. This run used Restic 0.18.0 and nginx 1.26.3. Analysis tests need the repository history including `d6a58a1e3c868031c53a372b56c1c85de9868677`. ACCESS points to the [pinned read-only host subtree](HOST.md). Use a checkout containing the recorded staging commits. Capture, lifecycle and resource probes regenerate local evidence.

```sh
export CHROMIUM_PATH=/usr/bin/chromium
node --check mountain_service/dashboard.js
node --test tests/decision.test.cjs
python -B -m unittest discover -s tests -v
python -B -m unittest discover -s mountain_service/tests -v
python -B -m unittest discover -s deploy/pi/tests -v
python -B -m unittest discover -s poc/tests -v
python -B -m unittest -v $(git ls-files 'analysis/*test_*.py' | sed 's/\.py$//;s|/|.|g')
python -B review/ww-12a-2/host_test.py
python -B review/ww-12a-2/capture.py
python -B review/ww-12a-2/lifecycle.py
python -B review/ww-12a-2/resources.py
python -B review/v0.7.0/renderer.py | diff - review/ww-12a-2/manifest.json
python -B review/ww-12a-2/stage.py | diff - review/ww-12a-2/release.json
git diff --check
```

**439 tests passed**, including 23 decision, 63 dashboard, 82 service, 48 deployment, 16 proof-of-concept, 205 analysis and 2 offline host tests. One explicit root-only cross-UID Restic restoration drill skipped. Isolated restore, archive v1 framing and writer compatibility passed. Separately, all layout checks, lifecycle assertions, exact HTTP fingerprints and v0.7.2 → v0.8.0 → v0.7.2 scratch staging passed.

The first dashboard run reported 34 failures including superseded selectors, compact wall overflow and a combined powder and disagreement case. Updated assertions follow the new surfaces, compact height styling keeps the wall within bounds, and the paired powder cue takes precedence with model differences still visible. Missing lab binaries and historical objects were supplied locally before the final suites. No production restore, HA installation or physical device test was attempted.
