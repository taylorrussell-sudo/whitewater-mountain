# WW-05A.4 · the isolated analyst could not discover the public packages

**A reproducible import defect explains the owner's stop.** Under ordinary Linux permissions the executed code cannot discover its top-level packages once it drops to the analyst account. The original status discarded the exact reason. An earlier startup or platform failure is still possible. No household archive, private process status or traceback was available to this review.

**Next decision.** Review the [one detailed command](assessment.md#decision-before-a-run) for separate authorization. A synthetic probe now runs before any Restic request. The earlier [preflight-only link](option-b.md) remains local only.

## What completed on the reported run

The owner reported a WW-05A.3 preflight pass under independent WD-00 evidence, then `WW05A analysis` from a separately authorized `detail` invocation. At the [executed commit](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/65afc485190e6b1a4855b1e94a657e945b2a11b3/research/ww-05a-forecast-verification-pilot/option_b.py#L751-L880), that exact label occurs only in the nonzero child exit mapping. On this code path the following had already succeeded.

1. Local installation, credentials, evidence, schedule and exclusion checks ran again. The repository configuration ID matched. The exact receipt snapshot, category, metadata, layout and ownership checks passed.
2. The scoped two-file restore with verification returned successfully. File inventory, permissions, manifest bytes, rollback-format SQLite header, application ID, schema version in the header and full database SHA-256 matched the trusted evidence.
3. Temporary client cleanup and lock release completed. Public code and the private analysis copies were staged. The interpreter process launched and returned a nonzero status. The outer scratch cleanup did not report a failure. This last point is an inference from the error path, without independent inspection of residual files.

The header and digest checks alone cannot establish the full schema, integrity check, UUID and watermark validation, record decoding, matched history or forecast results. Those require the analyst. The reported line does not establish even one completed forecast comparison.

## Why the old synthetic pass missed it

The [old boot and staging code](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/65afc485190e6b1a4855b1e94a657e945b2a11b3/research/ww-05a-forecast-verification-pilot/option_b.py#L810-L859) put public packages directly under the root-owned 0711 jail. The interpreter could traverse to the named research directory. [diagnose.py](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/65afc485190e6b1a4855b1e94a657e945b2a11b3/research/ww-05a-forecast-verification-pilot/diagnose.py#L12-L16) then put the jail root on the module search path. CPython's file finder enumerates that directory to discover `mountain_service` and `poc`. Execute permission permits traversal by known name. Directory enumeration requires read permission.

The old namespace test mapped the analyst to the owner and explicitly listed the jail root. The new regression stages the old pinned files, then applies search-only access for the mapped UID while the child runs. With capabilities cleared, it asserts that the root cannot be listed.

| Synthetic 396-capture control | Observed result |
|---|---|
| WW-05A.3 with owner access | Expanded report returned |
| WW-05A.3 with analyst-equivalent access | Child exit 1, missing `mountain_service`, parent `WW05A analysis` |
| WW-05A.4 with analyst-equivalent access | Probe and expanded report passed, both model counts 198 |

The correction puts the public packages under a separate listable, read-only-for-the-analyst 0755 directory. Jail and study parents remain 0711. The outer root stays private. The pair remains analyst-owned 0700/0600. No host package path, privilege, group, capability or credential is added. The helper through `recover()` matches the executed Git blob byte for byte, including the historical and current deployment checks and the corrected Rclone policy.

## What the former status covered

For a completed child process **every nonzero return code except 3, 4, 5, 6, 8 and 9** collapsed to `analysis`. Those six codes mapped respectively to handoff, integrity, history, limits, insufficient matches and privilege drop.

- Exit 1 could indicate an uncaught boot error, imports, time zone loading, a syscall exception during isolation or dropping privileges, an error outside the CLI handler or interpreter startup. Explicit failed privilege assertions instead exited 9.
- Exit 2 included invalid invocation or malformed digest input. Exit 7 included any unexpected exception in the calculation stage of [run](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/65afc485190e6b1a4855b1e94a657e945b2a11b3/research/ww-05a-forecast-verification-pilot/diagnose.py#L92-L183) and general exceptions in the CLI, including limits setup, JSON encoding, terminal import, rendering and printing.
- Other positive exits, including interpreter shutdown errors, and negative subprocess return codes from signals shared the same label. A kill signal alone cannot establish an out-of-memory event. A launch exception, parent timeout, zero exit with unexpected stderr or size, and parent decoding errors followed different paths.

## Failure key

Only fixed phase and reason tokens are accepted by [the parent](option_b.py). An unrecognized or oversized error response is discarded. No child stderr, exception text, traceback, input values or file names are relayed. A `selftest_` prefix means the local synthetic child stopped before repository access. An `analysis_` prefix means the real detached analysis child was reached. The normal success path emits only the bounded terminal report after cleanup.

| Phase or example | Meaning |
|---|---|
| `interpreter_start`, `interpreter_or_unreported_exit` | Process creation failed, or no recognized structured exit arrived. The latter cannot locate a fatal interpreter failure. |
| `runtime_import`, `timezone`, `isolation`, `privilege`, `module_import`, `terminal_import` | Standard library, time zone, chroot, identity/capabilities or public module loading |
| `arguments`, `limits`, `fixture`, `fixture_check`, `handoff` | Invocation, resource setup, synthetic inputs or trusted evidence pipe |
| `detached`, `manifest`, `verify`, `database`, `reseal` | Private input access, receipt, backup verification, read-only schema and watermarks or final identity recheck |
| `inventory`, `decode`, `eligibility` | Row ordering and gap accounting, bounded revision reconstruction or matched history requirement |
| `ordering`, `ifs_history`, `hrdps_history`, `calendar`, `grid` | Retrieval ordering, coverage, dates or decision grid |
| `overnight`, `day24`, `revisions`, `nelson`, `hourly` | Complete window, revision or candidate-pair calculations |
| `serialize`, `format_…`, `expanded_fields`, `expanded_tiers`, `expanded_hourly`, `output` | Finite JSON, named terminal section, extra detail or child output |
| `parent_timeout`, `signal_…`, `invalid_status`, `unexpected_stderr`, `output_invalid` | Parent deadline, classified signal, invalid error protocol or invalid output |

For example, `WW05A selftest_module_import_module_missing` stops before a cloud read. `WW05A analysis_decode_value` identifies rejected revision decoding or validation. `WW05A analysis_eligibility_insufficient_matches` means inadequate paired coverage. Other reasons include permission, missing file, SQLite, arithmetic, key, index, type, encoding, memory, CPU and wall deadlines. See the exact `PHASES` and `REASONS` allowlists. A refusal is evidence to review, never an instruction to rerun automatically.

Only a narrow formatting failure in the three extra expanded sections can return a partial result. The helper first verifies and reseals the inputs, checks matched populations, serializes finite aggregates and renders the complete summary. On a key, index, type, value or arithmetic exception in an optional formatter, exit 12 retains that summary under an explicit incomplete warning. No fallback for the probe, input, calculation, resource, output-validation or cleanup failures. All other analyst errors withhold results.

## One operation and its limits

The Git update runs unprivileged. The reviewed `detail` entry point rechecks all local gates. Under the same 180-second acquisition deadline, it starts a separate child with the real isolated bootstrap, public tree, empty private study directory and empty input pipe. Six fabricated sightings in in-memory SQLite exercise the v1 schema, compression, decoding, comparisons, decimal sums, dates, JSON and both report formats. Only the fixed pass marker is accepted internally. The probe has an 8/9-second CPU limit, 10-second alarm, 15-second parent timeout and 256 MiB address-space cap. Its tracked scratch is cleaned before any client is constructed. It cannot test the actual encrypted repository, on-disk pair, data volume or specific historical records.

On success the existing scoped selection runs once. The actual analyst gets a fresh jail with the verified copies and digest/UUID pipe after temporary client cleanup and lock release. Its existing 75/80 CPU seconds, 120-second alarm, 130-second parent timeout, 256 MiB address space and 16 KiB terminal limit remain. The Linux page size and SQLite page size have different purposes. A 16 KiB kernel page does not change the required 4096-byte v1 database page or warrant relaxing its check. ARM64 libraries, real UID transition, memory pressure, clock and the actual host remain untested.

## Public pins and synthetic evidence

| Artifact | Pin |
|---|---|
| Starting review | `0483a876538fc6b772b2aa36ff86b8f91213a26e` |
| [Implementation](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/25726fd6c92ba91023d6ab94916d989373de0d1d) | `25726fd6c92ba91023d6ab94916d989373de0d1d` |
| Packer SHA-256 | `426199d8e142293ef169a1de71182792d4f895019a796b70d92ce3dd5848f9ee` |
| Execution envelope SHA-256 · 195,009 bytes | `4800f73955e188416e7872ec8fa69648e9a2256b0dfa96ad2360719a4eb201d8` |

An independent inventory of the helper and 15 module blobs reproduced the canonical JSON and both public digest gates. The block checks ancestry through the executed implementation, review and three production pins.

**154 passed, 3 skipped** on Debian 13.7 x86-64 with 4096-byte kernel pages, Python 3.13.5, SQLite 3.46.1 and system Git 2.47.3. From the repository root the synthetic checks were

```bash
D=research/ww-05a-forecast-verification-pilot
WW05A_NAMESPACE=1 RESTIC_PATH=/nonexistent /usr/bin/python3 -ISB "$D/test_option_b.py" -v
/usr/bin/python3 -ISB "$D/test_block.py" -v
/usr/bin/python3 -ISB "$D/test_owner.py"
/usr/bin/python3 -ISB "$D/test_pilot.py"
/usr/bin/python3 -B -m unittest analysis.test_verify_nelson analysis.test_mountain_research analysis.test_winter analysis.test_snowfall_attribution
```

- [54 passed, 3 skipped](test_option_b.py). The probe and detailed transaction used an already fabricated pair in place of recovery. Real non-root user namespace and chroot, simulated owner transitions, protected evidence and schedule. Tests include cause-specific failures, interruption, refusal before client creation, canary redaction and cleanup. Restic disabled. Skipped `test_encrypted`, `test_encrypted_wd07` and `test_older`.
- [10 block tests](test_block.py) exercised the exact Markdown pipeline without sudo and with only local Git transport. Synthetic statuses injected after the public hash gates exercised the pinned decoder and exit mapping. Neither sudo nor a real client ran.
- 20 owner, 34 pilot and 36 offline verification regressions passed. Both owner and diagnostic examples matched byte for byte. Sparse histories with irregular and fractional retrievals, mixed integers/floats, zero snow, unavailable variables, empty lead comparisons and short date spans rendered. Missing snow and incomplete bins withheld results where complete paired windows were absent. Corruption and calculation faults returned no summary. Formatting faults returned the same independently rendered summary with the warning.

During development, removing one hour from a shared synthetic time list twice generated a malformed record. The decoder rejected it. Independent axes now exercise the intended valid hole. Test-only shell quoting was also corrected before the final block run. These were fixture issues. No production access, live recovery, provider call, merge or deployment.
