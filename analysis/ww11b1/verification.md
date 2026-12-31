# Offline verification · 2026-12-30 Nelson

Cloud Linux, Python 3.12.14, current America/Vancouver tzdata. From repository root, Bash. Only synthetic data and public code. Base a4e7125fdbb18bd7e35e119155c1ca6b7de66cdf. The older WW-05A Git object d6a58a1e3c868031c53a372b56c1c85de9868677 was present for the existing synthetic recovery tests.

```bash
python -B -m unittest discover -s analysis/ww11b1 -t . -v
python -B -m analysis.ww11b1 > analysis/ww11b1/demo.txt
python -B -m analysis.ww11b1 | cmp - analysis/ww11b1/demo.txt
python -B -m analysis.ww11b1 --technical >/tmp/ww-tech
python -B -m analysis.ww11b1 --metrics >/tmp/ww-metrics
python -B -c 'from analysis.ww11b1.demo import january; import json; print(json.dumps(january()))' > /tmp/ww11b1.json
python -B -m analysis.ww11b1 --pilot /tmp/ww11b1.json --technical
python -B -m analysis.ww11b1 --pilot /tmp/ww11b1.json --metrics | cmp - /tmp/ww-metrics
python -B -m unittest analysis.test_{atmosphere,mountain_research,snowfall_attribution,snowfall_drivers,snowpack,verify_nelson,winter} analysis.snowstudy.test_{study,replay,recovery} analysis.archive_expansion.test_{expansion,retention} -v
CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s tests -v
node --test tests/decision.test.cjs
git diff --cached --check
```

* **46 new tests passed.** Includes independent formula arithmetic and limits, parity cancellation, conversion and phase masks, units and malformed values, cell changes, DST and exact cutoffs, latest-vintage exclusion, v1 in-memory replay, raw-only evaluation, censored/uncertain and other-site boards, daily dependence, metrics, sensitivity boundary and reproducible JSON. The output comparisons were byte-identical. The technical pilot has nine openings, five invented wet blocks, four quiet blocks and one later opening withheld. Its artificial errors say nothing about Whitewater skill.
* **Existing analysis** ran 122 tests. Initially the sandbox denied a disposable Unix socket for test_real_queue_backpressure_and_writer_restart. Repeating with local socket permission gave 118 passes and four skips. Restic was unavailable for test_local_encrypted_selective_restore and the three RetentionTest cases covering root layout, grouping/prune recovery and sealed corruption. No encrypted-recovery qualification or operational verification claimed.
* **Existing UI** initially reported seven errors with sandbox-denied loopback sockets and Chromium launches. Reran with local fixture and browser permissions. All 57 tests passed. Node decision suite passed. Whitespace check passed.
* No live validation, real archive reader execution, permissions verification, migration, production preflight, deployment, private backup access or Pi performance test. Selection and scoring assume trusted inputs. Separate review is necessary before any real execution.
