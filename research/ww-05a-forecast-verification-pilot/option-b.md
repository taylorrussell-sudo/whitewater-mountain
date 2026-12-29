# WW-05A.3 · update the research copy and run local preflight only

> Historical WW-05A.3 preflight only. The owner reported a local pass. This page retains the preflight boundary for earlier links. The [WW-05A.4 assessment](assessment.md) is a different command requiring separate approval for encrypted access. Never change this block to a recovery mode.

**Historical procedure.** This supersedes the WW-05A.2 command. No recovery is authorized. The block has no recovery switch or input prompt for private values. [Binding decisions and diagnostic key](credential-compatibility.md) · [Protected evidence](option-b-review.md) · [Earlier configuration finding](compatibility.md).

## Decision before a run

Approve the two public hashes, implementation and existing research repository update first. Use the regular Mountain operator's trusted private Bash session, normal sudo and a quiet maintenance window. The independent bare repository and its Git configuration must be trusted and already owned exclusively by this operator. No session recording, shell tracing, inherited backup settings or privileged checkout. No copy of any credential, script or identifier belongs in chat.

1. As the operator, the block uses the existing independent bare repository. When the approved implementation is absent, this **separate Git step** fetches the research branch from GitHub over its recognized origin transport, defaulting to the canonical HTTPS URL if no origin exists. It does not switch branches, update working trees, tags or production repositories. It retains only the exact verified implementation under a new commit-specific research ref. It needs local Git authentication if the repository is private. Stop on a Git refusal. Do not paste transport logs, substitute URLs or run Git as root.
2. The unprivileged packer verifies ancestry, including the previous reviewed head and the three production pins. The caller verifies the packer and envelope SHA-256. Sudo independently checks the fixed envelope before executing the reviewed privileged code.
3. **The local preflight has no network or Restic operation.** It briefly takes the existing nonblocking locks, checks protected evidence, timer, caller, utility and credential bindings and returns a fixed status. No archive read, recovery scratch, change to operational files, service action or permanent installation. Normal host authentication and auditing still apply.

```bash
(
  set -euo pipefail
  umask 077
  ww_stop() { printf 'WW05A %s\n' "$1" >&2; exit 9; }
  repo="$HOME/ww05a-research.git"
  rev=65afc485190e6b1a4855b1e94a657e945b2a11b3
  pin=22d5a37e2397bd7dda8e9bf0b04d0dad8483255823659f20e03b9c2cb2e9a262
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
if hashlib.sha256(raw).hexdigest() != "f4879c7c3b76d3eb7fb181c7f7d394cd3fb2de899f97699df12bea695404aa77":
    sys.exit("WW05A public packer pin refused")
exec(compile(raw, "<public packer>", "exec"))
' "$rev") || ww_stop public_objects
  [[ "$(printf %s "$payload" | /usr/bin/sha256sum)" == "$pin  -" ]] || ww_stop envelope_pin
  ref="refs/ww05a/verified/$rev"
  if ! ww_git show-ref --verify --quiet "$ref"; then
    ww_git update-ref --no-deref "$ref" "$rev" '' || ww_stop research_ref
  fi
  [[ "$(ww_git rev-parse --verify "$ref")" == "$rev" ]] || ww_stop research_ref
  printf 'WW05A 2/3 - Git identities and public code verified\nWW05A 3/3 - Local preflight only\n'
  printf %s "$payload" | /usr/bin/sudo -- /usr/bin/python3 -ISB -c '
import hashlib, json, os, sys
os.chdir("/")
raw = sys.stdin.buffer.read(1048577)
if hashlib.sha256(raw).hexdigest() != "22d5a37e2397bd7dda8e9bf0b04d0dad8483255823659f20e03b9c2cb2e9a262":
    sys.exit("WW05A source pin refused")
pack = json.loads(raw)
ns = {"__name__": "ww05a"}
exec(compile(pack["helper"], "<reviewed option B>", "exec"), ns)
sys.exit(ns["main"]("preflight", pack["files"]))
'
)
```

## What to keep

A successful local check prints one of these final lines.

```text
WW05A local gates passed (activation_match). Repository and recovery untested.
WW05A local gates passed (wd00_evidenced_change). Repository and recovery untested.
```

