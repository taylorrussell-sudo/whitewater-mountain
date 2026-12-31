# WW-11D · Proposed private operator card

**No Pi action is approved by this work.** Obtain independent review of the exact source, local evidence, resource plan and each applicable stage. This card neither grants sudo nor authorizes any recovery. Do not use a production checkout. No service, installation, archive inspection, backup job, credentials change or weather access is required for development.

## A · Public objects and verification only

Use an independently trusted regular operator account and existing private bare research repository with safe ancestors, no alternates, hooks, replacements, partial clone, shared object store or untrusted Git configuration. Use a clean private Bash session with tracing, recording and inherited Git or backup settings off. Require trusted system tools, Python ≥3.11, current Vancouver rules, and an independent comparison of all pins.

|Item|Revision or SHA-256|
|---|---|
|Reviewed main|961ecd077f0c2fd019d4ad7b3021d1e0c0982c54|
|[Pilot](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/d6a58a1e3c868031c53a372b56c1c85de9868677/research/ww-05a-forecast-verification-pilot)|d6a58a1e3c868031c53a372b56c1c85de9868677|
|[WW-10A implementation](../snowstudy/operator.md)|09c6d7beb7ef79ea594d932902c2f3e346b86236|
|WW-10A input envelope|d8e5b19a2ada6cf4e20232fe7bb95caa1ce5878dacb8e66beedb81dec33277d9|
|WW-11D implementation|2e8623eacf868ee49b3eed13a7e775f9589e67c1|
|[Packer](pack.py)|9a75cc7a75b8522fea92e7ae9edf10158e3087bb1e93e1d777381516a016b344|
|WW-11D envelope|571e13edea604fae1134e1ade4e34ff4c2d213940b8a199212111e215fa52ac1|
|Launcher commit|a665d57285b531fd2be1e4c972d8453cdfbb5529|
|[Launcher](operator.sh)|80fca3a7018076811fe9d8e2aacbb2aab426e5afeaacefa5b5030a4536157d8a|

With separate permission for **public Git acquisition only**, skip if already present. Keep logs private. Stop on prompts, redirects, private transport, absent refs or different pins. An independently supplied complete public object bundle is also suitable after verification. No automatic fetching in the launcher.

```bash
(
  set -euo pipefail
  umask 077
  cd -P "$HOME/ww05a-research.git"
  [[ $EUID -ne 0 && -O . && "$PWD" == "$HOME/ww05a-research.git" ]]
  [[ "$(git rev-parse --is-bare-repository)" == true ]]
  GIT_TERMINAL_PROMPT=0 GIT_ALLOW_PROTOCOL=https GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    /usr/bin/git --no-replace-objects -c credential.helper= -c core.hooksPath=/dev/null \
    -c http.followRedirects=false fetch --quiet --no-tags --no-recurse-submodules \
    --no-auto-maintenance --no-write-fetch-head --refmap= \
    https://github.com/taylorrussell-sudo/whitewater-mountain.git \
    refs/heads/codex/ww-05a-forecast-verification-pilot:refs/ww11d/pilot \
    refs/heads/codex/ww-11d-v1-history:refs/ww11d/review 2>/dev/null
)
```

Define the function in that trusted shell. The verification command checks exact blobs and assembly without sudo, archive access or Git transport. The script independently checks the bare root, ancestry and digests. A second envelope check takes place inside the privileged interpreter before executing the helper. No working-tree import or caller path crosses the privilege boundary.

