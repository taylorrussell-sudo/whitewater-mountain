# 2026-12-28 · Whitewater Mountain research handoff

Completed 2026-12-28T08:48:17-07:00 (America/Vancouver). WW-02, WW-03, WW-04, WW-06A. Design and qualification for v0.7.0.

**Repository** · taylorrussell-sudo/whitewater-mountain, branch `codex/ww-02-03-04-06a-v070-design`, substantive study `3556dfcb9cd930b02aecb3cf77b93380d1371a27` from verified main `d114cfc567e660edf4edf35c2a7982280dad5a2c`. The follow-up commit adds this dated handoff. No PR, merge, Pages publication, infrastructure or production changes. Only `research/ww-02-03-04-06a-v070-design/` is in scope. This handoff stays here per the research-only request.

**Review** · Start with the [visual index](VISUALS.md) and [executive recommendation](README.md). Compare the three top decisions, the overnight and split examples, station lag and the phone layout. The study uses repository synthetic artwork and artificial measurements. [Design decisions](DESIGN.md) and [release gates](COMPATIBILITY.md) are proposals. No new permissions, capture, retention, station offset assumption, operational diagnostics publication or archive dependency.

**Evidence** · [238 checks passed, zero failed, one privileged drill skipped](TESTS.md), plus baseline characterization and 190 Overview cases on Debian x86-64 Chromium. Source and tests for the exact infrastructure PR head were accessible. Real v0.6.0 served-byte checks and synthetic card/bridge smoke passed. A final v0.7.0 tuple cannot exist until the real application is frozen. Physical wall, live HA sessions, iOS, guest launcher, signed sensor clocks, recovery from household backups, forecast skill and five-second human performance remain unverified.

**Priority** · Advancing station labels can stay stale at every retrieval. Preserve individual status and distinguish retrieval from observation age. [Pairing](STATIONS.md) uses Lodge and Nelson independently of Summit. [Same-cycle PNG recovery](RELIABILITY.md) needs explicit byte revalidation and decode with generation checks. Preserve the official guidance transport and provider limits.

**Recovery and next decision** · Discard the research branch to decline the design. Nothing running needs rollback. Owner approval is required for revised primary alert and display rules, timeline emphasis and external viewing fallback, then separately for application and critical host changes. Freeze candidate, qualify and recover dual host with v0.6.0 first, then authorize integrated acceptance. Reverse application first while the host still understands both. Preserve the independent writer and paired recovery evidence.
