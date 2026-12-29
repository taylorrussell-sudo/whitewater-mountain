# WW-05A · What can Whitewater’s forecast history tell us?

## WW-05A.3 · local preflight only

The previous preflight rejected the root-owned Rclone configuration under protected operator directories. The corrected reader requires the verified primary group and mode 0600. [Diagnosis and test evidence](credential-compatibility.md) · [proposed single operator block](option-b.md#decision-before-a-run) · [trust boundaries](option-b-review.md). **Review this version before use.** The same synthetic layout reproduces the entire old result and passes the revised check. The current private installation remains unqualified.

The updated block refreshes the independent bare Git objects as needed, verifies the public code, checks protected local evidence and stops. It has no recovery switch. Recovery and historical analysis would require separate authorization. [Previous System configuration finding](compatibility.md) · [synthetic report](OPTION-B-EXAMPLE.md) · [original Option B handoff](option-b-handoff.md). No real archive or observations have been analyzed.

The owner reported 198 sightings per model on December 28 at 08:29 Pacific, up three each from the prior evening. A changed fingerprint and HRDPS moving from 40/48 to 43/48 are consistent with refreshed guidance. Only same-hour comparisons and actual null locations can distinguish changes in weather from changes in coverage.

**Smallest observation pilot after the run.** Use the printed first fixed 48 UTC hours and check for one *already authorized* qualified ECCC Climate Hourly Nelson CS edition covering those hours. The forecast-pair counts describe available inputs. [Station identity, flags, cutoffs and Calendar exchange](verification.md#nelson-temperature-first-pilot) still apply. No suitable observation edition has been demonstrated. Preserve nelson-study/1 and leave official Nelson forecasts with Calendar. Whitewater 15:30 clearing and the separate reported ~05:00 ruler change do not establish the reporting window. Summit 1950 m is 320 m above the Lodge target. [Matched board evidence](observations.md) remains unavailable.

## Original WW-05A decision

**Research decision · 28 December 2026** — Keep the installed v1 archive. Review one private, receipt-bound diagnostic on an existing detached recovery pair. Look for an overlapping Nelson CS observation edition next. Defer snow correction, model ranking, weighting, expanded capture and monthly commissioning.

| Owner question | Evidence today | What would change the answer |
|---|---|---|
| Are the models operating? | The supplied check supports successful retrieval of both products and a responsive writer. Model execution at the centres, continuity, content freshness and delivery to a screen are separate questions. | Measure interarrival and decision coverage, lag, nulls and same-hour changes. Investigate unexplained silence or frozen overlap. |
| Are they changing appropriately? | Unknown. New axes can change every hash. Quiet weather or repeated retrieval of one run can leave overlapping values unchanged. | Inspect revision histories and timing by field. A change improves a forecast only if error falls against qualified observations. |
| Which is better here? | No prospective winner established. IFS covers more distant targets. HRDPS offers finer terrain sampling, with possible band displacement and elevation error. | Compare on identical held-out sites, cutoffs, intervals and weather blocks. Give availability its own scorecard. |
| Can we trust snowfall and identify powder? | Use complete amounts as scenarios. A joint 15 cm signal or a split is measurable now. Neither is a verified hit rate, snow quality assessment or safety advice. | Match an authorized board series. Compare misses and false alarms, including marginal phase and rare heavy events. |
| Change the ratio? | Both delivered products nominally use 7:1. Variable density is plausible. Local gain and the direction of bias remain unknown. | Measure fresh depth and its water together. Test held-out incremental value after separating water and phase errors. |
| Can prior performance inform confidence? | Eventually. Start with coverage and disagreement. Observation-free revision histories can describe instability. | Require out-of-time validation, adequate independent events and continuing calibration checks. |

### Scope of evidence

The owner’s **December 27** description reports v0.6.0, active collector and ready v1 with current heartbeat. Since December 4, about 24 days, 195 captures apiece, recent coverage, no reported gaps or drops since writer startup, 2.14 MiB / 512 MiB. Roughly 8.1 sightings per model per elapsed day is plausible at three hours. It cannot rule out missing schedules or manual repeats. The latest successful retrievals were about 137 minutes old, HRDPS 40/48 and IFS 170/170 numeric at both points. The exact fields, masks, causes and history have not been independently measured.

The separate GFS status accounts for all 72 hours (22 with crossings and 50 without, zero missing). Absence of a detected crossing cannot establish surface phase. Nelson was current, Lodge about 116 minutes old, Summit about 176, official report about 17 hours old. These clocks and unqualified sensor alignment do not yield a measured inversion or matched board interval. No GFS or station history can be inferred from v1. **No owner database or observation edition was supplied. All new numerical runs here are synthetic.**

### Reading and reproduction

1. [Archive anatomy, continuity, HRDPS and revision analysis](archive.md) · [Recovery and v2 decision](recovery.md)
2. [Proposed private procedure, output dictionary and error codes](procedure.md) · [Diagnostic](diagnose.py) · [Analysis](study.py)
3. [Source qualification matrix](observations.md) · [Snow physics and provider processing](ratio.md)
4. [Verification design, Nelson exchange and Whitewater pilot](verification.md) · [Scoring functions](pilot.py) · [Confidence gates and proposed UI fields](confidence.md)
5. [Synthetic report](EXAMPLE.md) · [Generator](synthetic.py) · [Tests](test_pilot.py) · [Dated handoff](handoff.md)

Run from this reviewed repository root as a non-root user with Python 3.10+, SQLite, local IANA zone data and the installed writer commit already in the local Git object store. Use a clean, offline, disposable development environment. The constructor and tests create only synthetic temporary files. No installation, secret, service or data download is required.

```bash
d=research/ww-05a-forecast-verification-pilot
python3 -ISB "$d/test_pilot.py"
python3 -ISB "$d/test_owner.py"
python3 -ISB "$d/test_owner.py" --example | diff -u "$d/OWNER-EXAMPLE.md" -
python3 -ISB "$d/synthetic.py" | diff -u "$d/EXAMPLE.md" -
```

The owner tests exercise the published Bash block against the **committed HEAD** in a disposable synthetic home using /usr/bin/python3 and /usr/bin/git. Use a normal non-root Linux login with full local history. The earlier generated example intentionally shows one storm with IFS alone at earlier cutoffs, a large split later, and synthetic temperature errors on the same pairs. Its generator defines the weather and errors. Do not use these numbers as priors. Separate ranking, verification and collection approvals remain with the owner.

### Evidence trail

Verified main and accepted application [d114cfc](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/d114cfc567e660edf4edf35c2a7982280dad5a2c). Independent [writer v1](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/6f99edd726585a3a8de4254bbc2ab0b97497cb21) and [installed release operator](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/1724982bb75d56945974917da0bad5a0eb4ce558). Versions are owner evidence, code was inspected separately. The operator pin concerns release and configuration recovery. Its presence does not prove a particular populated forecast restore.

Fetched WW-01 at [4d4952699ac187d15762af626ab6fa6a48adcadb](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/4d4952699ac187d15762af626ab6fa6a48adcadb/research/ww-01-comprehensive-audit). Reviewed verification.md, models.md, snow.md, pipeline.md, references.md, replay.py and evidence.md. Retained exact support, decimal thresholds, uncertain initialization and independent writer testing. Extended its smoke replay with a manifest gate, lag screen, per-field overlaps and fixed civil targets. Its tests and prior historical studies are separate evidence. No dependency on a UI branch.

Prior work used throughout includes [initial design](../forecast-intelligence-phase-1/archive.md), [Nelson protocol](../forecast-intelligence-followup/verification.md), [private analysis](../../analysis/README.md), [retrospective limitations](../forecast-verification/README.md), [mountain verification](../mountain-verification/snowfall.md), [attribution](../snowfall-attribution/verification.md), [atmosphere](../atmosphere/method.md), [regional snowpack](../regional-snowpack-forecast-intelligence/snowpack.md) and [archive qualification](../forecast-archive-expansion/production-qualification.md). External evidence reviewed December 28 UTC through public documentation, indexed research and source code. No weather data requests, contact, private input, backup action or instrumentation.
