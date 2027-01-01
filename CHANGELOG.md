# Changelog

## Proposed v0.8.0 · 2026-12-31

- Implement the approved six-card private Overview with a one-row week, whole-centimetre presentation, a separate atmospheric profile and compact camera controls.
- Show intact regional bulletin weather with conservative time navigation. Add separately opted-in visible demand, atomic eligibility and a bounded delay for known near-expiry editions. Preserve explicit views, provider limits and archive v1.
- [Visual and test evidence](review/ww-12a-2/README.md) · [Required HA renderer update and recovery](review/ww-12a-2/HOST.md). No activation.

## Proposed v0.7.2 · 2026-12-30

- Read the official regional bulletin weather from the snow card, selected opening, Forecast and Weather & Avalanche. Show issue, validity, version and Lodge timing. Keep expert wording independent of model agreement and avalanche danger.
- Suppress missing or ambiguous weather sections while retaining valid ratings. Reuse the existing private opt-in and shared request budget. MSC Surface Analysis remains external.
- [Synthetic review and separate activation gates](review/ww-11a-1/README.md)

## Proposed v0.7.1 · 2026-12-29

- Show whole centimetres with trace and threshold distinctions, a one-row phone outlook and a shared adaptive scale with a contextual 15 cm guide.
- Label the full 08:00–09:00 forecast in progress. Distinguish opening, fixed and rolling windows. Keep exact ranking and arithmetic.
- Compact mobile controls, separate timing from expandable coverage and methodology, clarify air and station guidance and identify GIFs in the embedded fallback.
- [Review and synthetic evidence](review/v0.7.1/README.md) · [Separate HA approval and external viewer dependency](review/v0.7.1/HOST.md)

## Proposed v0.7.0 · 2026-12-28

- Date Summit snowfall in Nelson and keep eligible earlier reports visible without a current powder badge. Suppress an incorrect forecast agreement claim when neither model covers the selected period.
- Separate Summit reports from Lodge overnight forecasts and dated skiing decisions. Retain significant remaining snow after 09:00. Use exact decimal thresholds, named model agreement and a common seven-day snow scale.
- Show sampled air, gaps, layers, dated temperature contrasts, station status and 48-hour progression. Preserve existing timing policy and provider limits.
- Coalesce weather resume reads, reject late responses and decode expiring Sherpa graphics in memory. Add user-initiated official time-lapse links.
- [Review evidence](review/v0.7.0/README.md) includes a pinned renderer contract and encrypted recovery requirements. Production activation is blocked pending separate host qualification.

## v0.6.0 · 2026-12-10

- Add Weather & Avalanche with opt-in Avalanche Canada Lodge point bulletins, official date/elevation ratings and issues, details for aspects, weather and confidence, plus an optional enlarged Sherpa meteogram. Link to the official expert forecast for Kootenays and South Rockies.
- Give reported snow and the matched Lodge forecast through the assumed 9 a.m. opening priority on Overview. Expose material model disagreement, seven-day context and the IFS-only extended powder window.
- Open one Atmospheric dialog from Overview and Forecast with derived GFS crossings, sampled coverage and attributed measured temperatures. Keep the surface-estimate clock gate disabled.
- Use independent guidance switches in the pinned upgrader’s existing collector argument plan. Verify transactional activation and rollback, private proxy forwarding and no-store delivery. Keep source schedules, archive ingestion protocol and durable state contracts intact. [Candidate review](review/v0.6.0/README.md)

## Atmospheric intelligence offline review · 2026-12-09

- Reuse GFS pressure coverage and crossing semantics to describe sampled warm and cold layers, gradients, inversions, gaps and terrain masks. Compare shared and separate detail layouts with independent synthetic station and point-forecast context. [Visual review](review/atmosphere/README.md)
- Document phase limitations, data dependencies and a combined integration order for regional snowpack, snowfall attribution and atmospheric guidance. [Roadmap](research/atmosphere/roadmap.md)

## Proposed offline snowfall attribution · 2026-12-09

