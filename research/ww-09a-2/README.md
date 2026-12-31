# WW-09A.2 • January commissioning readiness • 30 December 2026

**Recommend direct monthly v2. HOLD production.** Keep the current independent v1 archive authoritative and collecting. No production code correction indicated. The next small approval is **N0 only**, three isolated native version probes with the existing 15 s timeout. Review quota and protected checkpoint inspection separately. Neither approval includes a deployment, migration, service modification, provider transaction, real data restore or new backup.

[Native preflight and test](native.md) · [Separate remote procedure](remote.md) · [Capacity and deadlines](capacity.md) · [Commission and rollback](commission.md) · [Future products](scope.md) · [Lab and reproduction](lab.md)

## Identity table

Verified research predecessors [WW-09A](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/e801e873d617c9d3ebf93087c5e2f745b62ca421/research/ww-09a-archive) and [WW-09A.1](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/a994b9a058afddeb4401214f043b033bf69889de/research/ww-09a-1). Base **a4e7125fdbb18bd7e35e119155c1ca6b7de66cdf** includes PR #47. Its delta from M is snowstudy and handoffs only. No analysis modules changed here. Rebuilt staged trees and tool hashes, reproduced [pins.json](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/a994b9a058afddeb4401214f043b033bf69889de/research/ww-09a-1/pins.json) exactly, and repeated both frozen producer tests. These are selection and build results. Installation matches below come from the operator.

|Key|Immutable selection|Status and role throughout|
|---|---|---|
|P|55bc4b5ce914e42fd554a6e4f5c9a230eef8bb65|Finalized Mountain 0.7.1. Retain application and 0.3.0 HA integration unchanged.|
|F|9d991908c9292e72c94ab619a7cc8f55209aff40|Retained application 0.7.0. Legacy core against either compatible writer.|
|V|6f99edd726585a3a8de4254bbc2ab0b97497cb21|Installed 0.5.1 independent writer, original System and recovery pin. Schema 1, contract 1 only.|
|U|1724982bb75d56945974917da0bad5a0eb4ce558|Keep installed upgrade utility and matching wrapper. upgrade.py identical at M.|
|M|e553207b3b7eb48605aac194374d732154bb76dc|Proposed 0.7.1 independent monthly runtime, writer, System extension, install/verifier, archive_migrate.py, archive_adapter.py, upgrade.py and unit template. Stage separately from P. No installation yet.|

Original adapter reference 8046ce791ff8e10f62b792d1dbda3ebd301c7a4a matches V. Part A reports active-verified installation and exact script matches, not a newly attested historical adapter source SHA. Preflight re-renders the protected original at the actual deadline. M has the same staged digest as P and reviewed tools as monthly reference 82dcf89bac7e6c28c7849d3cb317243f9271de23. M reads schemas 1/2, writes 2 with handoffs 1/2, backup 2, catalog 1, staged acceptance 1, WMFA 0x574D4641. Expanded sending requires matching pin and independent UUID, private endpoint identity and ready report ≤120 s. No intermediate single-file deployment. No new collector, separate database, change to retention, dashboard, service limits or protocols.

## Readiness matrix

