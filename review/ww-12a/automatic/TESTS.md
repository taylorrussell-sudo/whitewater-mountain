# WW-12A.1 · Isolated evidence

All requests in the tables are simulated. [Design](README.md) · [17 service traces](counts.json) · [168 browser measurements](metrics.json) · [15 Chromium captures](screens/)

## Reproduce

From a checkout with Python 3, Playwright for Python, system Chromium and Node already available, run the following commands. Set `CHROMIUM` to the browser path if it differs from `/usr/bin/chromium`. No installation, provider credentials or live service required.

```sh
python3 -B -m unittest mountain_service.tests.test_backcountry
node --test tests/decision.test.cjs
cd review/ww-12a/automatic
python3 -B lifecycle.py
python3 -B examples.py
python3 -Bu capture.py
```

The first two suites passed 6 and 20 tests. The remaining commands regenerate counts, normalized examples, metrics and images. Timing and browser layout use test clocks. Font, JPEG and layout results can vary by environment. The review page has connect-src none and the browser harness rejects non-loopback page requests. No outside request or page error was observed in the sweep.

## Service checks

[lifecycle.py](lifecycle.py) injects a clock and blocking fake fetch into the existing Backcountry object. It calls the real parser, feed lock, worker, cooldown, status and lazy expiry paths. Thread barriers keep the worker pending during concurrent opens. Timer construction is mocked, so background pruning itself is outside this test. Proposed response hints are observed under a second lock with the worker held. Production must return the fields in **one** locked snapshot. Every fetch asserts the fixed URL and byte ceiling. Zero Sherpa starts in all runs.

| Scenario | Local reads | Simulated upstream starts | Result |
|---|---:|---:|---|
| 12 simultaneous cold readers, 3 follow-ups, 100 reopens | 115 | 1 | No duplicated work |
| Same sequence through 10 h hidden and 3 returning clients | 121 | 2 | No starts while hidden, expired text absent |
| Same sequence plus service restart | 124 | 3 | One extra start at the same timestamp after RAM reset |
| 24 h visible, one client | 24 | 12 | 00 through 22 elapsed hours, 2 h apart |
| 24 h visible, three clients | 72 | 12 | Identical upstream timestamps |
| Eligibility 20 s before expiry | 6 | 2 | Second start at +7,220 s on replacement |
| Expiry five minutes after check | 7 | 2 | No text for 115 min before +7,200 s |
| Correction, lower version, older issue, new issue, future and expired editions | 29 | 7 | v2 replaced v1 at eligibility. No earlier detection, stale rollback or future prose |
| Timeout, malformed, expired, empty, 503 with 60 s wait, each | 12 | 3 | After success, failed renewal clears data. Recovery at +14,400 s |
| 429 with 10,800 s wait | 12 | 3 | +0, +7,200, +18,000 s |
| Provider 401 and 403, each | 8 | 2 | No third start even 24 h later |
| Disabled | 3 | 0 | No demand |

The first three rows are cumulative. The 24 h runs are half-open, with a 450 ms synthetic response, one 700 ms follow-up per client per check and a new issue at 12 h. The service tests model settled scheduling directly. They do not measure real traffic, physical latency or provider availability. The 12-start ceiling assumes one process and a stable clock. Repeated browser opens can add local reads. Repeated service restarts can add upstream starts.

## Browser checks

[capture.py](capture.py) connected three independent Chromium pages at 1920, 1440 and 390 px to one injected service via a test function. The read order is deterministic with all three entering before each worker is released. Python's separate barrier test exercises concurrent requests. No transport, HA or provider was connected.

| Phase | Cumulative local reads | Cumulative upstream starts | Assertion |
|---|---:|---:|---|
| Empty, then first return | 6 | 1 | All three displayed the entire field without a tap |
| Two-hour due time | 12 | 2 | Correction reached the open wall dialog, desktop and phone |
| 10 h pagehide | 12 | 2 | No retained DOM copy or extra reads |
| pageshow and duplicated online events | 18 | 3 | One demand and one follow-up per client |
| Due check returns 429 | 24 | 4 | Cleared throughout a three-hour provider wait |
| Eligible recovery | 30 | 5 | Same recovered issue on all three |