The first means the installed script matches its activation record. The second means a changed job matches independently verified WD-00 evidence. Only the bounded WW05A lines are needed for review. **Stop after preflight in either case.** A local pass cannot establish actual remote authentication or forecast accuracy. There is no need for a separate diagnostic command.

| Result | Response |
|---|---|
| Git, research ref, public objects or pin refusal | Stop before sudo. Check existing trusted bare repository and approved object availability locally. |
| 9 · `local_binding_…` plus shape classifications | Share only the WW05A classification line. See [the key](credential-compatibility.md#reading-a-refusal). Never source the private scripts, edit permissions or supply values by hand. |
| 9 · `historical_fingerprint` | The protected activation evidence does not reconcile with the original Mountain installation. |
| 9 · `current_script_binding`, `unsupported_guard`, `guard_mismatch`, `guard_program` | The current job or effective service cannot be bound to the supported deployment. |
| 9 · `missing_deployment_evidence`, `missing_local_evidence_or_tool`, `missing_receipt` | Required local evidence or a trusted tool is absent. No new backup or fallback. |
| 9 · `stale_deployment_proof`, `deployment_transaction`, `deployment_encoding`, `stale_guarded_receipt`, `current_configuration` | Existing enrollment, proof, transaction, completed backup or configuration disagrees. |
| 9 · other evidence, identity, permission, resource or execution error | Stop and review privately. No partial pass. |
| 10 · `deferred_…` | Lock, timer, pending upgrade, transaction or backup state is unsafe. Leave the jobs alone. |

## Reference for any separately reviewed future recovery

The [synthetic report](OPTION-B-EXAMPLE.md) illustrates the later analysis. These cleanup notes apply only to an independently authorized future recovery. This preflight creates no recovery residue.


### Residue only

Keep the machine and evidence private. Confirm the helper and its children have exited. A killed backend can leave a repository lock. Defer that to the existing recovery owner without changing it. Separately authorize local inspection of **only this run's** newly allocated private roots directly under `/run` and `/var/lib` with prefix `.ww05a-`. Neither a prefix nor a timestamp proves ownership. Require independent local creation evidence, canonical protected parent and matching device, inode, owner and entry types. If identity cannot be established, preserve the residue for administrator review.

The credential root may contain only this invocation's private input copies. The data root may contain the one restored bundle under `restore` and the jailed public module tree and analysis pair under `jail`. See the finite list in [the helper](option_b.py) and [module inventory](owner.py). Once independently proven and authorized, unlink only confirmed new single-link regular files and remove only the resulting empty directories, deepest first. Stop on any extra entry, symlink, mount, alias or changed identity. Never use recursive or wildcard deletion. No cleanup of System stages, locks, status, existing recoveries, active files or repository objects.

### Reading the report

- The cutoff comes from the receipt-bound SQLite snapshot. Model ranges are eligible retrieval times, rounded down to minutes for display. Dates count distinct Nelson dates touched, including partial days. A three-hour opportunity estimate is a screening heuristic. A six-hour observed interarrival gap and a v1 high-water gap flag answer different questions. None proves why a poll was missed.
- Payload reuse includes returns to previous revisions. Adjacent repeats are consecutive equal payloads. A shifted axis can preserve every comparable value. Horizon is a consecutive run of whole future snow bins after ingestion. All-null slots and absent axis positions are separate from leading, interior and trailing nulls.
- Use thresholds in the printed order. Joint yes and split counts use matched complete windows at the same cutoff. Joint no is paired minus those two. Each lead compares the same entire valid period at two decisions, with model-specific denominators and the shared count reported separately. A movement of the snowfall-weighted centre by at least three hours is a timing indicator only when both totals reach 5 cm. Zero support means unavailable. [Analysis definitions](archive.md) and the [verification design](verification.md) still apply.
- No qualified observations are supplied. Use the printed 48-hour target to check for an **existing authorized** Nelson CS hourly edition, including timestamps, site, flags, coverage and revision provenance. Preserve `nelson-study/1`. This cannot score Whitewater snowfall. A fresh snow measurement at a qualified site with the same reset interval is necessary. Summit and Lodge remain distinct.
