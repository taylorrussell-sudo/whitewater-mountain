# WW-05A · selective recovery completion report

**2026-12-28T17:04:24-07:00 · America/Vancouver.** [Draft PR #42](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/42) · taylorrussell-sudo/whitewater-mountain · `codex/ww-05a-forecast-verification-pilot` · base and accepted v0.6.0 `d114cfc567e660edf4edf35c2a7982280dad5a2c`. Continued reviewed `fa1eba6818df18852c1301ed7b7fa384307e37c8`. Implementation `d063ef0be5c81b49ac3f4e0e27bf8a6407cb373b`. Procedure and example `bad02c272f061116a0251022f4588c6e514b9246`. The handoff commit follows. Verify the final draft head externally. Research proposal only. Leave unmerged and undeployed.

## Result

A **conditional yes** for a one-time forecast assessment. [The operator block](option-b.md) can reduce protected evidence to a manifest digest and activation UUID locally, restore only the two receipt paths, check the source metadata before and after restore, run the bounded analyst in isolation and release only an aggregate report after cleanup. No permanent component. [Review notes](option-b-review.md) describe the exact contracts, digest construction and residual risks. Scope is this research directory and the repository handoff pointer. Production, backup code, services, settings, credentials, Calendar and the separate UI task are untouched.

The [synthetic report](OPTION-B-EXAMPLE.md) illustrates 396 fabricated captures. A second test bound the receipt to a 390-capture snapshot even though the newer one was in the same repository. The reporting cutoff followed that receipt. These results establish software behavior only. No real archive contents, receipt, recovery ID or observation edition were supplied.

## Reproduction and evidence

Debian 13.7 Linux x86-64, unprivileged UID 1000, /usr/bin/python3 3.13.5, Git 2.47.3. Debian Restic 0.18.0 linux/amd64, extracted in disposable scratch from a package verified against the signed distribution index. All encrypted fixtures used fresh **local** repositories, synthetic passwords, synthetic v1 databases and unrelated sentinel content. No Pi, Google Drive, real System repository, provider or production connections. The commands below are **development tests**, never steps in the owner run. Use an ordinary isolated Linux development account with local Restic, Git history, permission to use local test sockets and permission to create a user namespace. No sudo.

```bash
D=research/ww-05a-forecast-verification-pilot
export RESTIC_PATH="$(command -v restic)"
test -x "$RESTIC_PATH"
export WW05A_NAMESPACE=1
/usr/bin/python3 -ISB "$D/test_option_b.py" -v
/usr/bin/python3 -ISB "$D/test_block.py"
/usr/bin/python3 -ISB "$D/test_option_b.py" --example | diff -u "$D/OPTION-B-EXAMPLE.md" -
/usr/bin/python3 -ISB "$D/test_pilot.py"
/usr/bin/python3 -ISB "$D/test_owner.py"
/usr/bin/python3 -ISB "$D/test_owner.py" --example | diff -u "$D/OWNER-EXAMPLE.md" -
/usr/bin/python3 -ISB "$D/synthetic.py" | diff -u "$D/EXAMPLE.md" -
/usr/bin/python3 -B -m unittest analysis.test_verify_nelson analysis.test_mountain_research analysis.test_winter analysis.test_snowfall_attribution
/usr/bin/python3 -B -m unittest mountain_service.tests.test_forecast_archive mountain_service.tests.test_archive_system deploy.pi.tests.test_archive_adapter deploy.pi.tests.test_upgrade
git diff --check fa1eba6818df18852c1301ed7b7fa384307e37c8
```

The test host supplied RESTIC_PATH directly to the extracted executable. The example was generated with the shown example command and copied byte-for-byte. Both previous examples matched. No rerun of an example counts as an additional test.

| Suite | Evidence |
|---|---|
| [Option B](test_option_b.py) | 17 passed. Real encrypted init, backup of disposable data only, exact selection of both current and older snapshots, scoped directory metadata, verified restore, new private copy, actual chroot analysis, redaction, byte-identical repository file inventory after client exit, unchanged protected fixtures and unrelated sentinel. Detail mode separately exercised on detached synthetic input. |
| [Published block](test_block.py) | 3 passed. Strip sudo in the test only. All three modes hit the unexpected identity gate. Changed packer and changed envelope both refused. |
| [Diagnostic](test_pilot.py) and [owner](test_owner.py) | 34 and 20 passed. Includes v1, repeated retrievals, shifted axes, partial and interior nulls, receipt/corruption, as-of selection, matched periods, clocks, missingness and synthetic scoring. |
| Previous verification research | 36 passed. |
| Archive, System, adapter and upgrader | 65 run, 64 passed. Root-only cross-UID archive drill skipped. These suites use local fixtures and simulated installations. |
| **Total** | **174 passed, one skipped**. No physical Pi acceptance. |

Negative tests include missing evidence, retained receipt on failed or active backup, bad operator or installed pin, permissions, identity, category, paths, partial or corrupt restore, sidecars, symlinks, substitution, bad size, busy locks, pending upgrade, timer margin, missing disk space, timeouts and interruption. Fault injection covers metadata ambiguities, interrupted or malformed restores, client failure and schedule decisions. The backend success paths run real Restic. No actual remote outage, secret rotation or forced power loss was tested.

The initial restricted environment denied local sockets and user namespace setup. The first archive regression attempt had four failures and three errors. The rerun with disposable local sockets enabled passed apart from the root-only skip. The fixture harness initially assumed a root-owned symlink and a repository-root working directory. It now maps fixture ownership and reads Git trees with full paths. No production bypass or test mode is present in the helper.

## Limitations and next decision

- The synthetic host supplied fake status, activation and finalization files, account lookup, platform checks, private paths and credential context. In the mapped-current-user namespace the analyst was already non-root. Tests adapted the group and ID switch to the single available identity, retained real chroot, capability clearing and analysis, and checked the isolated filesystem and clean environment. The production UID/GID drop, sudo, ARM64 packages, actual service timer, Rclone authentication/config refresh, resource consumption and remote timing remain unverified.
- The root helper and its two public hashes require independent review. The missing local fact is the protected operator and credential binding profile. Approve **preflight only** first if unresolved. It requires local protected reads and brief existing locks. No manual private values are needed. On a binding failure review the named role locally, with no secret or script disclosure. An incompatible context stops the procedure.
- Separately approve one normal-lock repository read, the exact receipt-derived selection, private scratch, isolated handoff and bounded cleanup before choosing run or detail. No automatic recovery retry, passwordless sudo, infrastructure PR, backup change or installation. Follow [residue-only handling](option-b.md#residue-only) on an uncertain exit. Rollback is to withhold or revert this research delta to the reviewed head. No operational rollback or changes to retention are involved.
- Use the returned fixed 48-hour forecast interval to check already authorized Nelson CS history. No temperature ranking, snow correction, powder skill or calibration follows from forecast agreement. A timed, site-qualified fresh snow record remains missing. Keep v1 and the existing conversion. Leave v2 deferred and preserve all recovery gates.
