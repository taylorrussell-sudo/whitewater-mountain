# WW-05A · one selective System recovery

**Proposal for independent review. No Pi or household recovery has been run.** Yes, the existing archive and System evidence can support a useful historical assessment without a permanent component, provided the private bindings and recovery gates pass. Use the procedure here for Option B. It supersedes manual entry of digest and UUID for this path only. The [detached-only launcher](operator.md) remains available under its original contract.

[Expected terminal output, synthetic](OPTION-B-EXAMPLE.md) · [Implementation](option_b.py) · [Safety and reviewed contracts](option-b-review.md) · [WW-05A.1 findings and tests](compatibility.md)

## Decision before a run

The private launcher, credential locations, service state and protected evidence are absent from Git. **WW-05A.1 checks the activation fingerprint separately from the current WD-00 enrollment and System recovery proof.** Only the local host can establish the effective guard, current script binding, credentials profile and latest verified receipt. This block defaults to a local read-only preflight for that question. It checks local evidence, permissions, installation, locks, space and timer, then exits before Restic, network or scratch. It reads the protected inputs privately. It creates no recovery or receipt. It takes the existing nonblocking locks briefly. Normal sudo authentication and host auditing still apply.

1. First approve the exact public pins, privileged code, supported script layout and local preflight. Use a trusted private Bash terminal as the regular operator inside an existing **independent local Git repository** with the implementation object, module blobs and required ancestry. A bare repository works. No branch switch, working-tree copy or network fetch is needed in the block. If the objects are absent, stop and arrange a separately reviewed transfer of public Git objects. Do not run from the production application or backup directories. Require trusted OS packages, local filesystems, accurate host clock and timezone data, no session recording, no competing maintenance and no inherited backup environment. Independently compare the two **public** hashes below against the approved review copy.
2. Leave `mode=preflight` for the first authorized local check. After it passes and recovery is separately authorized, repeat the same block with `mode=run`. It repeats all gates under lock. Use `mode=detail` **instead of** run to include the extra analysis in the same recovery. No other edits, private inputs or privileged shell. The run requires explicit approval of one current verified receipt, repository reads and normal transient locks, private scratch and its bounded removal on success or failure, and the isolated handoff. A local pass grants none of these permissions.
3. Choose a quiet window clear of all scheduled work. Paste the block once for the authorized mode. Sudo may ask for normal authentication on the terminal. Do not pipe a password. Never replace the constants with values computed from an unreviewed checkout. The public implementation pin stays fixed across documentation-only commits.

```bash
(
  set -euo pipefail
  test "$EUID" -ne 0
  mode=preflight
  rev=ddcd980a1d282216d06a3e056cd2f1fabac6fc14
  export GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL= GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
  /usr/bin/git --no-replace-objects cat-file blob "$rev:research/ww-05a-forecast-verification-pilot/bundle.py" 2>/dev/null |
  /usr/bin/python3 -ISB -c '
import hashlib, sys
raw = sys.stdin.buffer.read(65537)
if hashlib.sha256(raw).hexdigest() != "6c0c9eab7f5faa76d8e12d6af23906ec924675c7a378335baae30231b45135f3":
    sys.exit("WW05A public packer pin refused")
exec(compile(raw, "<public packer>", "exec"))
' "$rev" |
  /usr/bin/sudo -- /usr/bin/python3 -ISB -c '
import hashlib, json, os, sys
os.chdir("/")
raw = sys.stdin.buffer.read(1048577)
if hashlib.sha256(raw).hexdigest() != "51bd8f5559e7a3ffd36d825cdc7ac5e681d8d82a1589ee02b7dc25ef3d2cd245":
    sys.exit("WW05A source pin refused")
pack = json.loads(raw)
ns = {"__name__": "ww05a"}
exec(compile(pack["helper"], "<reviewed option B>", "exec"), ns)
sys.exit(ns["main"](sys.argv[1], pack["files"]))
' "$mode"
)
```

## What to keep

Successful preflight prints **one** of these lines.

```text
WW05A local gates passed (activation_match). Repository and recovery untested.
WW05A local gates passed (wd00_evidenced_change). Repository and recovery untested.
```

The first means the System job still matches the activation hash. The second means a changed job matches the independently proven WD-00 site and current Mountain record. Both require all applicable local gates. Neither authorizes recovery. A failure prints a bounded WW05A code, sometimes several independent codes together. An untrusted job stops script-based credential resolution.

A completed run prints only the [bounded report](OPTION-B-EXAMPLE.md). Only the aggregate report or fixed WW05A status belongs in chat. Keep host output, authentication errors, scripts, receipt, paths, file metadata, logs and identifiers private. A sudo refusal means no authorized run. An unsuccessful pipeline or truncated report supplies no scientific result.