|Evidence and change since WW-09A.1|Decision|Remaining condition|
|---|---|---|
|Part A release, selector, current/previous trees, writer and upgrade/wrapper, unit, opt-in, original and recovered job match. No pending upgrade, migration journal or monthly directory|PASS reported|Refresh only drift and volatile status before work|
|Current encrypted recovery enabled, writer verified, finalized System and latest archive receipts matched, UUID continuity|PASS reported|Protect exact IDs, recheck repository equality and latest prefix at authorization|
|WW-10A subsequent targeted v1 recovery, 214 each, isolated analysis and cleanup|PASS operator-witnessed|Proves that selection. Six subsequent reported captures are outside it. No monthly recovery claim|
|Archive and service health, permissions, real capacity and timing settings|PASS reported at inspection|Prove sustained load, timing and quiet locks on the actual day|
|Exact producer and fallback interoperability, V render, M source, upgrade, calendar, copy and failure tests|PASS offline|Reconstruct independently at approved preflight|
|Four successive encrypted stage proofs, corruption and interrupted publication|PASS prior synthetic scope|Only future exact stage receipts authorize progression|
|217 per model, active rollover, concurrent encrypted jobs, detached continuation, seasonal storage|PASS synthetic x86|No cgroup, cloud, production or native timing inference|
|QEMU ARM64/16 KiB, distinct IDs, monthly recovery|PASS function in tested guest, FAIL consistent timing margin|Wall-clock probe variability including timeout, one overload refusal. No change to deadline|
|Every successful fetch durable|FAIL by design|Require explicit owner acceptance of monitored best effort. Preserve every committed row|
|Native service limits, independent fixture, NVMe durability, loaded restart and recovery|BLOCKED|N0 through N3 and remaining separate-device gates|
|Daily schedule and outer arithmetic|PASS reported/static|Effective selector protection, actual durations and dispatch/alert behavior unresolved|
|Shared remote capacity, cold throughput, sustained job and restore margin|BLOCKED|Approved aggregate evidence and loaded trial where necessary|
|Production transition and expanded collection|BLOCKED|Remaining evidence, rights, retention, delivery and independent change decisions. No pending deployment|

## Reconciled production envelope

Reported snapshots of state, rounded where appropriate. No direct Pi, account, credential, production archive or cloud repository access by this study.

* Ready at age 54 s. Each model 217 reported, 214 in the verified selection, three additional, first retrieval age 640.59 h and latest retrieval/write age 2.82 h. Mean spacing ~2.95 h over 216 intervals. Zero flagged cadence gaps, zero writer drops since startup, no automatic restarts reported. This does not count failed sends or prove all opportunities arrived. At that instant only ~11 minutes remained to a nominal 3 h point interval. Never schedule work from that stale observation. Distinct payloads, repeats, maxima of ingestion delays, unsignalled losses and latest exact recovery age remain unestablished.
* DB 1,998,848 B and WAL 564,472 B, combined 2,563,320 B (~0.48% of active cap). Lengths consistent with 488 × 4096 and 32 + 137 × 4120. Confirm actual page size on a verified detached restore. No live SQLite probe. Raspberry Pi 5, ARM64, kernel 6.18.60+rpt-rpi-2712, 16 KiB pages, Debian 13, Python 3.13.5, SQLite 3.46.1. NVMe ext4, storage roles on one device, 195.33 GiB free, ~14.9M inodes. Shared IO contention remains possible.
* RAM total 4,142,032 KiB, available 1,230,032 KiB, swap 2,097,136 KiB of which 1,285,808 KiB free. Backup peak ~683 MiB, uncapped CPU and memory, inactive between successful jobs. A concurrent recurrence could consume much of ~1,201 MiB available. Peaks have different lifetimes. Do not subtract them as a sustained guarantee. Sample pressure, swap, throttling and cgroup memory including file cache.
* Mountain active/enabled, ~30.5 MiB current / 34.6 peak, high/max 96/160 MiB, CPU 50%, weight 25, tasks 32, file 32 MiB, stop 40 s. Writer active/enabled, ~12.5/18.8 MiB, high/max 32/64 MiB, CPU 20%, weight 10, tasks 4, file 512 MiB, stop 10 s. Both strict filesystem and no new privileges. App uses INET/INET6/UNIX, writer private network and UNIX only. Kernel datagram setting 512. No measured sustained M footprint yet. Snapshot helpers run outside the four-task writer.
* Reported regular private release and backup locks with no visible holder, private writer lock held and socket present, all 0600. No reservation follows. Daily overnight local job, enabled active trigger, expected mapping and failure alert, previous success. Actual private schedule governs. The runbook's older 30-minute cadence assumption is obsolete. Service start timeout is 30 minutes. Callout 300 s, other reserve 150 s, wrapper 900 s, service stop 90 s. [Timing analysis](capacity.md) separates configured limits from measured execution.

No persistent scratch, remote operation or implementation change is required by this report itself. Proposed tests and thresholds require review. Expanded collection can start on natural cycles within one to two days **after** prerequisites and approval if timing fits and individual recoveries pass. Do not promise that interval for unresolved hardware qualification.
