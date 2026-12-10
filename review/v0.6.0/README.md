# Whitewater Mountain v0.6.0 candidate

Built on repository main `f55c54146abc0e351d83be1d9ee69e9e17ffacd3` and the owner-accepted application v0.5.3 `04f1b68b1f3c36e91571a2a0674195e0703ea527`. The independently installed writer remains pinned at `6f99edd726585a3a8de4254bbc2ab0b97497cb21`.

## Walkthrough

- **Overview.** The Summit snow plot report retains overnight snowfall, last 24 h snowfall and base depth. Lodge guidance shows new forecast snow by the next assumed 9 a.m. opening, with exact start and end shown in Nelson civil time. Select complete future bins within 4 p.m.–9 a.m. and retain missing and zero distinctly. Seven IFS outlook blocks show snowfall over each complete 24-hour interval and temperature at the block start.
- **Forecast.** Compare IFS and HRDPS over identical complete pre-opening and 24/48/72-hour windows. Consider a spread of 5 cm or greater material for display, using totals before rounding. The matched peak is a common 24-hour window with the strongest single model amount within the next 72 hours, choosing the earliest start on ties. Both model totals are shown for that window. If no common 24-hour window exists, the strongest supported model-only window is labeled with the model. The IFS-only extended peak uses complete IFS windows ending beyond the HRDPS time axis. A gap invalidates the affected model total.
- **Atmospheric detail.** Open from Overview or Forecast. GFS uses the existing per-hour derived crossings, exact-zero layers and sampled, above-terrain intervals. Station values have their own source and validity. Use Forecast inversion analysis for observed and model temperature contrasts and supported timing brackets.
- **Weather & Avalanche.** Open the expert outlook on Avalanche Canada for the Kootenays and South Rockies. With private display enabled, the backcountry card uses the official bulletin resolved at the Lodge point. The discussion includes published problem aspects by elevation where available, confidence and bulletin weather. Open the Sherpa dialog by touch for a larger view. Links use the existing wall external-link and copy flow. [Source qualification and request/cache policy](source-qualification.md)

## Synthetic screenshots

The wall captures render the candidate at 1920×1080 with the existing 96 px fixture dock reservation. The phone captures are full-page at 390 CSS px. Every bulletin, chart, weather record and camera image displayed here is synthetic.

| View | Screenshots |
| --- | --- |
| Overview | [Dark](wall-overview-dark.jpg) · [Light](wall-overview-light.jpg) · [Phone](phone-overview-dark.jpg) |
| Forecast | [Dark](wall-forecast-dark.jpg) · [Light](wall-forecast-light.jpg) |
| Weather & Avalanche | [Dark](wall-avalanche-dark.jpg) · [Light](wall-avalanche-light.jpg) · [Phone](phone-avalanche-dark.jpg) |
| Avalanche problems and weather | [Detail](wall-bulletin-light.jpg) |
| Sherpa meteogram | [Enlargement](wall-sherpa-light.jpg) |
| Atmospheric detail | [Dark](wall-atmospheric-dark.jpg) · [Light](wall-atmospheric-light.jpg) |

Recreate the captures with the existing test dependencies and Chromium. The harness uses loopback servers and fixture responses.

```sh
PYTHONPATH=. CHROMIUM_PATH=/usr/bin/chromium python -B review/v0.6.0/capture.py
```

## Verification

Python 3.12.14 and headless Chromium 156 on the development Cloud host. All browser/API fixtures ran against disposable loopback services.

| Check | Result |
| --- | --- |
| `CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s tests -v` | 48 passed. Covers bulletin and Sherpa touch paths and expiry, matched snowfall and missing bins, modeled coverage and shared focus return, 1080p/900p wall panels with dock reservation, responsive layouts, both themes, webcam gesture and external navigation regressions. |
| `python -B -m unittest discover -s mountain_service/tests -v` | 76 passed, 3 skipped. Covers Lodge point contract, expiry, stale versions and unknown ratings, PNG limits/cycle, provider backoff and concurrency, cache/HTTP contracts and forecast archive regression. |
| `python -B -m unittest discover -s deploy/pi/tests -v` | 42 passed, 5 skipped. Covers upgrade preflight, failure/rollback simulation and archive adapter contracts. |
| Exact writer pin smoke test | The v0.6.0 collector made two synthetic point fetches and the independently staged `6f99edd` writer recorded exactly one IFS and one HRDPS sighting over its socket. Both replayed with schema v1. |
| Permanent utility staging | `GitRelease.stage` staged the candidate commit in a disposable directory and verified the runtime tree and `--version` output `0.6.0`. |
| Screenshots | The capture harness rendered both themes, a 390 px phone and the docked 1920×1080 fixture. No provider content was used. |

The original candidate run skipped checks requiring optional Restic or Nginx binaries or the isolated root recovery setup. The review correction separately passed two targeted tests for the exact pinned utility’s configuration transaction and real loopback Nginx guidance. [Targeted commands and results](upgrade-activation.md)

## Private activation and recovery impact

Official links are available by default. The installed Mountain upgrader at `1724982bb75d56945974917da0bad5a0eb4ce558` accepts the independently optional `--avcan-bulletin` and `--avcan-sherpa` switches in the existing `MOUNTAIN_COLLECT_ARGS` entry. Use the reviewed SHA and digest-pinned configuration plan for activation. The two status routes require `X-Mountain-Guidance: 1` and the PNG is served at a same-origin versioned path. The existing ingress templates forward them without response buffering or caching and preserve no-store. Verify the effective installed configuration before enabling. Outbound HTTPS uses the documented API and official meteogram hosts. [Pin and targeted verification](upgrade-activation.md) · [Pi activation and rollback](../../deploy/pi/README.md#private-avalanche-canada-display)

The backcountry adapters are outside the scheduler, SQLite and archive sender. The new provider data is in process memory only. No schema migration, archive commissioning, backup schedule, retention change or extra numerical weather model requests are required. The approved Calendar exchange, home navigation, framing and kiosk contracts are outside the candidate diff. The pinned utility was exercised through both configuration-plan activation and rollback after staging. Review the normal recovery prerequisites and track any independently authorized environment change as private configuration. Rollback uses the approved v0.5.3 release and service configuration for the existing Mountain utility. The writer remains independent throughout.

The project has verified bounded source samples and synthetic behavior. Longitudinal provider availability, sustained image publication, text/numerical access for independent expert weather and physical Pi/wall acceptance remain open. Keep the Whitewater clock confirmation and expanded archive opt-ins off for this candidate. No production installation, merge or approval is recorded.
