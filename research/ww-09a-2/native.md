# Native gate N • for operator review only

**Not run on the Pi. No deployment authority.** The smallest next experiment is N0 alone. It times the exact cross-identity version subprocess with the unchanged 15 s timeout. It needs no SQLite input or Restic. Ask separately for N1–N3, including their temporary storage and bounded workload. Keep the installed services, live database and WAL, real socket, provider clients, backup job, repository, accounts, network and timers entirely outside the experiment. Do not install packages, create accounts, reboot, fill a disk, disable controls or run a fault injector on a shared host.

## Preflight without repeating Part A

1. Carry forward the [reported matches](README.md). Ask only for changes since inspection. On drift, stop and recheck affected evidence privately. Refresh *volatile* gates immediately before each step using already approved status and systemd metrics only. Require v1 ready/fresh, no incident, pending work, upgrade or recovery, healthy timer and no job running or imminent. No archive commands, opening SQLite or lock probing by taking production locks. Do not start near a scheduled collection, backup, update or UTC seal. Reserve a clear 15 min for N0–N1 and 45 min for each large trial, stop before the window closes.
2. Confirm locally installed Python, SQLite, systemd, Restic version/repository-v2 capability and executable integrity. Use preinstalled tools only. N0 can proceed without Restic. Check the effective datagram ceiling in the fixture writer network namespace before load. A host value of 512 need not carry into PrivateNetwork. Do not change either value. Require the reported ARM64/16 KiB kernel, ext4 NVMe, real wall clock, 4096-byte SQLite, same device for scratch and stage, clean mounts and an unused non-login numeric UID/GID 59001 with no existing processes, groups, ACLs or files accessible through the mount set. Never reuse a service identity. If prerequisites cannot be verified, hold for a separate matching fixture.
3. Proposed admission margins, subject to review. Observe ≥10 min of ordinary load, ≥1 GiB MemAvailable throughout, ≥1 GiB swap free with no sustained swap-in/out, no OOM, material PSI stalls or thermal throttling, ≥8 GiB free **after** ordinary household reserve and ≥100k inodes free. The single inspection is insufficient. New scratch high-water limit 2 GiB including the local encrypted fixture, separate 1 GiB allowance for a minimal root. Monitor every second. Stop test units only on any production health change, a job becoming due, MemAvailable below 768 MiB, sustained pressure, growing swap use, local reserve breach, mount drift, quota event, deadline or unexpected result. Do not add simultaneous household load for a test. Repeat under naturally representative safe load.

## Build away from the Pi

Use the [offline instructions](lab.md). Build exactly **one** package at a time in a fresh private directory. The builder stages the approved runtime through GitRelease and uses only fixed synthetic frames. Baseline includes a 434-sighting DB, two larger cases carry precomputed monthly sets. The epoch is January 2026 to force a startup seal at the real current date. Never set the host clock. UUIDs vary. The artificial gap to the new ingest month and repeated late inputs test mechanics only. Do not use them as commissioning coverage.

* Independently verify the Git commits and the staged release digest against [prior pins](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/a994b9a058afddeb4401214f043b033bf69889de/research/ww-09a-1/pins.json). Review the exact harness, imports, version command and Restic invocation before granting any privilege. Compare upgrade.py and every executable byte against trusted pinned source outside the supplied package. For N0 use the probe-only build. It includes only the pin directory, upgrade.py, exercise.py and synthetic-only marker. No generator, checkout, .git, helper shell, guest init, external config, key or real data enters the root.
* Generate an exhaustive sorted relative filename/size/SHA-256 manifest on the trusted builder, deliver its digest independently, then verify the full set after staging and before every privileged step. Reject extra members, symlinks, special files, hard links, writable ancestors and unexpected owners. Never execute transferred setup instructions as root. An untrusted archive and a hash transported with it are insufficient. Operator controls the root and all unit definitions. No arbitrary command or input path is accepted by the exercise.
* Operator creates a fresh root-owned 0700 directory under a trusted NVMe parent. Inside, create **R**, an empty root-owned 0755 systemd RootDirectory. Keep the outer directory 0700. Populate only trusted OS interpreter and dependencies from the installed system, with original loader paths, Python 3.13 stdlib and extensions, time zone files, and for N1+ the installed Restic binary and dependencies. Preserve the trusted OS links for /usr/bin/python3 and the dynamic loader. Check dependency closure on the trusted binaries before use. No site additions, host /etc, /home, /opt, /run, sockets, host device tree or host writable binds. Use minimal synthetic passwd/group entries for root and 59001 only, no shell access, empty private tmp/run and API mount points. Recheck this root is empty of credentials. Use copies, never hard links. Missing libraries or sandbox incompatibility mean stop.
* Copy verified package contents as regular root-owned files to **R/wwlab**, directories 0755 and files 0644, mounted read-only by the unit. Make two empty leaf directories **R/wwlab/writer** 0700 owned by 59001:59001 and **R/wwlab/backup** 0700 root:root. These are the only persistent writable paths inside the test. Keep R canonical, local, unique and free of nested mounts. No production StateDirectory. Exclude only these two controlled scratch trees when rechecking the immutable package manifest. Use /wwlab paths **inside this root only**. The lab relocates archive_install.RUNTIME_ROOT in memory for synthetic configuration. No installed path is rewritten.