- Add a read-only point-product snowfall ledger and same-cell control utilities, with a synthetic Forecast detail and wall/mobile review. Reconcile the published December Lodge event and document remaining exact-cycle, archive-field and fresh-snow observation gaps. [Research](research/snowfall-attribution/README.md) · [Prototype](review/snowfall-attribution/README.md)

## Monthly archive commissioning candidate · 2026-12-09

- Preserve complete routine recovery and add Restic policy-grouping, post-prune and corruption regressions for the monthly archive.
- Qualify transfer and resource budgets, extend proof of failed and interrupted acceptance, and consolidate the direct v1 commissioning procedure. [Qualification](research/forecast-archive-expansion/production-qualification.md)

## Monthly forecast archive development candidate · 2026-12-09

- Add monthly UTC sealing with stable SQLite paths, a checksummed catalog and indexed replay across intake months.
- Preserve the installed archive through an optional direct migration under the existing staged encrypted acceptance gates.
- Verify complete monthly inventory from each accepted System snapshot and qualify synthetic retention, pruning and capacity. [Development evidence](research/forecast-archive-expansion/monthly.md)

## Forecast archive v2 development candidate · 2026-12-08

- Retain original validated GFS pressure arrays and four additional IFS/HRDPS fields with separate default-off controls and the existing provider budgets.
- Add a dual-format writer and readers, version-stamped migration preserving historical rows, exact System pin verification and data-preserving interruption recovery.
- Enforce four sequential encrypted recovery gates and check usable model, site and variable coverage in the restored snapshot before accepting expansion.
- Compare actual encrypted Restic storage growth and benchmark full near-capacity semantic recovery on synthetic archives. Keep dashboard acceptance, archive cutover and production recovery separate. [Development evidence](research/forecast-archive-expansion/production.md)

## Forecast archive expansion prototype · 2026-12-08

- Exercise lossless GFS profile retention, optional IFS/HRDPS variables, version-gated SQLite copies and local encrypted recovery using synthetic fixtures. Document capacity and separate activation gates. [Offline prototype](research/forecast-archive-expansion/README.md)

## Regional snowpack and forecast intelligence research · 2026-12-08

- Qualify Redfish Creek depth and SWE for offline climatology and prior-season comparisons. Add matched snowfall amount/phase diagnostics, native HRDPS and WEonG evidence, an archive coverage assessment and future dashboard recommendations. [Research](research/regional-snowpack-forecast-intelligence/README.md)

## v0.5.3 release candidate · 2026-12-08

- Put Whitewater's reported overnight snow, last 24 hours and base depth alongside a separate Lodge forecast through the next assumed 9 a.m. opening. Use complete future hours from 4 p.m. onward in Nelson civil time.
- Compare IFS and HRDPS in Forecast over matching before-lifts and next 24, 48 and 72 hour windows. Identify single-model coverage and missing totals. Keep the seven-day IFS series and peak rolling 24-hour alert in Forecast.
- Highlight GFS freezing elevations and shade below the lowest usable sample. Keep multiple crossings and distinguish unbracketed, insufficient, stale and unavailable guidance. Keep the Whitewater surface-estimate clock gate off.
- Add Nelson and Lodge 24-hour temperature traces with separate station markers and a measured Summit Top reading. Preserve the existing theme, webcam and deployment workflows. [Visual evidence and release checks](review/v0.5.3/README.md)

## Mountain forecast verification research · 2026-12-07

- Extend offline temperature studies to Redfish Creek and Southridge, add exact-hour valley comparisons and qualified snowfall interval scoring, and test compact HRDPS coverage and cycle provenance against native fields and existing GFS guidance. [Research and limits](research/mountain-verification/README.md)

## Nelson winter verification research · 2026-12-07

- Add bounded retrospective temperature verification with equal-weight and near-freezing scores, and a fixed-window observation edition workflow for repeating private archive analysis. Record coverage across two winters and regional mountain observation feasibility. [Winter results](research/winter-verification/README.md)

## Nelson verification and compact HRDPS research · 2026-12-07

- Add a standalone private archive-copy temperature verifier and synthetic cutoff checks. Record compact ECCC WCS qualification and separate Open-Meteo historical coverage and bias experiments. [Research and operator procedure](research/forecast-verification/README.md)

