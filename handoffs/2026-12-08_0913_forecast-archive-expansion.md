# Forecast archive expansion handoff

Completed **2026-12-08T09:13:56-07:00** (America/Vancouver). The sprint reviewed the independently pinned archive and tested prospective GFS profile and IFS/HRDPS point expansion in synthetic isolation.

## Repository and status

Whitewater Mountain, branch `research/forecast-archive-expansion`. Main base `880179fd59f333fbfe218d83fcfaeda892fa74f4`. Prototype commit `d86250d814a8056de3405e4e68a3cdfc7be6c751`, followed by this handoff. Published as a draft for review. The owner reports v0.5.1 operational, v0.5.3 merged and pending physical acceptance, and the active archive recovery-verified from `6f99edd726585a3a8de4254bbc2ab0b97497cb21`. The installed pin was an input to the review. Its effective deployment still needs read-only verification. [Draft PR #33](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/33)

## Delivered

- Offline code under `analysis/archive_expansion` retains original validated GFS temperature/height arrays and missing values, provenance and per-variable timing. It reconstructs the current profile diagnostics. Point forecasts preserve core availability on optional column omissions and failures inside a valid reply.
- The proposed design reuses the compressed revision tables and stamps SQLite user version 2 on verified synthetic copies. The dual reader and writer preserve v1 payload bytes, hashes, sightings, and retrieval-based replay. Independent dashboard rollback retains the v2 writer, data and backup pin.
- The architecture review, resource/retention evidence and staged recovery procedure are under `research/forecast-archive-expansion`. The backlog now separates offline results, read-only qualification, production implementation and acceptance. [Review](../research/forecast-archive-expansion/README.md) · [Resources](../research/forecast-archive-expansion/resources.md) · [Transition](../research/forecast-archive-expansion/transition.md)

## Verification

- 19 expansion tests passed on Cloud Linux x86-64, Python 3.12.14, 4 KiB pages, with Restic 0.18.0. They exercised legacy and mixed encrypted fixture restores, invalid contracts and oversize, held WAL readers, capacity and disk pause, nonblocking backpressure, snapshot interruption, exact copy parity, and rollback with post-activation history preserved.
- 46 Chromium, 42 Pi utility, 31 offline research and 16 proof-of-concept tests passed. 54 of 56 service tests passed with optional Nginx integration and isolated root cross-UID recovery skipped. Initial socket checks were denied by the default sandbox and passed with permitted local networking. The first broad analysis discovery used unqualified module names and failed four imports. The package-qualified analysis run passed.
- The 480.59 MiB synthetic database took 3.87 s to snapshot and 1.60 s to copy and verify locally. Two copies occupied 961.19 MiB. The largest measured datagram was 25,182 B versus 64 KiB. Projected annual growth spans about 42 MiB at representative scheduled precision to 235 MiB with stress precision and six extra daily batches. Local timings exclude real ARM64 load, upload and full encrypted near-capacity recovery.

## Limits and approvals

The optional point fields still require qualification on the exact endpoints and request shapes. A hard HTTP rejection cannot provide core fields in that cycle. Maintain the existing request shape until qualification, and preserve the next-eligible baseline path in an approved release. The GFS prototype adds zero requests and preserves the provider-reported model terrain. Forecast initialization stays unknown. Source credits, noncommercial usage and existing access limits still apply.

The prototype did not access or modify production, install anything, migrate an archive in place, add a scheduled collector, change the storage limit or security controls, upload any private data, or enable the Whitewater station clock gate. The branch contains only code, documentation and synthetic fixtures. Dropping the draft or reverting its commits rolls back repository changes without service work.

After v0.5.3 physical acceptance and finalization, separately authorize read-only Pi preflight. Review the installable dual runtime and journaled version-stamp workflow in a later PR. Require ARM64 resource evidence, exact pre- and post-change encrypted System recovery, provider qualification for point extras, and a measured retention runway before authorizing activation. Keep the archive expansion separate from dashboard deployment.