```bash
ww11d_history() (
  set -euo pipefail
  umask 077
  cd -P "$HOME/ww05a-research.git"
  [[ $EUID -ne 0 && -O . && "$PWD" == "$HOME/ww05a-research.git" ]]
  rev=a665d57285b531fd2be1e4c972d8453cdfbb5529
  script=$(/usr/bin/env -i PATH=/usr/bin:/bin GIT_ALLOW_PROTOCOL= GIT_NO_LAZY_FETCH=1 \
    GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null /usr/bin/git --no-replace-objects \
    cat-file blob "$rev:analysis/ww11d/operator.sh" 2>/dev/null)
  [[ "$(printf '%s\n' "$script" | /usr/bin/sha256sum)" == '80fca3a7018076811fe9d8e2aacbb2aab426e5afeaacefa5b5030a4536157d8a  -' ]] || exit 9
  /usr/bin/env -i HOME="$HOME" PATH=/usr/bin:/bin LANG=C.UTF-8 \
    /bin/bash --noprofile --norc -c "$script" ww11d "$@"
)
ww11d_history verify
```

Expect `WW11D public code verified`. Stop on any failure. Never substitute a branch tip or run a fetched checkout as root.

## Admission for B through F

**The N0 exception does not apply.** PSI is unavailable on the intended system. Require explicit WW-11D approval for the following proposed substitute and independent supervision before even a privileged preflight. The literal acknowledgement is an operator interlock, no technical proof of authorization. If safe monitoring cannot be arranged, remain at A.

* Choose a quiet interval with healthy services, no upgrades, archive maintenance, other experiments, high load, backup or imminent timer. Leave at least 15 minutes clear. Confirm protected scratch is suitable, outside all live data, backup and sync scopes. Require a trusted local filesystem, controlled swap confidentiality and no recording. Never change swap, limits on services, file ownership or system configuration to pass.
* Observe ordinary load for 10 minutes with a second trusted local session. Require at least 1 GiB each of MemAvailable and SwapFree, no growing swap or sustained paging, no OOM, throttling or household impact. Maintain 8 GiB free on the private data filesystem and 32 MiB on the volatile filesystem with at least 1,000 free inodes each, plus ordinary reserve. [stages.py](stages.py) samples these numeric floors on admission, between stages and before each client call. These checks cannot replace continuous monitoring.
* Check available memory, swap, vmstat paging and I/O wait, thermal state, disk and inodes, process RSS and service health each second with existing approved local tools. Stop **this analysis only** on a breached margin, swap growth, sustained I/O wait, visible degradation, impending job, unexpected output, deadline or loss of monitoring. Use one interrupt in the foreground, keep the session open for cleanup. Signals request cancellation at safe checks. A bounded in-flight operation may finish first. Never interrupt unrelated processes or force-kill cleanup.
* Plan for up to two private 64 MiB database copies plus metadata, client files and public code. Budget at least 256 MiB temporary disk above reserves. Analyst address space ≤256 MiB, 75/80 s soft/hard CPU, 120 s wall, parent 130 s. Probe parent 15 s. Recovery deadline 180 s after locking. Pilot checks a timer margin over 300 s. Go clients use two processors and a **soft** 192 MiB target each. Allow 1 GiB headroom for clients, caches and Python, with no hard aggregate RSS guarantee. Keep ordinary household reserve in addition. [Cloud measurements](verification.md) give no native ARM64 or 16 KiB page guarantee. Reassess before approaching 3,000 sightings, 125 days or 64 MiB. Exceeding those reader limits stops the run.

## B · Local preflight only

After stage-specific permission and the admission review, run only

```bash
ww11d_history preflight ww11d-monitor-approved
```

Expect `WW11D local gates passed. Repository and recovery untested.` Uses sudo, existing nonblocking upgrade, applicable maintenance and System locks, local receipts, protected files, schedule and installed tool checks. Reads protected inputs locally. No backup client or transport. Require exact finalized Mountain v0.7.1 commit `55bc4b5ce914e42fd554a6e4f5c9a230eef8bb65` and independent v1 writer `6f99edd726585a3a8de4254bbc2ab0b97497cb21`, including their [reviewed file and mode digests](../snowstudy/operator.md). The candidate on main is research context only. Stop on drift.

