# Whitewater Mountain · Forecast Intelligence Phase 1

Completed at `2026-12-03T12:30:10-07:00` (America/Vancouver). The objective was to qualify historical forecasts and observations and design a durable archive from the existing private collector.

## Repository and status

- Branch `research/forecast-intelligence-phase-1`, based directly on production v0.5.0 commit `907683f95a37a648406d5ee1d3ca3001e66c3100`. Research evidence commit `76835421b15bb8155af4cb1d1d6a597939f5df2d`. [Draft PR #20](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/20)
- Documentation committed and available for review. Production v0.5.0 remains pending physical acceptance. No merge, deployment, provider configuration change, subscription, continuous collection, migration or backup-script change was made.

## Evidence and design

- Single Runs returned IFS HRES at the documented March 14, 2024 boundary and HRDPS Continental by July 1, 2026. Early April HRDPS runs failed. Previous Runs lead coverage varied by model, variable and date. The live capture cannot assign exact model initialization from the forecast responses. The design uses retrieval for prospective as-of replay. The 1,950 m plot coordinates are provisional. [Forecast evidence](../research/forecast-intelligence-phase-1/forecasts.md)
- Provincial files provide Southridge observations from sampled dates in 2001 and 2026. Electronic `NEW SNOW` is a snow-depth change. Avalanche Canada station API samples reached January 2026. PCIC station metadata worked and bounded observation downloads failed, including one throttle response. Whitewater's former historical routes now redirect to Conditions. Resort history, durable retention, and Avalanche Canada expert outlook feed and copying rights remain open. [Qualification matrix and evidence](../research/forecast-intelligence-phase-1/sources.md)
- Proposed a bounded sidecar writer consuming the existing successful IFS/HRDPS responses. The archive preserves normalized provider values with revisions and timestamps. It plans for 45–60 MiB/year on the scheduled pilot cadence and 80–100 MiB/year at the conservative manual-refresh bound. System backup would capture a checked online SQLite snapshot and manifest under the existing lock and enable exact selective restore. [Archive proposal](../research/forecast-intelligence-phase-1/archive.md)

## Verification and open decisions

- Anonymous, bounded provider requests ran on Codex Cloud. Forecast, station and publication timing evidence is documented with gaps and failed routes. All 17 existing service tests passed, including the active WAL backup/restore test for the existing cache. Relative Markdown links and the staged documentation diff were checked. The proposed writer, Restic integration and Pi recovery have yet to be implemented or exercised.
- Confirm approved duration and disk budgets, exact System paths and existing expiry limits. Develop and drill the disabled-by-default archive, including write and backup failure isolation. Once permissions and recovery pass, approve prospective IFS/HRDPS capture before studying model weights. Qualify other sources and backfill separately. Provider questions are documented for an authorized contact. [Staged plan](../research/forecast-intelligence-phase-1/archive.md#staged-implementation)
- The branch contains documentation only. Closing the draft abandons the proposal. Any future implementation, backup scope change, merge or deployment requires separate review and approval.