## Forecast intelligence research · 2026-12-06

- Assess the Whitewater station clocks, qualify Hall Creek for bounded private research, measure direct ECCC profile access and define an offline Nelson forecast verification pilot. [Research and acceptance criteria](research/forecast-intelligence-followup/README.md)

## v0.5.2 candidate

- Add a cache-only Surface 0°C estimate from Nelson CS, Lodge and Summit Top with a confirmed-clock opt-in. Prefer complete contemporaneous groups, preserve inversions and multiple crossings, and show sensitivity and station brackets.
- Describe GFS terrain masks and sampled coverage by valid hour. Preserve prior cached profiles and label missing, insufficient and stale guidance separately.
- Show Nelson on the mountain graphic, timestamp last-known station temperatures, round Overview snow displays to whole centimetres, and link to Avalanche Canada Mountain Weather and the Sherpa meteogram through the existing external-link controls.
- Record synthetic wall and phone verification and separately staged archive handoff compatibility. [Review evidence](review/v0.5.2/README.md)

## Avalanche Canada weather and freezing elevation research · 2026-12-04

- Document official sources, bounded comparisons, a station-based surface estimate, GFS coverage diagnostics and compact presentation options. [Research PR material](research/avalanche-canada-freezing-level/README.md)

## Wall layout and profile candidate

- Fit the primary wall tabs above the existing dock. Move hourly forecasts, extended analysis, source details and refresh outcomes into touch-accessible dialogs.
- Compare IFS and HRDPS lodge temperature, wind and snow windows side by side. Summarize powder timing without alert circles.
- Extend the elevation schematic down through the Nordic access-road area and Nelson and distinguish no detected crossing from an unavailable profile.

## Forecast archive installation adapter candidate

- Add a separately approved installer for the existing four-category Pi backup job. Verify the ordinary relative System layout and the forecast archive together at the empty and activated milestones.

## v0.5.1 forecast archive candidate

- Add a private, opt-in prospective forecast archive with as-of replay, revision and sighting history, and local health reporting.
- Stage a checked online SQLite snapshot and manifest for the existing encrypted System category. Document separate installation, recovery and rollback gates. [Archive evidence](review/forecast-intelligence-phase-2/README.md)

## v0.5.0 candidate

- Prioritize reported and forecast snow, integrate the seven-day outlook, and simplify the Whitewater station profile and Overview inversion indicators.
- Move weather detail to Forecast, preserve source status in Sources, and keep simulated avalanche ratings confined to the public demonstration.
- Navigate enlarged resort images by touch, keyboard, Previous and Next, or direct camera selection. Preserve the separate DriveBC view and selected-image checks.

## v0.4.2 (merged and deployed, owner reported)

