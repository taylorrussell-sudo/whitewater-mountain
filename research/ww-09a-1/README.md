# WW-09A.1 • Direct monthly qualification • 30 December 2026

**Keep production v1 collecting. Qualify direct monthly v2 for the next approved window.** The existing implementation crossed all four recovery gates in one continuous synthetic rehearsal. No production code correction was required for that path. The outstanding decisions are native host and backup fit, operator continuity and rights evidence, and explicit authorization. Skipping the paused checkpoint or either intermediate capture stage would lose the proof that made this result possible.

[Test summaries](tests.json) · [Reproduction](reproduce.md) · [Measured costs](capacity.md) · [Read-only operator sheet](preflight.md) · [Commissioning and rollback](commission.md) · [Prior WW-09A](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/e801e873d617c9d3ebf93087c5e2f745b62ca421/research/ww-09a-archive)

## Release selection

Fetched main **e553207b3b7eb48605aac194374d732154bb76dc** and research **e801e873d617c9d3ebf93087c5e2f745b62ca421** independently. The latter adds research only to the same base. PR #45 added WW-08A.1 offline study work, #44 merged v0.7.1 at f7430574225d2b85c38c44638415ca8de1294c35 and #43 merged v0.7.0 at 481401899a6d2604eb058b3e0f75baf20e6358a5. The operator's December 30 installed identities below supersede both application merge references and earlier handoffs. HA integration 0.3.0/Core 2026.10.2, matched recovery, 214 each, UUID continuity, daily encrypted backup and no pending upgrade are operator reports. There was no host inspection.

| Component | Immutable selection | Evidence / boundary |
|---|---|---|
| Finalized application, keep | 55bc4b5ce914e42fd554a6e4f5c9a230eef8bb65 | 0.7.1. Real Collector, in-memory fetch substitutes and real nonblocking socket to both writers |
| Application fallback | 9d991908c9292e72c94ab619a7cc8f55209aff40 | 0.7.0. Same source ABI, core to both writers including after stage 3. Only dashboard JS and version differ within mountain_service |
| Current independent writer, System and original recovery | 6f99edd726585a3a8de4254bbc2ab0b97497cb21 | 0.5.1. WMFA 0x574D4641, SQLite 4096, schema and point contract 1. Never send expanded records to this writer |
| Original adapter reference | 8046ce791ff8e10f62b792d1dbda3ebd301c7a4a | Last adapter change at v1 pin. Identical bytes there. Current adapter reproduced the old pinned script byte-for-byte on the same synthetic anchors. Actual installed provenance and fingerprints pending |
| Permanent upgrade utility, keep | 1724982bb75d56945974917da0bad5a0eb4ce558 | upgrade.py identical to proposed tool tree. Wrapper and protected installation are separate checks |
| Proposed archive release and maintenance set | **e553207b3b7eb48605aac194374d732154bb76dc** | 0.7.1. Writer, archive_system, archive_install, verifier, archive_migrate.py, archive_adapter.py, upgrade.py and unit template from this tree. Only the installed v1 unit's working directory and writer command are rendered for monthly. No new dashboard deployment |

PR #34 single-file b19152af8fe30a076440e98e8240180fc4752971 is comparison only. PR #35 monthly 82dcf89bac7e6c28c7849d3cb317243f9271de23 reports 0.5.3. PR #36 2821239c63af1270f97a49cd1a8510d35936d079 added infrastructure evidence. Reviewed archive modules and maintenance tools match #35 on main. Collector HTTP response handling did evolve. Select the tested main SHA because its **whole staged runtime** matches the finalized application and its archive components match the monthly reference. Keep separate release directories and record independent IDs. Never stage the research branch as a release.

[GitRelease evidence](pins.json) includes tree digests over index.html, mountain_service and poc and SHA-256 of proposed tool files. Both producer pins and the monthly candidate report base ABI 1, read schemas 1/2, produce handoffs 1/2, schema 2 accepting both, backup contract 2, catalog 1 and staged acceptance 1. [Original interoperability test reruns](repeat.py) each preserved the two legacy rows, appended three expanded records and two core reversions. Status negotiation for expansion also requires a matching runtime, UUID, fresh ready report (≤120 s), private owner/mode and current socket device/inode.