The guard suite also rejected a bad URL, version zero, future issue, cache beyond validity, empty weather, late response after leave and response exhausted in flight. It checked literal markup rendering, lower edition rejection, no read across a local period boundary, blocked access for 24 h, ten bounded busy follow-ups in 30 s and scrolling over 2,000 characters. Overlap, reverse order, duplicate headings, a preamble and unsupported zone stayed in source order. These examples cannot certify arbitrary prose or publication conventions.

## Layout and reading

[examples.py](examples.py) builds fictional multi-day reports through the real weather normalizer. [demo.js](demo.js) runs only under the review's auto query. The original stylesheet is unchanged. Chromium 156.0.8078.79, device scale 1, touch enabled, reduced motion. Twelve states × two themes × seven viewports passed. All 112 populated cases contained the exact normalized field in both the scroll region and one-tap dialog. The initial paragraph aligned within one pixel and fit completely. In all 14 expiry runs the four-second fixture cleared from both card and open dialog. Checking, failed and stopped modes displayed no weather. The other five cards' HTML matched the corresponding original fixture for every run, including Lodge agreement and seven-day output.

| CSS viewport | Available height | Lowest regional card edge across cases | Reading |
|---|---:|---:|---|
| 1920 × 1080 | 984 | 401 | No outer scroll. Cards end at 935, dock begins at 1000 |
| 1440 × 900 | 804 | 424 | Regional card visible |
| 1024 × 768 | 672 | 687 | Some cases require vertical scroll |
| 768 × 1024 | 928 | 658 | Regional card visible |
| 430 × 932 | 836 | 805 | Whole regional card visible |
| 390 × 844 | 748 | 818 | [Day at entry](screens/phone-entry.jpg) shows the text. Scroll for [validity](screens/phone.jpg) |
| 320 × 640 | 544 | 792 | Scroll to [overnight](screens/narrow.jpg) |

The fixed mock dock reserves 96 px. Mobile captures except phone-entry center the card or show its dialog. No horizontal page scroll, clipped cards, overlapping controls or split seven-day rows detected. Visible Overview controls measured at least 44 × 44 CSS px. Regional body text measured 19 px. Minimum sampled HTML text contrast was 4.88 to 1 light and 6.56 to 1 dark, rounded down. [Audit method](../audit.js) uses text ranges, computed layers and sRGB relative luminance. Manual native-scale inspection included wall, phone, narrow, correction and full discussion views. Small navigation and demo labels reach 11 px at 320. Long text intentionally scrolls. Lower cards can extend below a phone viewport.

**Corrections during validation** · Initial phone renders cut through the next paragraph. Period alignment now leaves subsequent paragraphs in the same scroll region below the initial frame. An expired service fixture originally exercised supersession because its issue was older. A distinct later-but-expired edition now exercises expiry independently.

**Limits** · The offline page replays fixed samples and does not run an ongoing forecast clock. Its first local 700 ms response and four-second expiry are illustrative. The multi-page test exercises the schedule with virtual time. Only explicit page events were simulated. No real sleep, mobile browser, long-running kiosk, authenticated ingress, session revocation, process supervision, real corrections, hardware budget or recovery exercise. No claim of universal five-second comprehension or WCAG conformance. SVG, dock and native picker internals are outside the HTML contrast and target checks. Test real typography, long regional names, larger text, focus during replacement, clock jumps, disconnection and simultaneous host traffic before deployment.

**Approved design regression** · Ran the original `review/ww-12a/capture.py` in a scratch copy including the new scripts. All 288 original checks passed. The measurement file and every regenerated screenshot compared byte-for-byte equal to the approved originals. No prior captures were overwritten.