- Follow the Home Assistant Home tab's effective theme through Russell Wall theme protocol v1. Keep the local selector available until trusted state arrives and restore it after the parent stops responding.
- Save the standalone theme choice per browser. Auto is the default and applies Light from 07:00 inclusive to 19:00 exclusive in browser-local time. [Wall integration](deploy/pi/home-assistant.md#wall-theme-synchronization)

## Deployment utility candidate

- Support the existing mixed-ownership Restic and Rclone context, the root-owned backup lock in a sticky directory, automatic System snapshot and path discovery, and bounded verification.
- Separate reviewed activation from physical acceptance and verified finalization. Journal pending deployments and allow scoped configuration changes with rollback. [Pi runbook](deploy/pi/README.md#one-command-activation-for-a-reviewed-release)

## v0.4.1 (merged and deployed, owner reported)

- Enable opt-in private display of all five official Whitewater stills under owner-confirmed verbal permission. Check the selected camera on entry, return, selection or manual refresh with a ten-minute per-camera interval. Preserve enlargement, last-good display, official links and simulation-only previews. [Provider findings](review/v0.4.1/whitewater-webcam-research.md)
- Handle dashboard return in the Home Assistant iframe, reserve dock clearance and retain touch scrolling, phone layouts and themes. Document touch-operated top-level browsing and return for separate kiosk review. [Wall and mobile previews](review/v0.4.1/README.md) · [Wall navigation proposal](deploy/pi/wall-external-viewing.md)
- Selectively verify Mountain configuration and the existing `release.txt` recovery record from a mixed Restic System snapshot. Preserve immutable staged releases, atomic activation, bounded rollback checks and the existing Home Assistant framing exception through the rollback window. [Pi runbook](deploy/pi/README.md)

## v0.4.0 (merged and deployed, owner reported)

- Add a selectable gallery for five Whitewater resort positions using original synthetic stills. Include enlarged viewing and labeled loading, stale and unavailable states. Preserve official camera shortcuts and the licensed DriveBC junction still.
- Add an optional fixture-only 15-minute browser refresh demo to the local preview. Recheck the five resort JPEGs and record why ordinary top-level viewing, direct image integration and provider page framing have different constraints. [Webcam assessment](review/v0.4.0/whitewater-webcam-research.md)
- Refine wall and phone layouts and clarify the hierarchy and status of reported snowfall, forecast powder and current conditions. Add a private fixture-only preview with paired screenshots and scenario instructions. [Visual review](review/v0.4.0/README.md)
- Add a Pi upgrade utility with pinned revision and version checks, staging and backup preflight, bounded health gates, release identification and automatic rollback. Exercise activation and rollback with scratch state and simulated services. [Pi runbook](deploy/pi/README.md#7-update-roll-back-or-remove)
- Keep the seven source integrations and their refresh budgets, the SQLite format, and the installed ingress and boot configuration compatible with v0.3.4.

## v0.3.4 (merged) — 2026-11-27

- Increase the standalone Nginx connection zone to 1 MiB for Raspberry Pi 5 ARM64 kernels with 16 KiB memory pages. Add a template regression and retain the development proxy smoke test.
- Offer a dedicated nftables table for the private LAN edge at priority `filter - 10`. Allow loopback and the configured LAN path, silently drop other traffic to the edge port, and order edge startup after the static firewall unit.
- Document DHCP reservations, bounded readiness probes, boot and reboot gates, secure ingress, upgrades that preserve installed configuration and state, rollback and a minimal encrypted configuration backup. [Pi runbook](deploy/pi/README.md)

## v0.3.3 (merged) — 2026-11-26

- Package a versioned Raspberry Pi install with dedicated systemd service and state, optional isolated household LAN and authenticated Tailscale Serve ingress, and explicit source opt-ins.
- Keep the API on loopback and validate exact approved browser origins for private proxy refresh. Add proxy smoke tests and bound service resources.
- Document preflight, staged acceptance, sanitized health checks, SQLite backup and restore, and release rollback. Keep the standalone simulation and simulated Pages preview. [Pi runbook](deploy/pi/README.md)

## Pre-v0.3.3 webcam review (proposed) — 2026-11-26

- Add a new-tab link to the official Whitewater gallery in the private Webcams tab. Retain the five individual resort image shortcuts and the licensed DriveBC junction view.
- Record browser policy, display terms, freshness and resource trade-offs for the four viewing options. [Webcam review](DATA_SOURCES.md#whitewater-webcam-integration-review-before-v033)

## v0.3.2.2 (proposed) — 2026-11-26

- Document the owner’s private household use decision and unresolved Whitewater site terms. Add opt-in numerical collection from the official snow report and mountain station tables, with two-hour and one-hour minimum request intervals.
- Populate reported 24-hour powder alerts, the seven-field snow report, lodge and summit conditions, and a timestamp-matched measured Nelson–lodge inversion comparison.
- Verify the five official resort webcam links and keep their imagery link-only. Preserve the licensed DriveBC view, model forecasts and their existing refresh controls.
- Add synthetic regressions and accessible wall and mobile screenshots for review.

## v0.3.2.1 (proposed) — 2026-11-26

- Add an optional, attributed DriveBC Highway 6 junction still to the private Overview and Webcams tabs, with automatic updates, saved selection, enlarged viewing, and stale and unavailable states. Keep resort sources link-only pending permission.
- Persist a six-batch UTC daily cap on early Open-Meteo requests through Refresh Data. Scheduled weather and eligible camera checks retain their own cadence and backoff.
- Verify live weather and the still in Chromium at 1920×1080 and 390×844. Keep live screenshots and caches outside GitHub.

## v0.3.2 (merged) — 2026-11-26

- Connect the existing dashboard to the loopback service for extended and short-range forecasts, measured Nelson CS temperature, forecast snow and inversions, and multiple derived GFS freezing levels.
- Add validated same-origin manual refresh, per-source outcomes and a server-side cooldown. Keep automatic scheduling, source backoff and successful cache entries.
- Preserve the static simulation and add integration regressions for layouts, stale data, partial failure and recovery.

## v0.3.1 (merged) — 2026-11-26

- Add the private Python and SQLite collector and loopback API with ECMWF IFS HRES 9 km, separately labelled HRDPS Continental 2.5 km, and measured ECCC Nelson CS temperatures.
- Add a derived NOAA GFS pressure-profile product that preserves multiple bracketed freezing levels. Validate provider responses and keep Whitewater and Southridge collection disabled.
- Add persistent scheduling and provider cooldowns, bounded cache history, checked online backup and restore, and service regressions.

## v0.3.0 live source validation (proposed) — 2026-11-26

- Verify live lodge and valley forecasts and Nelson CS temperatures. Accept the observed all-null freezing-level response while retaining strict units and shape checks. Report separate valid-time counts for overlapping Nelson SWOB products.
- Add manual forecast model selection and document live GEM and ECMWF coverage, Southridge ridge observations and Redfish Creek snowpack exports. Whitewater automated collection remains disabled.

## v0.3.0 proof of concept (merged) — 2026-11-26

- Document Whitewater report and station evidence, access restrictions, regional alternatives, Open-Meteo forecast semantics and the ECCC Nelson CS candidate.
- Add an isolated Python/SQLite prototype with synthetic source contracts, rolling snowfall calculations, freshness and failure handling, history and checked SQLite snapshots. Add manual open-data diagnostics and reproducible tests. Live probes were blocked by workspace egress during this milestone.

## Architecture decision — 2026-11-26
- Approved single private household deployment on the Raspberry Pi. Existing public simulation is temporary design feedback; no second live environment. Prioritize source validation including Whitewater numerical observations, then local service/cache and private deployment. No code or infrastructure changes in this decision.

## v0.2.1 (merged and published) — 2026-11-26
- Add compact simulated skiing implications for observed and forecast inversion signals, including temperature-dependent softening potential and evidence-gated sky contrast.
- Clarify forecast breakdown and atmospheric-profile limitations in Info. Verify the 1920×1080 overview without scrolling and extend mobile and sky-comparison regression coverage.

## v0.2 (merged and published) — 2026-11-26

- Add a simulated valley temperature inversion scenario, schematic cold valley air on the mountain profile, and a temperature-by-elevation plot comparing Nelson valley and Whitewater Lodge.
- Display separate simulated observed and forecast inversion indicators. Show illustrative onset, duration, and dissipation when comparable forecast samples support them.
- Document the provisional interpretation thresholds in Info and extend Chromium regression coverage for inversion signals, timing, and wall and mobile layouts.

## v0.1.1 (merged) — 2026-11-26
- Retain webcam selection focus and provide 44×44 CSS px minimum camera targets.
- Fit powder rings, the seven-day forecast strip and avalanche tiles on narrow layouts.
- Distinguish High and Extreme simulated avalanche accents and match the powder alert treatments to the Info tiers. Keep higher-tier glow static with reduced motion.
- Add reproducible Chromium regression checks for the simulated dashboard.

## v0.1 — 2026-11-24
- Baseline single-file static demonstration with five tabs, five simulated scenarios, freezing-level schematic, powder alerts and outlook, webcam placeholders/links, illustrative avalanche and Nordic panels, and Info controls.
- Repository starter package adds development documentation only; original index.html and README.md bytes preserved. No new feature or live feed implemented. GitHub publication and production deployment not verified.
- Historical prototype review reported browser testing; no new browser tests executed for this documentation-only package.
