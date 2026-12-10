# Whitewater Mountain v0.6.0 candidate

> The proposed environment keys below were superseded during independent review. See the [pinned upgrade activation correction](2026-12-10_1002_v0-6-0-upgrade-activation.md) for the verified procedure.

Completed 2026-12-10T09:30:09-07:00 (America/Vancouver).

**Objective.** Deliver one private-household application candidate with official avalanche guidance, matched snowfall and a shared Atmospheric dialog.

**Review.** Draft [PR #40](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/40) from `feature/v0.6.0-mountain-guidance` to `main`. Implementation commit `e3b6a6c27875be6f81360526cb7067b0db316eae` is based on main `f55c54146abc0e351d83be1d9ee69e9e17ffacd3`. Production remains on the owner-accepted v0.5.3 pin `04f1b68b1f3c36e91571a2a0674195e0703ea527`. Candidate status is proposed and published for review. Merge, deployment and physical acceptance await owner approval.

**Changes.** Weather & Avalanche has Lodge point ratings, problems/aspects, confidence, discussion and optional Sherpa enlargement. Expert weather for the Kootenays and South Rockies opens the provider site. Overview emphasizes the reported snow and forecast through the assumed 9 a.m. opening, with a seven-day IFS outlook. Forecast compares complete identical windows, flags spreads of at least 5 cm and labels IFS-only extended guidance. Overview and Forecast share Atmospheric detail using derived GFS crossings and sampled intervals with measured station context. [Screenshots and candidate notes](../review/v0.6.0/README.md)

**Verification.** Chromium 48 passed. Service 76 passed and 3 skipped. Upgrader/adapter 42 passed and 5 skipped. Skips cover optional Restic, Nginx and isolated root recovery. The candidate staged successfully using the permanent upgrade utility. The independent writer at `6f99edd726585a3a8de4254bbc2ab0b97497cb21` recorded and replayed both synthetic point sources using the v1 schema. [Commands and results](../review/v0.6.0/README.md#verification)

**Configuration and recovery.** The bulletin and Sherpa require independent private activation via `MOUNTAIN_AVCAN_BULLETIN=1` and `MOUNTAIN_AVCAN_SHERPA=1`. Content lives only in bounded process memory. Validate existing ingress no-store and nonbuffered forwarding before enabling. Continue the approved Calendar exchange and pin the existing v1 archive writer. No durable provider files, new model collection, backup change, migration or monthly commissioning are required. Roll back the Mountain release and its approved environment using the permanent utility and the v0.5.3 pin. [Source contract and caps](../review/v0.6.0/source-qualification.md) · [Private activation](../review/v0.6.0/README.md#private-activation-and-recovery-impact)

**Open review.** No documented regional expert or numerical API was found. The Sherpa cycle is expected from the official URL and file metadata, and the chart stamp is authoritative. Watch future publication and verify the app in the installed wall frame before acceptance. Keep the Whitewater station clock confirmation and unqualified surface 0°C estimate off. Preserve existing backup and recovery approvals.
