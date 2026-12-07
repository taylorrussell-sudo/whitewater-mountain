# Whitewater forecast intelligence follow-up · December 6, 2026

Research baseline is main commit `3ceb8f63b90365b39816ad58e4479549c7ff4cbb`. The owner reports that production v0.5.1 is healthy, the independent archive is operational, and merged v0.5.2 awaits deployment and physical acceptance. The December 4 research and implementation established separate surface and atmospheric 0°C products, a fail-closed station clock gate, and official links for Avalanche Canada and Sherpa. This follow-up keeps that design. [Approved research](../avalanche-canada-freezing-level/README.md) · [v0.5.2 handoff](../../handoffs/2026-12-04_1535_v0-5-2-freezing-elevation.md) · [Backlog](../../BACKLOG.md)

| Question | Decision for independent review |
| --- | --- |
| Whitewater station clock | Fixed UTC−8 is plausible. The samples have almost identical polling phase and cannot separate offset from publication latency. Keep the surface estimate gated and defer any parser change pending station-specific UTC evidence. |
| Hall Creek | Provincial monthly exports are suitable for bounded private research. Use the 860 m roadside sensor as a candidate comparison site. Recurring collection, household display and retention need source-specific clearance and station qualification. Apex Nordic remains a separate terrain marker. |
| Direct ECCC guidance | Use compact GeoMet WCS crops for ad hoc paired-field checks and selected Datamart GRIB2 for a one-cycle prototype. If a supported compact profile feed remains unavailable, consider AMQPS only after a separately reviewed budget. Keep WEonG snow level separate and gated. |
| Verification | Start with Nelson CS hourly 2 m air temperature and as-of replay of the two models from the existing archive. Run an offline common-pair comparison, then expand the record before estimating weights. |

- [Station clock and Hall Creek evidence](stations.md)
- [ECCC access, resource estimates and snow-level semantics](eccc.md)
- [Historical dataset and verification protocol](verification.md)

## Implementation order and acceptance

1. **Verify Nelson as-of replay offline.** Use a separately authorized private archive copy and the documented small Climate Hourly download. Review the time join, paired coverage, eligibility and missing-data report with the criteria in the verification protocol. A successful pilot supports a valley bias assessment only for the sampled weather.
2. **Keep gathering station clock evidence from authorized existing records.** The next comparison needs independent timestamps for both Whitewater stations. If the evidence warrants a correction, review station-specific time conversion and cache transition in a dedicated PR before separate activation approval.
3. **Reproduce the HRDPS profile with one explicitly selected run and lead.** Validate both horizontal samples against the official product, terrain masking and potential near-surface gaps. Benchmark the decoder on representative ARM64 hardware before considering recurring ingest. Evaluate WEonG independently with precipitating and dry examples and resolve its encoded datum.
4. **Qualify Hall Creek as a supplementary site.** Review its source-specific permissions and stress-test the station across matched cold-pool, mixed and near-zero events. Admit it only after timestamp, quality, exposure and value-add checks pass.
5. **Expand event verification before changing forecasts.** Require independent holdout skill and documented fallback by site and horizon. Keep separate provenance for IFS, HRDPS, GFS and any new product.

This PR changes research and tracking documents only. Production access, deployment, physical acceptance, recurring collection, provider correspondence, database and backup changes, and paid services were outside scope. Keep development payloads in temporary private storage and commit only methods, metadata and derived findings.
