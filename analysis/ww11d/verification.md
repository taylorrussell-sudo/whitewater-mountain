# WW-11D · Synthetic validation record

31 December 2026 in Nelson. Cloud Linux x86-64, 4096-byte pages, Python 3.12.14 and isolated /usr/bin/python3 3.13.5, current America/Vancouver rules. Base `961ecd077f0c2fd019d4ad7b3021d1e0c0982c54`. Implementation `2e8623eacf868ee49b3eed13a7e775f9589e67c1`. Launcher and demonstrations `a665d57285b531fd2be1e4c972d8453cdfbb5529`. The active dashboard, HA, writer, backup integration and schema are untouched.

## Reproduce offline

From the repository root as an ordinary user, supply the public pilot Git object and its ancestry per [stage A](operator.md) in the test clone before disconnecting. Use a local trusted Restic executable on PATH or set RESTIC_PATH to its absolute path. The run here used the official Linux amd64 0.18.1 binary checked against its release SHA256SUMS in disposable Cloud scratch. No provider or remote backup access. Tests write only fabricated databases and disposable local encrypted repositories. Run the package checks against committed HEAD because the assembler reads Git objects.

```bash
set -eo pipefail
python -B -m analysis.ww11d --measure | cmp - analysis/ww11d/demo.txt
python -B -m analysis.ww11d --technical --measure | cmp - analysis/ww11d/technical.txt
WW11D_MEASURE=1 python -B -m unittest discover -s analysis/ww11d -t . -v
bash -n analysis/ww11d/operator.sh
/usr/bin/python3 -ISB analysis/ww11d/pack.py 2e8623eacf868ee49b3eed13a7e775f9589e67c1 | sha256sum
python -B -m unittest discover -s analysis/ww11b1 -t . -v
python -B -m unittest analysis.test_{atmosphere,mountain_research,snowfall_attribution,snowfall_drivers,snowpack,verify_nelson,winter} analysis.snowstudy.test_{study,replay,recovery} analysis.archive_expansion.test_{expansion,retention} -v
CHROMIUM_PATH=/usr/bin/chromium python -B -m unittest discover -s tests -v
node --test tests/decision.test.cjs
git diff --check 961ecd077f0c2fd019d4ad7b3021d1e0c0982c54 HEAD
```

|Suite|Pass|Skip|Result|
|---|---:|---:|---|
|WW-11D|37|0|22 analysis and 15 package tests, including local encrypted recovery|
|WW-11B.1|46|0|Physics, projection and experiment regression|
|Existing offline analyses|122|0|Includes WW-10A, snowstudy, archive format, encrypted recovery and retention fixtures|
|Dashboard simulations|60|0|Loopback Chromium checks|
|Node decisions|20|0|Calculation and display regressions|

All 285 tests passed. Pre-existing suite logs were retained from the first execution, with no changes to those suites or their inputs on resumption. The first WW-11D package run had one test assertion failure. Its first 20 synthetic sightings included a repeated IFS payload, yielding 11 IFS and 9 HRDPS. The revised test asserts both counts and the repeat. Technical-mode routing was also corrected to capture the mode before the nested legacy callback shadows its arguments. Both output modes are checked against sealed fixtures.

* [History tests](test_history.py) cover temperature and wind boundaries, units, clipping, missing wind/air/water, weighting, dry and trace bins, missing axes, HRDPS null tails, reused payloads, point changes, tie order, ingestion and age cutoffs, partial calendars, UTC and civil transitions, matching future intervals, upper tails, threshold direction, rolling support, persistence, analogues, dependence, empty samples and deterministic bounded output.
* [Package tests](test_package.py) check public package identity, approval interlocks and non-root refusals. Synthetic v1 pairs exercise both report modes, the isolated import path and probe, UUID/hash mismatch, unexpected schema or sidecar, corruption, repository and checkpoint mismatch, partial restore and unknown residue. Synthetic cancellation and cleanup faults withhold output. The encrypted test uses the inherited selection and verified two-file restore code against a fresh local Restic v2 repository with a third unrelated directory. It then copies the restored pair only within the disposable fixture for a reader check. The exact public verification snippet was also run successfully in an independent temporary bare clone.
* The optional Linux user namespace feasibility check failed because the UID map was read-only. The approval retry was interrupted. No privileged retry, sudo execution, real chroot, cross-UID, systemd, remote authentication, actual receipt, power-loss or Pi run is claimed. The test stand-in uses a restricted import path and substitutes the temporary home for the jail. Exclusion, local credential handling and host bindings require independent target review. Missing pilot objects or Restic will skip corresponding tests on other computers. A skip is a validation gap.

## Resource evidence

Single runs, elapsed wall time and Linux process high-water RSS. No Pi extrapolation or service load measurement.

|Synthetic work|Seconds|Peak KiB|Scope|
|---|---:|---:|---|
|28 openings, 224 captures per model, compact|0.679|29,824|Generate arrays, normalize both sites, analyze and print 5,429 bytes|
|Same, technical|0.729|29,824|13,653 bytes|
|396-sighting sealed v1 pair, technical|1.774|38,228|Child interpreter startup through validation, analysis, formatting and reseal. Excludes fixture build, Restic and privileged parent.|

Both example reports reproduced byte for byte. The application bounds the analysis period and output, keeps the verified timelines in memory, processes one date at a time and retains summary cells for matched dates. The original 256 MiB address-space cap is fail-closed. No guarantee that all histories at every hard limit will fit. Review [resource and cancellation safeguards](operator.md) before any target activity.
