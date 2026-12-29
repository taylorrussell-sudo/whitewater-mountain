# WW-05A.2 · four local credential-binding failures

**Ready for independent review of the [preflight-only block](option-b.md#decision-before-a-run).** The owner reported a local failure before any recovery. The old parser and reader can reject the documented installation. The actual private syntax and exact failing filesystem checks are unknown. No production change is indicated.

## What the owner result establishes

The [previous reader](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/d907a6023dc8fb6c4ffa121d584e53a9f21defd8/research/ww-05a-forecast-verification-pilot/option_b.py#L191-L229) accumulated independent errors. The absence of a script or receipt error on that run matters. Keep [the WW-05A.1 historical and current checks](compatibility.md) intact and rerun them every time.

| Old code | Exact branch taken | Compatibility finding |
|---|---|---|
| `missing_operator` | Zero recognized literal upgrader paths from three fixed assignment names or a specific Python invocation. | “Operator” meant the program binding. This result says nothing about whether the account or executable exists. A directory variable in the invocation reproduces it. |
| `missing_repository` | Zero literal repository **file** candidates. | The old parser ignored a direct `RESTIC_REPOSITORY` assignment completely. A repository ID is a separate value. |
| `access_password` | Exactly one recognized path. The protected read raised a policy or OS error. | The old reader required a root-owned chain and a root-owned single-link 0600 file. An operator-owned 0700 home fails at the home itself. |
| `access_rclone` | Exactly one recognized config path. Same root-only read failure. | Even a safe 0755 operator configuration directory cannot satisfy the root ownership rule. This code does not identify an individual mode, link, missing file or bad token. |

A fixture with all four conditions returns the exact old line using the Git blob at the reviewed HEAD. The same fixture passes the new preflight with both the original job and independently evidenced WD-07-style evolution. This is a sufficient reproduction. Other private layouts could yield the same codes.

## Installed contract and correction

The [pinned utility](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/1724982bb75d56945974917da0bad5a0eb4ce558/deploy/pi/upgrade.py#L144-L255) walks directories by descriptor, bounds credential reads to 1 MiB, allows operator-owned password and Rclone inputs, requires root ownership for a locator file, supports a direct locator and stages private copies for client use. [GitRelease](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/1724982bb75d56945974917da0bad5a0eb4ce558/deploy/pi/upgrade.py#L381-L389) uses the trusted checkout owner. [context_file and dispatch](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/1724982bb75d56945974917da0bad5a0eb4ce558/deploy/pi/upgrade.py#L1112-L1157) prefer explicit options and can fall back to the environment. The private wrapper is outside this pinned source.

[The research helper](option_b.py) applies that distinction only inside the credential check. Generic `protected()`, the independent deployment binding, lock and timer checks, runtime trees, historical activation, latest verified receipt, archive identity and manifest checks are unchanged.

1. Require the installed wrapper fingerprint from the protected activation journal and independently bind the current System job before following any script-derived path. Treat script bytes as data. Recognize literal assignment lines, supported options, a simple reference to a unique static assignment in the same file, and fixed upgrader/template suffixes under a literal directory. No shell invocation, sourcing, expression evaluation, inherited client environment, guessed home, directory search or user path parameter. Conflicting recognized candidates stop the check, even when the upgrader might use option precedence.
2. Require exact `upgrade.py` bytes. For the documented installation, require a protected directory beneath the system configuration root, a sibling `utility-commit` with the exact full pin, and a private sibling `release-template` with the [approved placeholder vocabulary](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/1724982bb75d56945974917da0bad5a0eb4ce558/deploy/pi/upgrade.py#L344-L355). Check its binding if explicit. This checks template structure, without asserting a private template digest. The earlier direct pinned utility profile with protected root inputs still works.
3. For operator inputs, require the verified wrapper's `--repo` directory to belong to the regular sudo caller and primary group under the caller's registered home. This uses filesystem metadata only. The research bare repository supplies code, never operator identity. Reject root, service and out-of-range callers. No UID is inferred from a credential. A missing checkout binding cannot grant operator file access.
4. Require trusted root ancestors, operator-owned 0700 home, operator-owned descendants without special bits or group/other write, and password/config files under the configuration subtree. Walk with held directory descriptors and no symlink following. Check owner, group, type, one link, 0400 or 0600 and length 1–1,048,576. Compare the opened inode and recheck the chain, change times and read length. Reject aliases. Stage only the selected direct Drive section from operator data, with a token object and allowlisted settings. Unsupported backends, extra options in that section, duplicate sections and password-wrapped configurations fail closed. The preflight reads in memory only.
5. Accept exactly one direct literal Rclone remote and subpath from the authenticated sources **or** the existing protected locator file. Refuse other backends, inline options, parent traversal and conflicting bindings. A locator tells the client where to look. Independent identity remains the full repository ID in the protected finalized application proof. Only a separately approved recovery could stage private 0600 copies, use the existing repository-file invocation and require the exact `cat config` ID before snapshot selection. The preflight never executes a client or validates authentication.

The parser recognizes a narrow static subset. It cannot establish shell control flow, prove that a literal wins over dynamic overrides or recover values from external files. Before a future recovery, require local confirmation that the recognized bindings are operative and the selected Drive configuration is appropriate. A preflight pass does not grant that authority.

## Reading a refusal

The **same local preflight** is the one redacted diagnostic. On a binding refusal it appends a bounded description for every role to one WW05A error line. Earlier trust failures and unsafe scheduling can stop it before reading credentials. No separate inspection command is needed. Share only the fixed WW05A output.

| Classification | Interpretation |
|---|---|
| `utility checkout template repository locator password rclone` | In order, upgrader, operator checkout, template, repository file, direct locator, password file and client configuration. An absent file binding is expected with a direct locator. |
| `absent`, `wrapper`, `job`, `job+wrapper` | No recognized occurrence, or which authenticated source supplied the match. Optional `wrapper_source` and `job_source` flag an apparent source directive. Those files are never followed. |
| `literal reference directory mixed` | Static spelling, reference, fixed sibling path or multiple forms. Distinct values still fail. |
| `computed expansion path_join indirect unsupported ambiguous` | Unresolved syntax or conflicting assignments. No contents or variable names are printed. |
| `ok unchecked operator protected` | Passed local check, skipped because a prerequisite failed, operator context or root context. |
| `caller owner outside_home outside_config directory file_type file_mode substitution permissions unavailable` | Identity, ancestry, file safety, changed input, root protection or lookup failure. Stop for private review. |
| `operator_pin installation commit template_mode template` | Exact upgrader, location, commit marker or template check failed. |
| `backend format duplicate_remote drive_profile drive_options drive_token` | Unsupported locator or client configuration. Never paste a config or token. |

The private invocation syntax, actual account and checkout binding, sibling files, client layout, current receipt and quiet window remain local questions. An unsupported shape is a reason to stop. Do not alter the installed system to pass this diagnostic.

## Pins and evidence

| Public item | Identity |
|---|---|
| Starting review | `d907a6023dc8fb6c4ffa121d584e53a9f21defd8` |
| [Implementation](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/3442162675a0743f6d22d949ddee74a6629ef8e2) | `3442162675a0743f6d22d949ddee74a6629ef8e2` |
| [Packer](bundle.py) SHA-256 | `f512a1ff06e4ba200a8377ecd3057d33c98a4c693e5ab6acb43ba16a7d008e19` |
| Envelope SHA-256 · 185,169 bytes | `c052455a661f1fcf63123ba18a4aff45a0a0f304638df9505f3f9914264b4b1f` |
| Installed upgrader source SHA-256 | `ccc2478ab948257b04c46f5eee4fc650b670f1029ee6305cf98d8beccc2a33af` |

Rebuilt the canonical JSON independently from the helper and a separate explicit 15-module inventory using Git blobs. Compared bytes, SHA-256, both envelope checks in the block, packer digest and ancestry through the [three production pins](option-b-review.md#installed-contracts). No private input contributes to these hashes.

**139 passed, 3 skipped** on Debian 13.7 x86-64, Python 3.13.5, Git 2.47.3. From the project root, with synthetic inputs only, the verification commands were

```bash
D=research/ww-05a-forecast-verification-pilot
WW05A_NAMESPACE=1 RESTIC_PATH=/nonexistent /usr/bin/python3 -ISB "$D/test_option_b.py" -v
/usr/bin/python3 -ISB "$D/test_block.py" -v
/usr/bin/python3 -ISB "$D/test_pilot.py"
/usr/bin/python3 -ISB "$D/test_owner.py"
/usr/bin/python3 -B -m unittest analysis.test_verify_nelson analysis.test_mountain_research analysis.test_winter analysis.test_snowfall_attribution
```

- [41 passed, 3 skipped](test_option_b.py). Includes exact old failure, unmodified and evolved jobs, mismatched evidence, ownership and substitutions, aliases and special files, multiple assignments, invalid locators, unsafe Drive options, failed backup state, no client or scratch in preflight, canary redaction, disposable staging and user-namespace isolation. Restic intentionally disabled. Skipped `test_encrypted`, `test_encrypted_wd07` and `test_older`.
- [8 passed](test_block.py). Extracted the published block, removed sudo, restricted transport to local files and substituted a disposable local source for the update case. Verified cache reuse, preservation of existing refs, refusal before privilege, source equality and both digest boundaries.
- 34 diagnostic, 20 owner and 36 verification regressions passed. The diagnostic and owner examples reproduced byte for byte. No changes to forecast analysis.

Filesystem fixtures use simulated protected ownership and accounts. A local user namespace exercises isolation. No actual sudo transition, Pi or ARM64 acceptance, household access, client authentication, encrypted recovery or production change. A real preflight result is still required.