| Result | Response |
|---|---|
| Public packer or source pin refused, nonzero shell status | Stop. Resolve missing objects, history or approval locally. Never bypass the comparison. |
| 9 · `historical_fingerprint` | The activation configuration, its canonical record digest or ownership does not reconcile with the preserved Mountain installation. Stop. Never refresh the journal to make it match. |
| 9 · `current_script_binding`, `unsupported_guard`, `guard_mismatch`, `guard_program` | The current job or effective service does not match the supported protected binding. A successful backup alone cannot approve it. |
| 9 · `missing_deployment_evidence`, `missing_local_evidence_or_tool`, `missing_receipt` | Required evidence or local tool absent. Review that local record privately. No new backup or unguarded fallback. |
| 9 · `stale_deployment_proof`, `deployment_transaction`, `deployment_encoding`, `stale_guarded_receipt`, `current_configuration` | Site, recovery proof, completed job interval, transaction or latest Mountain receipt disagrees. Stop and reconcile existing records locally. |
| 9 · `local_binding_…` | Missing, ambiguous or inaccessible operator, repository locator, password file or Rclone config, unsupported backend or stage pattern. Share only this role code. Obtain local review of the installed binding form and ownership. No pasted settings, ad hoc environment, sourcing, chmod or fallback repository. |
| 9 · `installation_pin`, `operator_pin`, `installation_files`, `archive_identity`, `history`, `clock`, `permissions`, `invalid_or_incomplete` | Evidence unavailable, conflicting or unsupported. Stop. Resolve against the existing accepted records privately. A missing file may also give `local_input_or_io`. |
| 10 · `deferred_…` | Busy lock, pending upgrade, non-verified backup state, active job or unsafe timer window. Leave jobs alone. Reconsider only after normal resolution and a fresh gate check. |
| 9 · `repository_read`, `timeout`, `interrupted`, `space`, `limits`, `local_input_or_io` | Authentication, connectivity, storage, interruption or process failure. Do not unlock, repair, retry backup or change a schedule. Follow the interruption rule below. |
| 9 · selection, scope, layout, manifest, checksum, handoff, isolation or analysis error | Reject the entire result. No fallback to latest, live files or a less restrictive account. `insufficient_matches` means the matched-period gate failed. |
| 11 · `cleanup_required` or no final status after a signal, power loss or forced termination | Treat private residue as possible. Stop. No automatic second attempt. |

### Residue only

Keep the machine and evidence private. Confirm the helper and its children have exited. A killed backend can leave a repository lock. Defer that to the existing recovery owner without changing it. Separately authorize local inspection of **only this run's** newly allocated private roots directly under `/run` and `/var/lib` with prefix `.ww05a-`. Neither a prefix nor a timestamp proves ownership. Require independent local creation evidence, canonical protected parent and matching device, inode, owner and entry types. If identity cannot be established, preserve the residue for administrator review.

The credential root may contain only this invocation's private input copies. The data root may contain the one restored bundle under `restore` and the jailed public module tree and analysis pair under `jail`. See the finite list in [the helper](option_b.py) and [module inventory](owner.py). Once independently proven and authorized, unlink only confirmed new single-link regular files and remove only the resulting empty directories, deepest first. Stop on any extra entry, symlink, mount, alias or changed identity. Never use recursive or wildcard deletion. No cleanup of System stages, locks, status, existing recoveries, active files or repository objects.

### Reading the report

- The cutoff comes from the receipt-bound SQLite snapshot. Model ranges are eligible retrieval times, rounded down to minutes for display. Dates count distinct Nelson dates touched, including partial days. A three-hour opportunity estimate is a screening heuristic. A six-hour observed interarrival gap and a v1 high-water gap flag answer different questions. None proves why a poll was missed.
- Payload reuse includes returns to previous revisions. Adjacent repeats are consecutive equal payloads. A shifted axis can preserve every comparable value. Horizon is a consecutive run of whole future snow bins after ingestion. All-null slots and absent axis positions are separate from leading, interior and trailing nulls.
- Use thresholds in the printed order. Joint yes and split counts use matched complete windows at the same cutoff. Joint no is paired minus those two. Each lead compares the same entire valid period at two decisions, with model-specific denominators and the shared count reported separately. A movement of the snowfall-weighted centre by at least three hours is a timing indicator only when both totals reach 5 cm. Zero support means unavailable. [Analysis definitions](archive.md) and the [verification design](verification.md) still apply.
- No qualified observations are supplied. Use the printed 48-hour target to check for an **existing authorized** Nelson CS hourly edition, including timestamps, site, flags, coverage and revision provenance. Preserve `nelson-study/1`. This cannot score Whitewater snowfall. A fresh snow measurement at a qualified site with the same reset interval is necessary. Summit and Lodge remain distinct.
