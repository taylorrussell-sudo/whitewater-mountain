# WW-05A.4 · one proposed detailed assessment

**For independent review only. This block can retrieve encrypted backup data.** Use only after separate authorization of this exact revision, a single selective read and temporary local cleanup. The old preflight and the earlier recovery authorization do not authorize another recovery. [Failure diagnosis, test evidence and pins](analysis-failure.md) · [binding review](credential-compatibility.md) · [protected evidence](option-b-review.md).

## Decision before a run

Approve the two public hashes, implementation and existing research repository update first. Use the regular Mountain operator's trusted private Bash session, normal sudo and a quiet maintenance window. The independent bare repository and its Git configuration must be trusted and already owned exclusively by this operator. No session recording, shell tracing, inherited backup settings or privileged checkout. No copy of any credential, script or identifier belongs in chat.

1. As the operator, the block uses the existing independent bare repository. When the approved implementation is absent, this **separate Git step** fetches the research branch from GitHub over its recognized origin transport, defaulting to the canonical HTTPS URL if no origin exists. It does not switch branches, update working trees, tags or production repositories. It retains only the exact verified implementation under a new commit-specific research ref. It needs local Git authentication if the repository is private. Stop on a Git refusal. Do not paste transport logs, substitute URLs or run Git as root.
2. The unprivileged packer verifies ancestry, including the previous reviewed head and the three production pins. The caller verifies the packer and envelope SHA-256. Sudo independently checks the fixed envelope before executing the reviewed privileged code.
3. The fixed `detail` entry point repeats the local trust, lock and timer checks. Under the existing deadline it runs a small in-memory synthetic analysis in an isolated child and cleans up its private temporary tree. A failed gate, probe or cleanup stops the run before any Restic call.
4. On success the helper proceeds automatically with the existing single receipt-bound selective recovery. This can use network access, normal repository locks and remote authentication. It verifies the two artifacts, removes the temporary credential copies and releases the locks. A fresh isolated child analyses the verified copies. The report is withheld until tracked cleanup succeeds. No fallback snapshot, backup, retry loop or production write. Stay in the private terminal until it returns. Do not start another backup or change the timer.

```bash
(
  set -euo pipefail
  umask 077
  ww_stop() { printf 'WW05A %s\n' "$1" >&2; exit 9; }
  repo="$HOME/ww05a-research.git"
  rev=25726fd6c92ba91023d6ab94916d989373de0d1d
  pin=4800f73955e188416e7872ec8fa69648e9a2256b0dfa96ad2360719a4eb201d8
  [[ $EUID -ne 0 && -O "$repo" && -d "$repo" && "$(/usr/bin/realpath -e "$repo" 2>/dev/null)" == "$repo" ]] || ww_stop research_directory
  perms=$(/usr/bin/stat -c %a "$repo" 2>/dev/null) || ww_stop research_permissions
  (( (8#$perms & 0022) == 0 )) || ww_stop research_permissions
  cd -P -- "$repo"
  unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS
  export GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL= GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
  ww_git() { /usr/bin/git --no-replace-objects -c core.hooksPath=/dev/null "$@" 2>/dev/null; }
  [[ "$(ww_git rev-parse --is-bare-repository)" == true && "$(ww_git rev-parse --absolute-git-dir)" == "$repo" ]] || ww_stop bare_repository
  if ! ww_git cat-file -e "$rev^{commit}"; then
    printf 'WW05A 1/3 - Updating independent research objects from GitHub\n'
    project=taylorrussell-sudo/whitewater-mountain
    url="$(ww_git remote get-url --all origin || true)"
    [[ -n "$url" ]] || url="https://github.com/$project.git"
    case "$url" in
      "https://github.com/$project"|"https://github.com/$project.git"|"git@github.com:$project"|"git@github.com:$project.git"|"ssh://git@github.com/$project.git") ;;
      *) ww_stop research_remote ;;
    esac
    [[ "$(ww_git ls-remote --get-url "$url")" == "$url" ]] || ww_stop research_remote
    GIT_ALLOW_PROTOCOL=https:ssh GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND='/usr/bin/ssh -o BatchMode=yes -o StrictHostKeyChecking=yes' \
      ww_git fetch --quiet --no-tags --no-recurse-submodules --no-auto-maintenance --no-write-fetch-head --refmap= \
        "$url" refs/heads/codex/ww-05a-forecast-verification-pilot || ww_stop research_fetch
  fi
  [[ "$(ww_git rev-parse --verify "$rev^{commit}")" == "$rev" ]] || ww_stop implementation_pin
  payload=$(ww_git cat-file blob "$rev:research/ww-05a-forecast-verification-pilot/bundle.py" |
    /usr/bin/python3 -ISB -c '
import hashlib, sys
raw = sys.stdin.buffer.read(65537)
if hashlib.sha256(raw).hexdigest() != "426199d8e142293ef169a1de71182792d4f895019a796b70d92ce3dd5848f9ee":
    sys.exit("WW05A public packer pin refused")
exec(compile(raw, "<public packer>", "exec"))
' "$rev") || ww_stop public_objects
  [[ "$(printf %s "$payload" | /usr/bin/sha256sum)" == "$pin  -" ]] || ww_stop envelope_pin
  ref="refs/ww05a/verified/$rev"
  if ! ww_git show-ref --verify --quiet "$ref"; then
    ww_git update-ref --no-deref "$ref" "$rev" '' || ww_stop research_ref
  fi
  [[ "$(ww_git rev-parse --verify "$ref")" == "$rev" ]] || ww_stop research_ref
  printf 'WW05A 2/3 - Git identities and public code verified\nWW05A 3/3 - Local gates, isolated self-test, selective recovery and analysis\n'
  printf %s "$payload" | /usr/bin/sudo -- /usr/bin/python3 -ISB -c '
import hashlib, json, os, sys
os.chdir("/")
raw = sys.stdin.buffer.read(1048577)
if hashlib.sha256(raw).hexdigest() != "4800f73955e188416e7872ec8fa69648e9a2256b0dfa96ad2360719a4eb201d8":
    sys.exit("WW05A source pin refused")
pack = json.loads(raw)
ns = {"__name__": "ww05a"}
exec(compile(pack["helper"], "<reviewed option B>", "exec"), ns)
sys.exit(ns["main"]("detail", pack["files"]))
'
)
```

