# Synthetic validation · WW-11A.1

Debian 13 x86-64, Python 3.12.14, Chromium 156.0.8078.79 with Playwright and Node 24.22.3. Testing used disposable directories, mock services, temporary Debian Restic 0.18.0 and Nginx 1.26.3 binaries, fixture-only media and loopback HTTP. No real household records, backup repositories, devices or production services.

**346 passed, one skipped** across the following suites. Counts exclude reruns, staging and the screen harness.

| Suite | Passed | Skipped |
|---|---:|---:|
| Dashboard | 60 | 0 |
| Service, providers, ingress and archive | 80 | 1 |
| Deployment and recovery fixtures | 48 | 0 |
| PoC | 16 | 0 |
| Offline analysis | 122 | 0 |
| Node decisions | 20 | 0 |

The cross-UID encrypted recovery drill requires an explicitly isolated root environment. It was skipped. A final CSS adjustment on the expanded short wall followed the complete dashboard pass. Rechecked the affected wall and expert cases, all screenshots and staging against the final runtime.

## Reproduce

Run from the repository root with the [browser test dependencies](../../tests/requirements.txt), Git history including the pinned WW-05A object, and CHROMIUM_PATH, NGINX_PATH and RESTIC_PATH pointing to test binaries. Run unprivileged in an isolated test environment.

```sh
python -B -m unittest discover -s tests -v
python -B -m unittest discover -s mountain_service/tests -v
python -B -m unittest discover -s deploy/pi/tests -v
python -B -m unittest discover -s poc/tests -v
python -B -m unittest -v $(git ls-files 'analysis/*test_*.py' | sed 's/\.py$//;s|/|.|g')
node --check mountain_service/dashboard.js
node tests/decision.test.cjs
python -B review/ww-11a-1/capture.py
python -B review/v0.7.0/renderer.py | diff review/ww-11a-1/manifest.json -
python -B review/ww-11a-1/stage.py | diff review/ww-11a-1/release.json -
git diff --check a4e7125 HEAD
```

## Checks

* [Browser tests](../../tests/test_live_dashboard.py) exercise real opt-in and synthetic responses. Two clients, return, Forecast toggles and selected-day detail used one upstream fixture call. No check on ordinary Overview or Forecast navigation. No Sherpa request from expert actions. Leave, expiry and failure clear content. A changed version shows the new wording. A malicious URL falls back to the official map. Literal HTML cannot create nodes or destinations.
* The conflicting IFS dry and HRDPS snow fixture preserves the model split through heavy, light, dry, rain, mixed, rising and falling levels, conditional and negated snow, Fernie versus Selkirks, uncertainty, missing night, 05:00–17:00 partial overlap and long text. Assertions compare the whole wording and unchanged decision cards. No inferred event, support or overlap badge. [Adapter tests](../../mountain_service/tests/test_backcountry.py) also cover malformed responses, missing and duplicate weather, future and regressed editions, expiry, single flight, backoff and access stops.
* [Capture harness](capture.py) and [visual review](README.md#rendered-examples) cover touch, focus return, blocked external navigation, light and dark, seven aligned days, widths and stale fallback. With a 96 px bottom dock the 1080 px wall measured 984 px for both content and viewport. A separate 900 px light wall stress run with an extended bulletin measured 804 px for both. New visible actions measured at least 44 × 44 CSS pixels. The existing seven narrow day columns retain their smaller widths. Reviewed phone wraps, scroll access, full model hours and source links, wall controls and footer. Dialog bodies scroll vertically with Close retained. No horizontal dashboard or dialog overflow observed.
* [Stage probe](stage.py) exercised the unchanged release utility in scratch in order 0.7.1 → 0.7.2 → 0.7.1. Twelve loopback responses across the two camera variants passed hashes, lengths, MIME, camera policy and no-store checks. Runtime hashes agree across the Python renderer and staged HTTP checks. Native and historical fixture transport digests match v0.7.1. No installation, host compilation, production backup verification or live provider test.
* Early runs encountered sandbox socket restrictions, fixed by approved loopback execution. An expanded wall Forecast initially displaced the graphs. The expanded layout now uses three columns. Short wall Weather overflow found in six fixture combinations was corrected by placing the lower sections side by side. A further long-text stress test found 40 px of excess height in the shorter expanded Forecast. Tightening only the open short-wall table spacing resolved it. Direct analysis subdirectory discovery broke package imports, corrected by running qualified modules. Missing optional binaries and the historical analysis commit were supplied to the local tests. No changes to deployment or archive tests.

Outside this validation are WebKit, actual Safari and Companion, physical wall and kiosk acceptance, the separate infrastructure compiler and encrypted recovery of the real accepted pair.
