# WW-08A completion and next implementation handoff

2026-12-29T08:55:45-07:00 · America/Vancouver · 29 December 2026

Repository taylorrussell-sudo/whitewater-mountain · branch research/ww-08a-season-calibration · base 481401899a6d2604eb058b3e0f75baf20e6358a5. The containing commit identifies the research revision. No PR, merge, release, Pages publication or deployment. Research-only scope places this report here instead of changing the shared handoff pointer. Owner reports v0.7.0 active pending acceptance and finalization. No external system status verified.

[Report and ranked plan](README.md), [qualification](sources.md), [measurement](rulers.md), [protocol](method.md), [results and retrieval failures](evidence.md), sample.py, control.py, shadow.py and test_shadow.py are the complete change. Python 3.12 Linux. Six new tests pass and all 53 top-level analysis tests pass with python -B -m unittest analysis/test_*.py from root. The discovery form with -s analysis -t . rejected the namespace directory, so used explicit paths. No dashboard regression run. Public forecast calculations only, no verified Whitewater snowfall errors. No change to archive, credentials, automation or backups. Rollback by leaving the branch unused.

## Next task · offline board ledger and interval eligibility audit

Build a standalone, local-only, manual-entry prototype against synthetic fixtures. No dashboard, network, camera integration, archive reader or write path to existing stores. Keep the schema for observations independent. The goal is usable measured intervals before the next storms.

1. Implement the [form and permissions gates](rulers.md), including distinct site and method editions, timestamps with offset and original zone, before/after reset evidence, explicit dry, trace, missed and rejected states, uncertainty, provenance and superseding corrections. No automatic clear, no default zero. Blind readings to guidance.
2. Produce an offline eligibility table for full 16–09, 09–09 and exact future remainders. Include the reason for every exclusion, counts by board and clock, and interval-threshold ambiguity. Forbid mismatched sites, inferred fresh depth, overlapping segment sums and look-ahead in synthetic joins. Preserve raw forecasts separately. Include fixed December and prior-winter clock conversions.
3. Demonstrate missed, repeated and uncertain clears, ambiguous scale, stale views, wind, clock drift, changing board identity, revised observations, gaps and missing forecasts. Round-trip a synthetic export and deletion/restore exercise in isolated scratch. Require explicit approval before real data, communications, persistence or any production work.
4. If qualified historical plot logs arrive first, apply the same eligibility checks to an approved offline import and match only plot-specific runs. Otherwise start with approved prospective paired reads. Weather source rights, loss criteria, physical board access, storage security and recovery remain owner decisions. No camera analysis or city verification.
