# Reproduction and evidence ledger

28 December 2026 UTC. Debian 13 x86-64, 4,096-byte kernel pages, Python 3.12.14, SQLite 3.53.1, Playwright 1.62.0, system headless Chromium 156.0.8078.79. Source basis d114cfc567e660edf4edf35c2a7982280dad5a2c. All app and archive cases are synthetic. No private data or real-time provider imagery needed. Loopback and local Unix sockets required. Disposable SQLite, Nginx, Restic and mock service/recovery paths only. No Pi, production database, collection, migration or backup access.

## Final existing suite results

|Suite|Passed|Failed|Skipped|Coverage|
|---|---:|---:|---:|---|
|tests|48|0|0|Static scenarios, live fixture, themes, layout, camera, touch, framing, refresh and guidance|
|mountain_service/tests|79|0|1|Adapters, API, profiles, writer, replay, encrypted fixture recovery, real loopback Nginx|
|deploy/pi/tests|48|0|0|Staging, simulated upgrades, rollback, synthetic System adapters and encrypted restore|
|analysis test modules|53|0|0|Atmosphere, verification, phase, attribution, snowpack and winter|
|analysis.archive_expansion|22|0|0|Format, queue, rollover, recovery, encrypted retention and corruption|
|poc/tests|16|0|0|Underlying normalization, bin and storage contracts|
|Total|266|0|1|267 discovered across correct invocations|

Only mountain_service/tests/test_archive_system.py:127 test_root_cross_uid_configuration_and_archive_restore skipped, requiring isolated root and an explicit drill switch. No privileged identity change attempted. This is not ARM64, a native iOS run, owner acceptance, a real HA instance, a provider forecast validation, or a private backup recovery. The companion review used the merged code and prior qualification, not that repository's live environment.

### Commands from repository root (Bash)

The workspace already had Playwright and Chromium. Optional tools were extracted, never installed as services. In empty /tmp/wwdeps with a lists/partial subdirectory, used a single Debian trixie main source and isolated APT config. Package versions for reproduction: nginx 1.26.3-3+deb13u10 and restic 0.18.0-1+b4 amd64. Tests also had system rclone available.

~~~bash
git ls-remote origin HEAD refs/heads/main
git rev-parse 04f1b68 1724982 6f99edd
CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s tests -v
python -B -m unittest discover -s poc/tests -v
python -B -m unittest analysis.test_{atmosphere,mountain_research,snowfall_attribution,snowfall_drivers,snowpack,verify_nelson,winter} -v
(
  export RESTIC_PATH=/tmp/wwdeps/extracted/usr/bin/restic NGINX_PATH=/tmp/wwdeps/extracted/usr/sbin/nginx
  export PATH=/tmp/wwdeps/extracted/usr/bin:$PATH HOME=/tmp/wwdeps
  python -B -m unittest discover -s mountain_service/tests -v
  python -B -m unittest discover -s deploy/pi/tests -v
  python -B -m unittest analysis.archive_expansion.test_{expansion,retention} -v
)
~~~

To reproduce temporary dependency resolution on the same Debian environment, in clean scratch only. Apt package revisions may change.

~~~bash
mkdir -p /tmp/wwdeps/lists/partial
(
 cd /tmp/wwdeps
 echo "deb https://deb.debian.org/debian trixie main" > sources.list
 printf '%s\n' 'Dir::Etc::sourcelist "/tmp/wwdeps/sources.list";' 'Dir::Etc::sourceparts "-";' 'Dir::State::lists "/tmp/wwdeps/lists";' 'Dir::Cache "/tmp/wwdeps/";' 'Acquire::Languages "none";' 'Dir::Etc::Parts "-";' > apt.conf
 export APT_CONFIG=/tmp/wwdeps/apt.conf
 apt-get update && apt-get download restic nginx && for pkg in *.deb; do dpkg-deb -x "$pkg" extracted; done
)
~~~

## WW-01 scripts · three passed

~~~bash
PYTHONPATH=. CHROMIUM_PATH=/usr/bin/chromium python -Bu research/ww-01-comprehensive-audit/audit.py
PYTHONPATH=. python -B research/ww-01-comprehensive-audit/replay.py
PYTHONPATH=. python -B research/ww-01-comprehensive-audit/decision_cases.py
~~~

