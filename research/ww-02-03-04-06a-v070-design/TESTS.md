# Qualification ledger · 2026-12-28

Debian 13 trixie x86-64, Python 3.12.14, Playwright 1.62.0, Chromium 156.0.8078.79 headless, Node v24.22.3. No production connections. Local sockets and browser execution required sandbox escalation. Debian nginx 1.26.3-3+deb13u10 and restic 0.18.0-1+b4 were extracted in scratch, never installed as services. System rclone available. Disposable test databases and synthetic recovery only.

|Final run|Pass|Fail|Skip|
|---|---:|---:|---:|
|tests · browser|48|0|0|
|poc/tests|16|0|0|
|mountain_service/tests including Nginx and Restic|79|0|1|
|deploy/pi/tests|48|0|0|
|analysis atmosphere and snowfall attribution|19|0|0|
|[Node rules and recovery](test.js)|14|0|0|
|[Station parser through actual API](stations_test.py)|6|0|0|
|[Chromium component experiments](browser_recovery.py)|5|0|0|
|[Pinned host compatibility](bridge_test.py)|3|0|0|
|Total unit and browser tests|238|0|1|

Separately, the WW-01 characterization script passed (reproduces defects). [Rendering sweep](qualify.py) passed 190 Overview combinations, with further dialog, tab, interaction and frame assertions in the same run. [Contact sheet](sheet.py) rendered successfully. These scripts are outside the test count. The one privileged root/cross-UID restore test was deliberately skipped as an explicit isolated drill is required. No permission or production changes for testing.

## Commands

From repository root in a workspace with sibling `audit` detached at `4d4952699ac187d15762af626ab6fa6a48adcadb` and `infra` containing `26b28ce79e1b7cca13f111d70fb0087e71b11009`. Main base `d114cfc567e660edf4edf35c2a7982280dad5a2c`. The first browser and PoC runs used the WW-01 checkout. Runtime and test trees were identical. The audit command re-renders its own synthetic evidence in that disposable checkout. The final service, deployment and analysis runs used the Mountain design checkout. Log redirection omitted.

~~~bash
git diff --exit-code d114cfc 4d49526 -- tests mountain_service poc index.html
(
 cd ../audit
 CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s tests -v
 CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s poc/tests -v
 PYTHONPATH=. CHROMIUM_PATH=/usr/bin/chromium python -Bu research/ww-01-comprehensive-audit/audit.py
)
(
 export HOME=/workspace/scratch/deps RESTIC_PATH=/workspace/scratch/deps/extracted/usr/bin/restic NGINX_PATH=/workspace/scratch/deps/extracted/usr/sbin/nginx
 export PATH=$HOME/extracted/usr/bin:$PATH
 python -B -m unittest discover -s mountain_service/tests -v
 python -B -m unittest discover -s deploy/pi/tests -v
 python -B -m unittest analysis.test_atmosphere analysis.test_snowfall_attribution -v
)
cd research/ww-02-03-04-06a-v070-design
node test.js
python -B stations_test.py
python -B bridge_test.py
python -B browser_recovery.py
python -Bu qualify.py
python -B sheet.py
~~~

Scratch dependency preparation used an empty directory, isolated APT configuration and the trixie main repository following [WW-01 evidence](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/4d4952699ac187d15762af626ab6fa6a48adcadb/research/ww-01-comprehensive-audit/evidence.md). Use equivalent tools on PATH or point the two variables at matching binaries.

~~~bash
mkdir -p /workspace/scratch/deps/lists/partial
cd /workspace/scratch/deps
echo 'deb https://deb.debian.org/debian trixie main' > sources.list
printf '%s\n' 'Dir::Etc::sourcelist "/workspace/scratch/deps/sources.list";' 'Dir::Etc::sourceparts "-";' 'Dir::State::lists "/workspace/scratch/deps/lists";' 'Dir::Cache "/workspace/scratch/deps/";' 'Acquire::Languages "none";' 'Dir::Etc::Parts "-";' > apt.conf
export APT_CONFIG=$PWD/apt.conf
apt-get update && apt-get download restic nginx
for pkg in *.deb; do dpkg-deb -x "$pkg" extracted; done
~~~

## Results and scope

* WW-01 reproduced 4.999… and 14.999… sums, seventh block loss, null-tail peak omission, same SVG despite advancing time and changing sign, zero immediate weather reads on return with timer held, and no retry after same-slot failure. Node tests cover exact and near boundaries, eligibility and civil dates, partial windows, dry versus absent, joint support, non-overlapping timing, near freezing, gaps, hourly lead and both old and missing data. See [station analysis](STATIONS.md) for the parser and freshness experiments.
* Chromium component checks used injected events and clocks. Burst of pageshow, focus, resume, online and visibility events after pagehide produced one additional weather read. No mutation. Delayed older response, denial, network error, 503, stale cache and recovery tested with controlled promises. Advancing one cold hour can retain geometry while valid time changes. Changing the sign now changes the SVG. A corrupt synthetic PNG, valid same-path retry and corrected-stamp re-read produced three network interceptions with explicit fetch and bitmap decode. Late decode/closure, missing metadata and expiry were exercised separately. Actual authority and watchdog remain integration gates.
* Both production variants compiled. Mutated page/script, study HTML and changed substitution counts were rejected. The unmodified pinned parent, bridge and compiled live renderer ran with synthetic results in an opaque iframe. Two view and two weather operations across initial entry and frame recreation. Forecast restored. Authenticated HTTP denial removed the frame. No bulletin, Sherpa or refresh mutation on WS during that scenario. The existing upstream user/session tests and historical deployment evidence were read, not rerun in HA. No actual candidate host, real identity, iOS, private traffic or release compatibility proof.
* Five sizes × two themes × 19 synthetic cases. Document widths fit, zero measured sub-44 px active controls, no measured active card horizontal overrun or running animations with reduced motion. Tab/detail assertions include Escape and focus return from agreement, keyboard range movement, camera navigation and no resort loop on road. The other browser suite verifies all five addresses and a synthetic swipe. Layout tools use CSS px with Chromium touch support. Phone sizes are browser viewports. Separate synthetic 96 px dock fixtures passed at 1920×1080 and 390×844.

|Viewport|Overview document height, both themes|
|---|---|
|1920×1080|1080|
|1920×984|984|
|1366×768|768|
|390×844|2154–2189|
|320×568|2061–2103|

Minimum calculated WCAG text contrast against panel, ground, inner and forecast tint in the order text / muted / blue / violet / gold was 11.80 / 7.21 / 8.24 / 7.19 / 8.74 dark and 12.39 / 5.83 / 5.66 / 6.17 / 6.03 light. These are token checks. Glare, gradients, graphical contrast, focus order everywhere, voice output, zoom, kiosk power state and physical distance were not certified.

## Development failures and limits

Initial local file navigation was blocked by browser policy. Rendering uses intercepted synthetic URLs. The first wall layout exceeded the dock budget and was tightened. The contrast checker initially expected hex while one token was named white. An early Node run had two wrong expectations from epoch-hour assumptions (1970 winter uses UTC−08) and a hole within the tested window. Corrected both. A duplicated selector after dialog close required scoping and cleanup. Initial same-src test counted two requests instead of three, leading to the explicit fetch experiment. First service run skipped three optional binary tests plus the root drill. Final run recovered all except the root drill. No outstanding failure in the final listed runs. Work still requires pinned production implementation, real HA negative tests, device acceptance and paired recovery. No live skill, run count, chronology of individual station publication or archive continuity conclusion.
