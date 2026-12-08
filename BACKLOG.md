# Development backlog

## Next

- [ ] Independently review the Avalanche Canada weather and local freezing-elevation research before selecting an implementation. [Evidence, design and acceptance criteria](research/avalanche-canada-freezing-level/README.md)

- [x] Production v0.5.1 wall layout physically accepted. The owner confirmed the installed layout. [Wall layout evidence](review/wall-layout-profile/README.md)
- [x] Independent IFS/HRDPS archive installed, collecting and verified through populated encrypted recovery, as reported by the owner. [Archive procedure](deploy/pi/forecast-archive.md)
- [x] Review Avalanche Canada weather products and local freezing elevations. The research merged in PR #25. [Evidence, design and acceptance criteria](research/avalanche-canada-freezing-level/README.md)
- [ ] Independently review v0.5.2 and separately approve any Pi activation and physical check. Confirm both Whitewater station clocks before enabling the surface estimate. [v0.5.2 test and visual evidence](review/v0.5.2/README.md)

- [x] Approve the December 6 forecast-intelligence research in PR #27. [Findings and acceptance criteria](research/forecast-intelligence-followup/README.md)
- [x] Merge PR #28 and complete the first private archive-copy smoke test. The operator verified the copy and reported 41 forecast-eligible hours and 23 observed hours.
- [ ] Repeat the fixed prospective window with a later observation edition, then assess 14 eligible days with weather diversity. [Private operator procedure](analysis/README.md)
- [ ] Independently review the winter retrospective, extend common-pair evidence across independent cold, mixed and pooling events, and test future conditional hypotheses against the equal-weight and individual models using forward event blocks. [Winter results and coverage limits](research/winter-verification/README.md)
- [ ] Independently review the February Redfish Creek and Southridge results. Expand to independent storm, cold and inversion blocks with the licensed Redfish series first. Qualify missingness and temperature support, and confirm separate Southridge editions, clock offsets and use rights before expanding. [Mountain temperature and transects](research/mountain-verification/temperature.md)
- [ ] Qualify a fresh-snow measurement interval with station-specific method and cutoff. Nelson Rixen Creek has daily snowfall and nominal forecast overlap. Snowpack and liquid-precipitation studies have separate comparands. [Snowfall source evidence](research/mountain-verification/snowfall.md)
- [ ] Extend WCS qualification with an internally masked native case, publication turnover across complete cycles and ARM64 resource measurements. Keep the Whitewater clock gate disabled until same-sensor evidence resolves both clocks. Hall Creek collection and WEonG remain deferred. [WCS qualification](research/mountain-verification/atmosphere.md)
- [x] Prepare v0.5.3 for review from merged v0.5.2 and the subsequent research. Add before-lifts snowfall windows, matched model guidance, visible GFS coverage and temperature trends with existing inputs. [Candidate and synthetic evidence](review/v0.5.3/README.md)
- [ ] Review v0.5.3 independently. Keep production v0.5.1 operational while v0.5.2 deployment and physical acceptance remain pending. Review the v0.5.3 window assumption, verify the planned upgrade path locally on the Pi under separate approval, and physically verify station provenance, dock clearance, touch and webcam behaviour during any later authorized activation.
- [ ] Qualify licensed regional depth and SWE context separately from Whitewater base depth. [Production priorities](research/mountain-verification/README.md#production-priorities)

- [ ] After v0.5.0 approval, check Overview clearance and touch readability in the installed wall frame, live station/report provenance, camera swiping and dock return, and perform the existing upgrade acceptance and finalization procedure. [Candidate evidence](handoffs/LATEST.md)

- [ ] Independently review and run the reusable deployment utility’s non-disruptive Pi preflight with the existing System backup lock, service and credentials. v0.4.1 is operational and accepted. [Validation evidence](deploy/pi/upgrade-validation.md)
- [x] Publish unchanged v0.1 demo for family review; GitHub Pages deployment succeeded and user confirmed website loads.
- [ ] Complete physical-device acceptance checks and family design feedback; Chromium desktop and narrow viewport checks were performed during the baseline audit.
- [x] Codex read-only baseline audit completed and independently reviewed; [timestamped report](handoffs/2026-11-26_0845_baseline-audit.md). Browser tests reported by Codex, not independently rerun.
- [x] v0.1.1 baseline improvements implemented for review: restore webcam keyboard focus, correct narrow-screen overflow and camera touch target sizing, complete simulated avalanche severity styling, align powder alert styling with Info, and add lightweight reproducible regression tests. Preserve all existing scenarios and verify wall and mobile layouts.
- [x] v0.2 temperature inversion graphics implemented for review. Added a simulated inversion scenario, schematic cold valley air, temperature-by-elevation plot, separate observed and forecast comparisons, and sample-bracketed forecast timing. Info documents the approved provisional dashboard thresholds and limitations.
- [x] v0.2.1 inversion ski context implemented and verified in Chromium at wall and mobile viewport sizes. Physical-device acceptance remains open above.
- [x] Architecture direction approved: one private household application, one codebase, one intended live Pi deployment. Public simulated Pages is temporary feedback only; no dual live environments.
- [x] v0.3.0 proposal: review Whitewater snowfall, snow depth and hourly weather, investigate alternatives, verify documented Open-Meteo and ECCC contracts and prove Python/SQLite cache and restore with synthetic data. [Evidence and live validation gaps](DATA_SOURCES.md) · [Proof of concept](poc/README.md)
- [x] Run the Open-Meteo lodge and valley and ECCC Nelson CS live probes, compare GEM and ECMWF point coverage, and verify live data access for Southridge and Redfish Creek. [Live evidence and source recommendations](DATA_SOURCES.md)
- [ ] Track Whitewater report cutoffs, station clock and wind metadata, and unresolved terms. The owner elected not to seek prior written permission. Confirm Southridge caching, display, cadence and retention terms before use. Prefer the catalogue-listed Redfish Creek SWE and depth resources and confirm station-specific quality, cadence and revisions before recurring collection.
- [ ] Validate forecast performance over multiple weather events against comparable measured records where permitted. Compare the derived GFS freezing-level profile with independent evidence over multiple events and verify run identifiers before using model-run freshness.
- [x] v0.3.1 implemented for review. The private [Python/SQLite service](mountain_service/README.md) provides independent IFS, HRDPS, Nelson CS and GFS freezing-profile adapters, bounded retention, backup/restore and a loopback API. Development verification only.
- [x] v0.3.2 implemented for review. Integrate IFS, HRDPS, Nelson CS and GFS with the private dashboard, and add scheduler-driven Refresh Data. Keep static simulation for design regression. [Service guide](mountain_service/README.md)
- [x] v0.3.2.1 implemented for review. Add the licensed DriveBC junction still, manual weather budget and off-repository wall/mobile visual review. [Camera evidence](DATA_SOURCES.md#webcam-validation-in-v0321)
- [x] v0.3.2.2 proposed for review. Add private opt-in factual Whitewater collection, reported snowfall alerts, station conditions and measured inversion. Verify five official camera links.
- [x] Complete the pre-v0.3.3 webcam review. Add a new-tab link to the official gallery in the private Webcams tab. [Compatibility and terms](DATA_SOURCES.md#whitewater-webcam-integration-review-before-v033)
- [x] Prepare the v0.3.3 package for review with versioned installation, systemd, private ingress, monitoring, recovery and staged acceptance. [Pi runbook](deploy/pi/README.md)
- [x] The owner reported that the existing Pi installation passed network security, refresh validation, automatic startup, reboot recovery and encrypted configuration backup verification.
- [x] Prepare v0.3.4 for review with the ARM64 Nginx zone fix, optional app-scoped LAN firewall and updated operations runbook.
- [x] The owner reports v0.3.4 deployed at merged commit `6ee2cf3d6def76e881f3755a1dde05f04e03c1d5`. Backend and LAN health passed and the three Mountain units are active with boot settings preserved.
- [ ] Confirm which historical physical-device and encrypted recovery checks were completed on the Pi. Verify any optional authenticated remote access under separate approval. Retire simulated Pages only after separate approval.
- [x] Prepare the v0.4.0 candidate with a synthetic resort gallery, dashboard refinements, local preview and a scratch-tested upgrade utility. [Visual review](review/v0.4.0/README.md)
- [x] The owner reports v0.4.0 deployed from merged commit `ee0f271d1226459e3a48583e659bf13323003474` and operational in the fullscreen Home Assistant wall view.
- [x] Reassess private browser-side Whitewater viewing separately from collection and public republication. Record HTTP access, cache headers, the display clause and alternatives. Exercise the 15-minute selected-view flow with synthetic images. [Webcam review](review/v0.4.0/whitewater-webcam-research.md)
- [x] Implement opt-in browser display for the five official Whitewater stills under owner-confirmed verbal permission. Verify JPEG display and conditional refresh in Chromium development tests. [Webcam review](review/v0.4.1/whitewater-webcam-research.md)
- [ ] After approval, verify v0.4.2 theme synchronization and fallback on the private wall with Home's protocol v1 integration, alongside standalone LAN and wall webcam acceptance. [Wall integration](deploy/pi/home-assistant.md#wall-theme-synchronization)
- [ ] Verify the installed webcam CSP and touch workflow on the private Pi after approval. Confirm capture-clock semantics and seasonal availability if the provider supplies evidence. Obtain written confirmation if the owner pursues it. [Device acceptance](review/v0.4.1/acceptance.md)
- [ ] Complete targeted v0.4.0 System snapshot restore verification and reboot acceptance. Keep the established manual upgrade and rollback procedure available. [Pi acceptance](review/v0.4.1/acceptance.md)
- [x] The owner reports v0.4.1 deployed and accepted for normal use. Independently restored the selected Mountain files and matched their installed contents, ownership and permissions. [Deployment utility follow-up](deploy/pi/upgrade-validation.md)
- [ ] Review the proposed touch-only external viewer and return flow with the Pi kiosk owner. Approve any launcher or Home Assistant change separately. [Wall navigation proposal](deploy/pi/wall-external-viewing.md)
- [ ] Validate Nordic and DriveBC road reports and Avalanche Canada region/API and expiry semantics before enabling real ratings. Family/physical-device acceptance and wall navigation integration.

## Later
- Weekend preview; calibrated qualitative powder outlook and model agreement; local season snowfall history and forecast accuracy (subject to permissions); rain-on-snow detection; weather inversions from validated real data.
- Summer mode: elevation-specific weather, rainfall, alpine snow, AQHI, PM2.5, wildfire smoke forecast/trends, relevant hazards, webcams; hiking and biking information optional, no dependency on a bike trail feed. Deferred.