## PASS / FAIL / BLOCKED

| Gate | Finding | Consequence |
|---|---|---|
| Exact source, wire and tools | PASS | Both frozen producers, pinned v1 and selected monthly source tested. No inference of installed byte equality |
| Committed history and direct publication | PASS on synthetic filesystem | Ten scale copies, complete parity and independent prefix comparisons. Retry before and after rename exercised |
| Calendar and continuity semantics | PASS | UTC seals, repeat/tie and late ordering, leap day, historic fold/spring and current Nelson rules |
| Four encrypted stages | PASS on local x86 | Five distinct IDs including v1 in the same repository. Full configuration and archive restore, semantic checks and detached writer continuation |
| Substitution, corruption, interruption | PASS for tested faults | Expected failures held proofs or refused damaged copies. Power durability still needs hardware |
| ARM64/16 KiB | PASS for emulated data tests | 12 monthly/acceptance tests passed under QEMU with wall timers |
| Cross-UID recovery | FAIL with emulated wall timing, PASS for function with virtual clock | Guest release version probe exceeded 15 s. Unchanged privileged single-file test passed under instruction-counted time. No time-limit changes or Pi timing claim |
| All successful fetches committed | FAIL | An unavailable socket, saturation or crash can lose uncommitted captures. Require explicit best-effort acceptance |
| Native monthly cross-UID, power, service and load fit | BLOCKED | Isolated matching Pi fixture required. No actual NVMe, systemd cgroup or power result |
| Quota, selector, timer and backend fit | BLOCKED | Exact private receipts, bounds, protected IDs, local and remote runway unknown |
| Production activation | BLOCKED | Redacted inspection, approved scratch proof, isolated qualification, permissions and explicit change decisions pending |

## What crossed the boundary

[Transition data](transition.json) from x86 Debian trixie. An exact pinned v1 process received core offers from both frozen applications. Its encrypted checkpoint held 214 sightings per model. Another pair arrived **after** that recovery check. The migration tool quiesced the synthetic writer, sealed 430, audited the encrypted predecessor prefix and published by same-volume directory rename. Prepare took 20.95 s, cutover 18.05 s, logical staged and candidate files 4,205,331 B. The entire exercise including repeated scratch starts, independent restores and rollback took 292.95 s (10.56 parent + 80.16 child CPU seconds). These are loaded laboratory observations with simulated service management. They do not time the actual household interruption.

| Proof | Handoff 1 / 2 rows | Archive files selected | Four-category job s | Separate verify s | Detached continuation |
|---|---:|---:|---:|---:|---|
| Current v1 | 428 / 0 | 2 | 9.26 | included in prepare | Live fixture advanced to 430 |
| 0 paused | 430 / 0 | 4 | 14.46 | 12.95 | Core on isolated restored copy only |
| 1 core | 432 / 0 | 4 | 17.43 | 17.75 | Core |
| 2 core + profile | 434 / 1 | 4 | 8.18 | 14.65 | Core + profile |
| 3 expanded + profile | 434 / 4 | 4 | 18.16 | 30.59 | Expanded + profile |

Each job staged the relative System category and absolute archive paths through the actual patched shell fixture with inherited lock. The independent migration verifier selected the same full ID for both subtrees, checked runtime, recorded configuration, boot and opt-in fingerprints, modes, UID/GID, exact membership, active and sealed hashes, archive identity, source watermarks, complete audit, activation coverage and first/last replay. After proof the test started the corresponding CLI monthly writer against a separate restored copy, appended a fresh set, re-snapshotted and checked prefix equality. No observations from continuation copies re-entered the chain. After downshift the previous application added two core rows. Post-publication rollback retained monthly authority at ID 440 paused. The existing adapter tests also exercise a nonempty rollover, missing GFS, wrong UUID/pin/epoch, failed launched backup, failed routine and independent restore, retained prior proof, downshift during verification and refusal to roll back a missing published set to v1.