## Reviewed transient unit recipe

Example Bash arrays for the operator **after** independent approval. No launcher from the checkout runs as host root. A qualified administrator must set R to the verified root, choose a fresh unique unit prefix T beginning with ww09lab- and verify no name collisions. Use a clean administrative environment. Never import credentials, environment files or production service settings. Verify installed systemd supports every property, including PrivatePIDs, before executing. Inspect the sandbox on an inert interpreter command first. Require inaccessible host paths and sockets, no external address families, correct UIDs, mounts, no supplementary groups, no service manager socket, empty capabilities for the writer. No fallback to a bare shell, sudo inside the fixture or reduced sandbox. Verify the test process cannot see the host service manager, user homes or real archive mounts even through /proc. Use a new prefix per run and do not reuse it on failure.

```bash
# Supply operator-verified R and T locally, fail closed on unsafe names.
[[ ${R:-} = /* && ${R:-} != / && ${T:-} =~ ^ww09lab-[a-z0-9]{12,32}$ ]] || exit 1
pin=e553207b3b7eb48605aac194374d732154bb76dc
base=(systemd-run --wait --pipe --collect --service-type=exec
  -p "RootDirectory=${R:?}" -p WorkingDirectory=/wwlab
  -p PrivateNetwork=yes -p RestrictAddressFamilies=AF_UNIX -p NoNewPrivileges=yes
  -p ProtectSystem=strict -p ProtectHome=yes -p PrivateTmp=yes -p PrivateDevices=yes
  -p PrivatePIDs=yes -p ProtectProc=invisible -p ProtectControlGroups=yes
  -p ProtectKernelModules=yes -p ProtectKernelTunables=yes -p RestrictSUIDSGID=yes
  -p RestrictNamespaces=yes -p ProtectKernelLogs=yes -p UMask=0077
  -p Restart=no -p KillMode=control-group -p CPUAccounting=yes -p MemoryAccounting=yes
  -p MemorySwapMax=0 -p LimitCORE=0 -p TimeoutStopSec=10s)
broker=(-p User=0 -p Group=0 -p TasksMax=32 -p MemoryHigh=192M -p MemoryMax=256M
  -p CPUQuota=100% -p CPUWeight=10 -p RuntimeMaxSec=750s
  -p 'CapabilityBoundingSet=CAP_CHOWN CAP_DAC_OVERRIDE CAP_FOWNER CAP_SETUID CAP_SETGID CAP_KILL')
worker=(-p User=59001 -p Group=59001 -p CapabilityBoundingSet=
  -p ReadWritePaths=+/wwlab/writer -p CPUWeight=25 -p CPUQuota=50%
  -p TasksMax=32 -p MemoryHigh=96M -p MemoryMax=160M -p RuntimeMaxSec=900s)
exercise=(/usr/bin/python3 -IB /wwlab/exercise.py)
"${base[@]}" --unit="${T:?}-probe" "${broker[@]}" -- "${exercise[@]}" probe
```

**N0.** Only the probe above. Repeat three times with unique suffixes, once cold as available and once with ordinary load. Do not flush host caches. The approved broker invokes upgrade.run with dropped groups and UID/GID, /usr/bin/python3 -EsB -m mountain_service --version and the actual timeout. No Git execution in this root. Require exact 0.7.1, three successes, maximum subprocess **≤10 s** for margin. Any timeout or higher maximum blocks escalation. Record process CPU, child peak RSS and service cgroup results. Clean up if N0 alone was approved.

**N1.** Fresh full baseline root. N2/N3 repeat this sequence in separate new roots only after prior review. The broker holds only the capabilities needed to change ownership, traverse the private synthetic source, drop identity and terminate children. No global administrator shell in the root. Use an interactive, supervised sequence. Check each exit, JSON result and resource gate before continuing, including both background exits. Keep a second local terminal ready to stop only the recorded fixture units. The commands below are separate checkpoints.

