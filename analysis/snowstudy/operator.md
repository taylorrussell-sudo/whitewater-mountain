# WW-10A owner run card · proposed for review only

**No run or recovery is approved by this PR.** No Pi, real backup, credentials or provider were accessed in development. Use a quiet window and an operator-controlled private Bash session with tracing and recording off, no inherited backup or Git settings. Require an independently trusted operator account, home, bare repository and Git configuration, installed WW-05A.4 prerequisites, Linux /usr/bin/python3 ≥3.11 and current America/Vancouver tzdata. Stop on any mismatch. Never use the production checkout or live database.

## 1. Stage only reviewed public code

Independently review [pilot source and earlier safeguards](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/d6a58a1e3c868031c53a372b56c1c85de9868677/research/ww-05a-forecast-verification-pilot), [pack.py](pack.py), [operator.sh](operator.sh), [replay.py](replay.py) and [brief.py](brief.py). No branch tip is an execution identity. The script pins implementation 09c6d7beb7ef79ea594d932902c2f3e346b86236, packer SHA-256 e1afb6131d2e4dc78924660d5f61164eeed20fa749f4dd55936483d74692e97d and complete envelope d8e5b19a2ada6cf4e20232fe7bb95caa1ce5878dacb8e66beedb81dec33277d9. Compare these with independent review. The pilot checks its own ancestry. The new packer checks merged #45 and frozen application ancestry. It binds the public pilot reader and v1 verifier plus new analysis blobs, updates the application version and file/mode hash, replaces the old matched-count requirement and report hook and changes the terminal sentinels. The pilot probe runs both calculations. No user code or paths pass to root.

Use the existing independent bare research repository. If objects are missing, first arrange separately approved Git transfer only. For example, with the trusted operator-owned repository, no private transport settings and GitHub read access, the following optional staging step fetches Git objects from the named repository. Omit when already present. No running service, checkout or credential prompt is needed. Do not share logs. If private access would be needed, stop and use an independently provisioned offline copy of the approved objects.

```bash
(
  set -eu
  umask 077
  cd -P "$HOME/ww05a-research.git"
  [[ $EUID != 0 && -O . && "$PWD" == "$HOME/ww05a-research.git" ]]
  [[ "$(git rev-parse --is-bare-repository)" == true ]]
  GIT_TERMINAL_PROMPT=0 GIT_ALLOW_PROTOCOL=https git -c credential.helper= -c core.hooksPath=/dev/null \
    fetch --quiet --no-tags --no-recurse-submodules --no-auto-maintenance --no-write-fetch-head --refmap= \
    https://github.com/taylorrussell-sudo/whitewater-mountain.git \
    refs/heads/codex/ww-05a-forecast-verification-pilot:refs/ww10a/pilot \
    refs/heads/codex/ww-10a-snowfall-replay:refs/ww10a/review 2>/dev/null
)
```

## 2. Verify and run

After review, paste the following in that private Bash session. This defines one command and verifies the code without sudo, transport or archive access. No file installation.

```bash
ww10_replay() (
  set -euo pipefail
  umask 077
  cd -P "$HOME/ww05a-research.git"
  rev=6f140cb69c74ed19f41c965d0464ddd53d2f5e4e
  script=$(GIT_ALLOW_PROTOCOL= GIT_NO_LAZY_FETCH=1 /usr/bin/git --no-replace-objects cat-file blob "$rev:analysis/snowstudy/operator.sh" 2>/dev/null)
  [[ "$(printf '%s\n' "$script" | /usr/bin/sha256sum)" == '6bdb855f8838c441145024561476c3c5ea6c7cea9e8f0b23e592c39adb9138c3  -' ]] || exit 9
  /bin/bash --noprofile --norc -c "$script" ww10 "$@"
)
ww10_replay verify
```