### Preservation argument and limits

Under the stable single-writer guard with no competing writer, clean SQLite sidecars and intact storage, [prepare_monthly](../../mountain_service/archive_migration.py) takes a standalone snapshot, changes only user_version on a second copy, compares ordered identity, every hash and compressed payload, and every sighting column including ID, source, retrieval and ingestion microseconds, revision and gap. Unequal lengths fail too. The independent audit decodes and hashes revisions, validates DDL, identity, integrity and references, binds compressed bytes and sighting metadata in its digest and checks the older prefix by global ID. Rows are hashed in revision/retrieval/ID order, with ID preserving insertion order. The published layout has a sealed legacy segment and an empty successor above the last ID. Publication rechecks source, retained checkpoint, catalog and semantic audit. The full original, sealed final v1 and staged evidence survive. No inferred reconstruction, clean-up of the original, or operational single-file v2 phase.

[Fault tests](test_boundaries.py) deliberately remove only the final repeated sighting with no unique payload loss. Parity rejects it. Real SQLite SQLITE_FULL, simulated low staging space and ENOSPC, abrupt child exit during copy and on either side of catalog replacement preserve the prefix. Missing, byte-damaged, wrong-mode, stale or substituted artifacts fail receipt-bound checks. A self-consistent older set can be valid for its **own** receipt. External protected IDs, expected watermarks, pause boundaries and comparison to the last committed generation are essential. Corrupted sealed ciphertext passed basic repository metadata checks in the rerun but failed full recovery. This proves the tested invariants, not immunity to simultaneous loss of all copies, unauthorized changes, OS durability faults or destruction of later unsnapshotted writes.

### Calendar

Seal by UTC **ingestion** month, replay by retrieval then highest ID. An identical revision produces another sighting and may be stored anew in a different segment. A late December response ingested in January stays in January with its December retrieval. Tests include UTC 2026-12-31 → 2027-01-01, February 29 2028, March 1, a skipped month range and ties across seals. America/Vancouver had a repeated 01:30 in November 2025, sprang forward in March 2026 and remained UTC−07 in November 2026. The coming UTC year boundary is **17:00 December 31 in Nelson**. Construct local study endpoints first and retain UTC microseconds. Check host tzdata.

No evidentiary advantage from a calendar reset. Starting just before the boundary creates a short or empty first active segment and an immediate additional seal, including the possibility of rollover during activation. A quiet interval just after avoids that first collision. Prefer it if windows are otherwise equivalent. Do not wait for January if all gates pass earlier and the operation can finish cleanly before rollover. No exemption from the first post-seal restore.

## Delivery decision

The cache commits before an offer. Successful retrieval, queue admission, durable SQLite commit and verified encrypted recovery are four different milestones. v1 already has best-effort nonblocking datagrams. A mid-fetch socket disappearance reproduced one cache success and zero committed offers. A paused writer, backlog, lost socket or shutdown can lose queued data. Expanded readiness checks avoid sending incompatible frames but introduce another reason to decline a handoff. A monthly rollover can retain the currently pending frame while preparing, with later arrivals still subject to backlog. An intake pause adds exposure even when ordinary collection succeeds.

[Contention](contention.json) used a real separate writer with a 512 MiB file limit, 64 MiB **address-space** limit and an approximate 20 ms running / 80 ms stopped duty cycle. This does not reproduce cgroup memory, CPU bursts or systemd policy. Ten stress triples 150 ms apart overlapped a local encrypted backup. 18/30 committed, 12 refused. The snapshot independently recovered the first 431 sightings. A second deliberately stopped receiver admitted 11/30, refused 19, lost all 11 on kill, recovered all prior commits and took three fresh writes. Another undrained 128-frame trial refused 117. A held WAL reader caused a pause after 25 stress writes at 1,091,832 B, one lost opportunity and a 12 h gap. No estimate of field loss probability follows from these overload trials.