## What to keep

Share only the bounded WW05A status or the sanitized forecast report. A complete report starts with `Whitewater | archived through` and ends with the observation requirements. The [synthetic example](OPTION-B-EXAMPLE.md) illustrates the shorter summary. The detailed block adds numeric coverage, all tier crossings and the next-decision comparison. Do not share authentication prompts, commands, logs, private names or paths.

| Result | Response |
|---|---|
| 0 · full report | Stop. Retain the reported cutoff and matching denominators. No verified accuracy claim. |
| 9 · `selftest_…` | No Restic request. Review this one [classification](analysis-failure.md#failure-key). |
| 9 · `analysis_…` | The protected restore checks passed. No usable report. Review the code before considering any further read. |
| 12 · `WW05A incomplete analysis_expanded_…` | Keep the validated summary with its warning. An optional detail formatter failed. |
| 11 · `cleanup_required` | Stop and preserve the residue. See below. |
| 9 · repository, metadata, restore, checksum, header, timeout or interruption failure | Stop. The requested assessment did not complete. Never retry automatically. |
| Git, research ref, public objects or pin refusal | Stop before sudo. Check existing trusted bare repository and approved object availability locally. |
| 9 · `local_binding_…` plus shape classifications | Share only the WW05A classification line. See [the key](credential-compatibility.md#reading-a-refusal). Never source the private scripts, edit permissions or supply values by hand. |
| 9 · `historical_fingerprint` | The protected activation evidence does not reconcile with the original Mountain installation. |
| 9 · `current_script_binding`, `unsupported_guard`, `guard_mismatch`, `guard_program` | The current job or effective service cannot be bound to the supported deployment. |
| 9 · `missing_deployment_evidence`, `missing_local_evidence_or_tool`, `missing_receipt` | Required local evidence or a trusted tool is absent. No new backup or fallback. |
| 9 · `stale_deployment_proof`, `deployment_transaction`, `deployment_encoding`, `stale_guarded_receipt`, `current_configuration` | Existing enrollment, proof, transaction, completed backup or configuration disagrees. |
| 9 · other evidence, identity, permission, resource or execution error | Stop and review privately. No partial pass. |
| 10 · `deferred_…` | Lock, timer, pending upgrade, transaction or backup state is unsafe. Leave the jobs alone. |

## Residue only

Keep the machine and evidence private. Confirm the helper and its children have exited. A killed backend can leave a repository lock. Defer that to the existing recovery owner without changing it. Separately authorize local inspection of **only this run's** newly allocated private roots directly under `/run` and `/var/lib` with prefix `.ww05a-`. Neither a prefix nor a timestamp proves ownership. Require independent local creation evidence, canonical protected parent and matching device, inode, owner and entry types. If identity cannot be established, preserve the residue for administrator review.

The probe root can contain only the public module tree and empty analyst directory under its jail. The credential root may contain only this invocation's private input copies. The data root may contain the one restored bundle under `restore` and the jailed public module tree and analysis pair under `jail`. See the finite list in [the helper](option_b.py) and [module inventory](owner.py). Once independently proven and authorized, unlink only confirmed new single-link regular files and remove only the resulting empty directories, deepest first. Stop on any extra entry, symlink, mount, alias or changed identity. Never use recursive or wildcard deletion. No cleanup of System stages, locks, status, existing recoveries, active files or repository objects.

## Reading the report

- The cutoff comes from the receipt-bound SQLite snapshot. Model ranges are eligible retrieval times, rounded down to minutes for display. Dates count distinct Nelson dates touched, including partial days. A three-hour opportunity estimate is a screening heuristic. A six-hour observed interarrival gap and a v1 high-water gap flag answer different questions. None proves why a poll was missed.
- Payload reuse includes returns to previous revisions. Adjacent repeats are consecutive equal payloads. A shifted axis can preserve every comparable value. Horizon is a consecutive run of whole future snow bins after ingestion. All-null slots and absent axis positions are separate from leading, interior and trailing nulls.
- Use thresholds in the printed order. Joint yes and split counts use matched complete windows at the same cutoff. Joint no is paired minus those two. Each lead compares the same entire valid period at two decisions, with model-specific denominators and the shared count reported separately. A movement of the snowfall-weighted centre by at least three hours is a timing indicator only when both totals reach 5 cm. Zero support means unavailable. [Analysis definitions](archive.md) and the [verification design](verification.md) still apply.
- No qualified observations are supplied. Use the printed 48-hour target to check for an **existing authorized** Nelson CS hourly edition, including timestamps, site, flags, coverage and revision provenance. Preserve `nelson-study/1`. This cannot score Whitewater snowfall. A fresh snow measurement at a qualified site with the same reset interval is necessary. Summit and Lodge remain distinct.