```bash
io=(-p 'ReadWritePaths=+/wwlab/writer +/wwlab/backup')
"${base[@]}" --unit="$T-init" "${worker[@]}" -- "${exercise[@]}" init
writer=(-p User=59001 -p Group=59001 -p CapabilityBoundingSet=
  -p ReadWritePaths=+/wwlab/writer -p "WorkingDirectory=/wwlab/$pin"
  -p CPUQuota=20% -p CPUWeight=10 -p MemoryHigh=32M -p MemoryMax=64M
  -p TasksMax=4 -p LimitFSIZE=512M -p RuntimeMaxSec=600s)
"${base[@]}" --unit="$T-writer" "${writer[@]}" -- /usr/bin/python3 -EsB \
  -m mountain_service.forecast_archive writer /wwlab/writer/monthly/forecast-archive.catalog.json \
  --schema 2 --runtime-commit "$pin" &
writer_wait=$!
# Verify the recorded unit identity and effective limits, then time first commit.
"${base[@]}" --unit="$T-first" "${worker[@]}" -p LimitFSIZE=32M -- "${exercise[@]}" first
# Run concurrently and require overlapping intervals.
"${base[@]}" --unit="$T-load" "${worker[@]}" -p LimitFSIZE=32M -- "${exercise[@]}" load &
load_wait=$!
"${base[@]}" --unit="$T-backup" "${broker[@]}" "${io[@]}" -- "${exercise[@]}" backup
wait "$load_wait"
# Only after confirming 30 committed. Verify exact transient name and invocation before stop.
time systemctl stop "$T-writer.service"
wait "$writer_wait"
"${base[@]}" --unit="$T-final" "${broker[@]}" "${io[@]}" -- "${exercise[@]}" final
"${base[@]}" --unit="$T-finish" "${worker[@]}" -- "${exercise[@]}" finish
```

* Monitor unit CPUUsageNSec, MemoryCurrent/Peak, TasksCurrent, result, stop timestamps, cgroup cpu.stat (throttling) and memory.events (high/max/OOM) while present. Collect the systemd-run exit summary before transient collection. Separately time start through first, backup, stop and final. Sample synthetic stage, WAL, free bytes and inode low water. Capture only aggregates. CPU throttling under quota is expected. Investigate repeated high events, fail on max/OOM, swap pressure or unhealthy services. Require writer peak <48 MiB, no sustained high pressure or failed fork, helper under its own cap, status ready ≤10 s, no queue refusal, drain after pacing <5 s, stop ≤7 s, no forced kill, no residual WAL, 4096-byte pages and all checks. A missed overlap requires a fresh run with aligned launch. The backup includes local init before its measured callout. Correlate traffic with actual snapshot or encryption work. Never increase traffic on the shared host to force a race.
* N1 measures direct copy/validation of 434 committed rows. Require <120 s baseline preparation, stage within 60/75 s, callout and separate targeted recovery each ≤180 s local, any semantic audit ≤480 s, plus [backend timing](capacity.md) separately. Time the internal stage via scoped process timings or conservatively use the whole callout as an upper bound. No timeout adjustments. Verify two distinct verified snapshots, exact owner/mode and membership, simulated configuration and recovered source watermarks, immutable prefix and UUID, integrity, seal successor and restored reopen. Final deliberately withholds **fixture** configuration. One archive failure (exit 3 inside backup) after two successes is mandatory. Expect the synthetic base-only warning, unchanged last good proof and no leaked stage. Final restored ID must advance to **465** on a detached copy. The sender waits for committed rows before stop. SIGTERM alone has no drain guarantee.
* **N2** uses month, high 31-day active, 1,612 starting rows and 1,643 after detached continuation. **N3** uses season, high 120 days, 4,994 → 5,025. Prebuilt monthly inputs measure native startup seal and multi-segment recovery, not large v1 migration. Recheck admission before each. Include a loaded probe during an N2 backup with a unique unit suffix if safe. Bound new per-job approvals and stop on first anomaly.
* On any failure record step and redacted counts only. Stop just this invocation's transient units, wait for all cgroups to be empty, verify no child, lock holder, socket listener or mount remains. Preserve failed scratch privately for review until safe disposal is authorized. On success remove only the unique disposable directory after checking device, inode, marker and ownership, with no mount traversal or followed links. Verify directory absent, usage returned, no fixture unit/process/account or timer persists, no unexpected service restart or health change. No real lock, snapshot, account or alert action.

**Scope limit.** Unit recipes require operator validation. This does not replace the [separate hardware procedure](../../deploy/pi/forecast-archive-monthly.md#2-read-only-pi-preflight-and-isolated-qualification). N0–3 reduce uncertainty without a production experiment. Near-cap rollover, destructive crash/power/reboot, disk exhaustion, kernel queue pressure, full job and startup policy tests belong on a separate disposable matching device. Reuse prior failure fixtures and pinned reconstruction there. Retain those gates unless the owner explicitly approves a revised qualification scope with documented residual risk. No reason to wait a whole calendar month if isolated rollover is witnessed and the first production seal has a named follow-up.
