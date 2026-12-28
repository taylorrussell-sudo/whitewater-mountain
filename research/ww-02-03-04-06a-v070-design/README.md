# Whitewater Mountain v0.7.0 · Design review

**WW-02 / WW-03 / WW-04 / WW-06A · 28 December 2026**
Design and offline qualification only. No production candidate, PR, deployment, host change, archival change or new provider access.

[**Visual index and contact sheet**](VISUALS.md) · [Interactive study](index.html) · [Snow and agreement](DESIGN.md) · [Mobile and release gates](COMPATIBILITY.md) · [Tests](TESTS.md)

![Proposed synthetic Overview with simulated dock](screens/framed.jpg)

## Recommendation

Keep one Whitewater dashboard. Give three questions equal space across the wall. **What fell at the Summit plot? What is still forecast at the Lodge by the next 09:00? Which upcoming 24-hour opening has the strongest joint support?** Keep 09:00 Nelson civil as the planning assumption. Use the dated filled violet panel only when both current models support at least 15 cm for that complete future day. Preserve the remaining overnight forecast independently, including after accumulation begins. A one-model 30 cm forecast can be important without either model agreeing on a powder day.

Use the lower row for the sequence of openings, free-air coverage and station readings, and a larger selectable camera. Keep details within reach and use deliberate scrolling on phones. Keep the two delivered snow products, existing GFS summaries and current collection policy. No probability, resort schedule, snow quality, travel or avalanche assurance follows.

**Release blockers.** The existing authenticated host rejects altered renderer bytes. Freeze the candidate, qualify a dual host, prove it on v0.6.0, then change Mountain with paired rollback. Station labels may advance while continuously stale. Keep the clock gate closed and diagnose source timing separately. The overnight evidence supports acquisition progress, not browser refresh or skill. A browser can also reuse an old image on the same URL. Test explicit same-origin PNG fetch/decode and authorized bridge delivery before acceptance.

## Try the design

GitHub displays source. From a checkout of this branch, serve the repository on loopback with `python -m http.server 8765 --bind 127.0.0.1` and open [the study](http://127.0.0.1:8765/research/ww-02-03-04-06a-v070-design/index.html) or [dock fixture](http://127.0.0.1:8765/research/ww-02-03-04-06a-v070-design/frame.html). Stop the temporary server after review. No build, live service or credentials. The existing original synthetic WebPs are referenced by relative paths. No second deployment.

1. Select Major split. Tap the powder decision and compare threshold support, snow timing and amounts. Try Overnight, 08:01, Short coverage and Interior gap. Tap any opening column or Forecast row.
2. Try Multiple levels, Station delays, Warm column and Profile gaps. Tap Explore, Next opening and Next 48 h. Scrub the hour or use the keyboard.
3. Tap Snow Plot, enlarge, swipe, select Time-lapse, then return. The destination is displayed only. Hwy 6 has a separate treatment.
4. Switch Light or Dark. The scenario selector, fixture times and synthetic dock are review aids. Auto uses the standalone local daytime rule on selection. The production parent continues to control embedded appearance.

The interactive slice implements calculations, available-state examples and navigation. The recovery experiments are isolated tests. The study intentionally simulates source checks and cooldowns, and omits live provider data, complete production wind/trend/report detail, guidance rendering, storage, polling, actual external playback and real host privileges. The design retains those existing production responsibilities. See the acceptance plan before implementation.

## Decision package

|Work|Deliverable|
|---|---|
|WW-02|[Reading order, precision, powder logic, Stage A and outlook](DESIGN.md) · [engine](engine.js) · [fixtures](fixtures.js)|
|WW-03|[Mountain atmosphere](ATMOSPHERE.md) · [station clock investigation](STATIONS.md) · [refresh and same-cycle recovery](RELIABILITY.md)|
|WW-04|[Five official links and viewing boundaries](WEBCAMS.md)|
|WW-06A|[Verified host assumptions, A/B/C ownership, sequencing, security, rollback and recovery](COMPATIBILITY.md)|
|Review|[Visuals](VISUALS.md) · [qualification ledger](TESTS.md) · [research handoff](HANDOFF.md)|

## Owner decisions before implementation

* Approve replacing the [current rolling maximum alert](../../REQUIREMENTS.md#L11) with the lower matched total at a complete 09-ending opening, keeping the maximum in detail and an independent imminent cue. Retain the six household tiers. Approve the paired and relative amount flags and provisional three-hour timing cue.
* Approve fixed static emphasis instead of glow/pulse, and the boundary-safe “<15” and trace exceptions to whole-centimetre headlines. Use dated opening columns in place of start-labeled rolling days. Keep detailed time, 24/48/72 comparisons and unabridged source attribution.
* Approve first-screen signed, dated contrasts and a 48 h default peak horizon. Retain the extended view and existing contrast thresholds in detail only. Keep station thresholds and clock gate unchanged.
* Accept external address/copy fallback where no trusted viewer is available, or defer the action on those hosts. Approve visible-camera-only return checks. Separate review is required for any launcher change.
* Authorize future Mountain implementation and separate critical dual-host work only after design review. No deployment authority here. Verify actual device placement, five-second comprehension and recovery before promotion. No dependencies on concurrent WW-05A work.

## Evidence pins

Remote main verified at [v0.6.0 d114cfc567e660edf4edf35c2a7982280dad5a2c](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/d114cfc567e660edf4edf35c2a7982280dad5a2c). Earlier [v0.5.3 rollback](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/04f1b68b1f3c36e91571a2a0674195e0703ea527) is distinct from the prospective paired rollback to v0.6.0. Explicitly fetched and reviewed [WW-01 at 4d4952699ac187d15762af626ab6fa6a48adcadb](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/4d4952699ac187d15762af626ab6fa6a48adcadb/research/ww-01-comprehensive-audit) separately from main, including the [source register and numerical references](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/4d4952699ac187d15762af626ab6fa6a48adcadb/research/ww-01-comprehensive-audit/references.md). Reused that qualification without new remote weather or image retrieval. Verified [infrastructure review and merge](COMPATIBILITY.md) from actual source and read its tests. Owner-reported operating evidence is summarized qualitatively. No household payloads, logs, fingerprints or screenshots included.