- [audit.py](audit.py) → [text output](characterization.txt) and [synthetic screenshots](ux.md). Verifies production file diff against base. Uses review/v0.6.0/capture.py fixtures and review/v0.4.1/capture.py:19–33 traffic guard. Served by preview handler with synthetic labels, dock, still images and mock data. Screenshots use the original dashboard.js before instrumentation. The preview tweaks snow and temperature in the browser response without recomputing server aggregates, so screenshot evidence is for layout, not server/client numerical parity. Re-running overwrites only these research captures. Font metrics and JPEG bytes can vary.
- In a separate page it exposes existing lexical functions from dashboard.js through a test-only insertion in transit and steps the real poll with scheduled timer held. No disk modification of runtime files. Checks exact UTC boundaries including historical transitions, missing, null, zero, sentinel exclusion, simulated new IFS values with unknown issue, seventh block aging, selection tiers, spread, stale and skew gates, GFS signs, zero band, missing levels, multiple roots and elevated warm nose. Same-response advancing hour changes text with identical SVG. A four-hour server clock advance plus synthetic return events triggered zero immediate weather reads, controlled poll triggered one. 503 then successful read recovered. Mock failure and new Sherpa slot exercised real image callbacks. This demonstrates missing immediate revalidation, not a four-hour real browser sleep or persistent production failure. Characterization asserts today's defects, so future corrected builds should fail those expectations until intentionally updated.
- [replay.py](replay.py) → [results](replay.txt). Uses git show of the installed pin's archive.py in temporary storage with current store/source imports. Calls current sender envelope and pinned record/as_of directly, not the installed process or a socket test. The actual verifier uses a standalone SQLite backup of that synthetic DB. Tests repeat and revert, ID ties, gap threshold, pre-ingest cutoff, common coverage and the actual two generated page fingerprints plus script fingerprint. Date labels and counts are synthetic.
- [decision_cases.py](decision_cases.py) → [results](decisions.txt). A research-only specification of proposed flags, symmetry and degradation plus example metrics using the existing analysis functions. Independent synthetic probabilistic illustration. No calibration or production scoring.

### Failed attempts and checks outside the tests

- Sandbox denied loopback and Unix socket creation on initial discovery. Re-ran with local socket access. Plain discovery from analysis lost package context (five relative import failures after the socket issue was removed). Replaced with explicit package modules. Initial optional skips were rerun using isolated Debian binaries. Table counts final invocations only.
- Research harness development exposed a case-sensitive unavailable assertion, an incorrect one-pulse counterexample (a later overlapping window still contained that pulse) and a CSP rejection of string evaluation. Corrected capitalization, used two pulses requiring both endpoints, and used a Playwright property assertion without changing CSP. First direct verifier attempt rejected fixture WAL sidecars. Used a separate sealed synthetic copy, preserving the guard. No unresolved test failure.
- The GitHub connector verified infrastructure #8 and main, pinned code and provider source. Web documentation search and header qualification were separate from offline execution. Some older MSC URLs and generic viewer paths were inaccessible, so current official pages and linked source were used. GIF web rendering was unavailable. Shell network access required approved execution outside the restricted sandbox. Only public linked GIF headers were checked, one request per destination with spacing, no recording. Commands for the metadata check already performed, **not part of offline replay**, were as follows.

~~~bash
curl -IsS --max-time 12 https://webcams.skiwhitewater.com/webcams/time-lapse/weatherstick.gif | grep -Ei '^HTTP|^Content-(Type|Length)|^cache-control'
for view in lodge summit glory raven; do
 sleep 11
 echo "$view"
 curl -IsS --max-time 12 "https://webcams.skiwhitewater.com/webcams/time-lapse/$view.gif" | grep -Ei '^HTTP|^Content-(Type|Length)|^cache-control'
done
~~~

No model or historical weather API probes, live app sessions, production diagnostics, service starts on the Pi, source opt-ins or retention changes. See [outstanding evidence](release.md#essential-read-only-questions-for-the-operator).