* Expect `WW10A public code verified`. With explicit local-only approval run `ww10_replay preflight`. The WW05A local gates check root-owned installed trees, finalized release, archive activation, backup utility and job bindings, protected credential-file compatibility, verified receipt, timer, schedule, free space, WD-00 evidence where required and existing nonblocking locks. This uses sudo and local protected inputs. No Restic operation. Expect `WW05A local gates passed` with repository and recovery still untested.
* **Only upon separate authorization of one encrypted System read**, run `ww10_replay recover` once. This repeats preflight and runs the isolated synthetic probe before any backup client request. Only this acquisition step uses the existing backup authentication, remote transport and ordinary repository locks. No weather requests. Analysis is offline. If network or credential use is excluded for the operator, omit both privileged steps and use only the already recovered route below.
* Keep the private terminal open. Share only the complete bounded summary from `WW10A | Lodge` through the attribution line or a fixed failure code. Check its cutoff, first/last retrieval and counts against the intended recovery. An older verified snapshot may miss the event. No forecast is filled forward past that cutoff. No snapshots, credentials, IDs, detailed JSON, paths, backups or command logs in chat or Git.

### What the gates enforce

Frozen Mountain v0.7.1 55bc4b5ce914e42fd554a6e4f5c9a230eef8bb65, installed file/mode digest ad07293fb92315d1641c6f6d6283aa8564da1c0f798ffd15d68a71ddf452727a. Independent writer 6f99edd726585a3a8de4254bbc2ab0b97497cb21, digest afe83a6305012e3243a9c82caa6606516f1466a5f70806e0956db85daa695911. No migration or upgrade. Require matching archive UUID, provenance, historical and current configuration, watermarks, pinned repository identity, exact verified full snapshot ID, System tag, scope, time, layout, permissions, sizes and manifest. No latest-by-date selection or fallback. Restore only the receipt's two artifacts with verification. No direct SQLite or WAL copy. Validate SQLite header, SHA-256, schema, detached state, revision hashes, normalized request and payload provenance, inventory and reseal.

The unchanged pilot uses umask 077, tracked private scratch in /run and /var/lib, temporary protected client inputs removed before analysis, read-only SQLite and a chrooted privilege-dropped child. Recovery budget 180 s after locks, probe parent 15 s, analysis parent 130 s, child 120 s wall / 75 s soft CPU / 256 MiB address space. Limits include 64 MiB database, 3,000 sightings, 125 days and 16 KiB summary. No writes into production trees. Output withheld until cleanup. Normal system authentication and auditing still apply.

On nonzero exit stop. 9 means refusal or failure, 10 deferred and 11 cleanup required. For unexpected interruption, power loss, residue or cleanup refusal preserve isolation, prevent further runs and arrange authorized local inspection against the pilot's tracked file list. Never recursively delete guessed paths, substitute secrets, relax locks or select another snapshot. See [pilot failure key](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/d6a58a1e3c868031c53a372b56c1c85de9868677/research/ww-05a-forecast-verification-pilot/analysis-failure.md).

## Optional detailed offline investigation

Only for an **already independently verified and authorized detached** WW-05A pair in a temporary private home at ~/ww05a-detached (0700, regular 0600 forecast-archive.sqlite and forecast-archive.json only). Require the same exact recovery evidence and release checks above. The unprivileged reader verifies the pair against trusted evidence, cannot certify its backup origin or installed state independently and never performs recovery. Supply a private input descriptor from the trusted recovery procedure containing manifest SHA-256 then archive UUID on separate lines. Never derive trust from the pair itself or put values on a command line. For example, with that evidence on FD 3, run **one** of the following, reopening the evidence for each run.

```bash
ww10_replay event 2026-12-30 <&3
ww10_replay batch 2026-12-01 <&3
```

The date selects opening or containing month. JSON includes derived curves, timestamps and local sighting IDs. Inspect privately in ephemeral scratch under the approved retention rules. No raw payload or configuration. This mode cleans its own temporary code directory, not the supplied pair. Its recovery custodian must remove the pair and evidence under the original cleanup plan. The consolidated run deliberately retains no pair for later use.