A quiet cutover can miss zero scheduled opportunities. For d positive hours, ideal scheduled exposure is up to 2×ceil(d/3) points plus ceil(d/6) profiles where enabled, **plus** pending/in-flight and manual/retry exposure. The observed cutover + paused job + verification subtotal was 45.46 s before real restart/lock overhead. Even a short stop can span both point opportunities. Until stage 3 each nominal day forgoes eight expanded opportunities per model, with four profiles per day before stage 2. A true outage has no bounded loss window.

Acceptable for household research **only with explicit tolerance for unknown or missed opportunities**. For each change privately record last per-source successful retrieval and committed ID, quiet interval, send failures, writer drops, next eligible due and first subsequent commit, receipt and gap bounds. Reconcile counts and watermarks before and after. Report known, possible and unobservable loss separately, including same-hour repeats and silence. Counters reset or clear. The ≥2-period gap flag misses shorter losses. Never fill from later forecasts. If complete delivery is required, hold. A small separate option is an offline reconciliation report over already authorized status samples, scheduler summaries and detached watermarks. It could flag more gaps without an ABI, writer, recovery or retention change. It cannot recover a lost frame or establish an acknowledgement. Durable delivery is a separate decision.

## Fields and downstream meaning

Checked [prior bounded responses](../forecast-archive-expansion/production.md#provider-qualification), [field definitions](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/e801e873d617c9d3ebf93087c5e2f745b62ca421/research/ww-09a-archive/fields.md), [collector](../../mountain_service/collect.py), [contract](../../mountain_service/archive_format.py), [forecast intelligence](../forecast-intelligence-phase-1/archive.md), [WW-08A](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/30fec8003189371b0face436b819e22eb5ec50df/research/ww-08a-season-calibration) and [WW-08A.1](../../analysis/snowstudy/contract.md). No new contact or terms validation. Before either opt-in confirm private retention including encrypted recovery and attribution for Open-Meteo with ECMWF, ECCC and NOAA NCEP as applicable, plus shared quota and permissions. No humidity or direction dependency emerged.

| Same response | Delivered units and support |
|---|---|
| snowfall | cm fresh depth in preceding hour, processed nominal 7:1. Never invert to water |
| temperature_2m, wind_speed_10m | °C, km/h instantaneous at valid endpoint |
| precipitation, snowfall_water_equivalent, rain | mm water in preceding hour, respectively all-phase, supplied solid and rain. No closure assumption or forced mass correction |
| wet_bulb_temperature_2m | °C instantaneous diagnostic |
| gfs025 | 72 hourly Lodge nearest-grid columns, elevation=nan, instantaneous °C and geopotential m or meter, 17 hPa levels from 1000 to 700 by 25 then 650/600/550/500. Preserve terrain, original values, masks, nulls and usable no-crossing cases |

Keep ecmwf_ifs 170 and gem_hrdps_continental 48 hourly slots at Lodge and Nelson. December 8 extras returned 170 and 40 numeric respectively at each site, eight HRDPS trailing nulls. Hourly bins end at t, support (t−1h,t]. Model initialization and publication times remain unknown. Same sites, cadence, point calls and existing GFS response reuse. Prior scorer estimates 20 calls/45.6 units nominal and 38/90 with six additional sets. Preserve existing request budgets, fallback, waits, source credit and stop conditions. Defer humidity and direction. Coverage acceptance does not establish a complete overnight window, independent board interval or skill. Keep actual cutoff clocks, water absent on legacy records, zeros distinct from holes and any analysis separate. No WW-10A files changed.

## Decision sequence

Authorize [Part A only](preflight.md) first. Run the separate disposable native fixture and private recovery review before any change. After all gates pass, commission in one controlled sequence with four distinct recoveries. With prompt approved backup jobs, budget up to nine nominal hours of natural waiting to enable expanded points and another six to complete proof, plus actual operation times. Calendar phasing, backups and missing observations can extend this. Neither production nor retention changes are authorized here.