The [pinned helper](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/d6a58a1e3c868031c53a372b56c1c85de9868677/research/ww-05a-forecast-verification-pilot/option_b.py) verifies activation and current configuration, wrapper, utility, deployment evidence when changed, service, timer and operative job. Confirm recognized bindings locally. It parses supported literals without sourcing scripts. The [credential checks](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/d6a58a1e3c868031c53a372b56c1c85de9868677/research/ww-05a-forecast-verification-pilot/credential-compatibility.md) preserve the root-owned 0600 Rclone leaf in the evidenced protected operator layout. No guessed paths, ownership fixes, token disclosure or changed permissions. Verify the intended protected last-verified checkpoint and its cutoff privately. Do not publish identifiers. Stop on ambiguity.

## C · Isolated synthetic self-test only

After separate permission, repeat admission and run

```bash
ww11d_history selftest ww11d-monitor-approved
```

Expect `WW11D synthetic probe and cleanup passed. No recovery.` Uses local exclusion and schedule checks, temporary public modules and the pilot's privilege-dropped chroot. Exercises an in-memory v1 fixture, WW-11D technical report, original pilot calculations and cleanup. Does not call the local credential reader or Restic. A pass cannot establish remote authentication, support for real rows or the outcome of D.

## D · Single authorized encrypted read

**Stop here unless the owner independently approves D, E and F together**, one chosen output mode, the exact verified checkpoint, network use, ordinary repository locks, temporary private copies, offline analysis and cleanup. Prior preflight or N0 approval grants none of these. Run one command once after rechecking admission. The short report is the default choice.

```bash
ww11d_history recover-analyze-clean ww11d-monitor-approved
```

For a separately chosen technical report substitute `recover-technical-clean` for `recover-analyze-clean` in that one command. Never run both on one approval. The combined lifetime prevents an unguarded handoff. There is no recovery-only mode or persistent detached data option.

D repeats preflight and probe inside exclusion. Use only the exact full verified receipt ID. The original four Restic calls check authenticated repository configuration ID against the finalized proof, exact snapshot, tag, times, three-path scope and inventory, identities, modes and sizes, then restore only the two selected artifacts with verification. Check exact manifest bytes, rollback SQLite header, application ID, page size, version and SHA-256. Temporary client inputs are removed before analysis. No new snapshot, pruning, live SQLite, WAL, provider requests or fallback to a newer snapshot. Normal repository locking, remote authentication, temporary token refresh and local system auditing may have effects. No installed credential is edited.

## E · Offline analysis

Automatic after D. The fresh child has no client inputs, service paths or inherited backup handles. The pilot stages only public modules and private detached copies inside its jail, clears groups and capabilities, drops identity and applies resource limits. The read-only reader checks database integrity, v1 schema, archive UUID continuity from empty and active receipts, canonical manifest, watermarks, revisions, normalized fields and re-seal. A valid packet may still lack eligible snowfall. Use only the report through its own cutoff. No permanent analytics.

## F · Cleanup and refusal

Automatic on normal completion, exceptions and handled interruptions. Only tracked inodes can be removed. The supervisor verifies scratch roots are gone before releasing results. Expect exit zero and the complete `WW11D | PRIVATE` report through the attribution line. Check counts, cutoff, applicable dates and incomplete horizons. A detail report beyond the inherited 16 KiB limit explicitly falls back to the summary. Keep the result private. Only copy the bounded summary to an owner-approved private review. Never share command logs, raw records, IDs, paths, configurations or screenshots.

Any nonzero or ambiguous result stops the sequence. Exit 9 indicates refusal or failure, 10 a deferral and 11 required cleanup. Other errors can originate in Git, the shell or sudo. Share at most the fixed redacted failure label privately. Power loss, uncatchable signals, storage errors or unsafe changes can leave residue. Keep it isolated, block reruns, obtain authorized local inspection against the tracked list and [pilot failure guide](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/d6a58a1e3c868031c53a372b56c1c85de9868677/research/ww-05a-forecast-verification-pilot/analysis-failure.md). Never recursively delete guessed locations, change permissions, break locks, switch snapshots or try the live database.
