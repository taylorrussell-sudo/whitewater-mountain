# Nelson verification and compact HRDPS qualification · December 7, 2026

Started from `e8373bb5f1c18137564034f9280740a1ce90c84c`, the merge of approved PR #27. The owner reports that v0.5.1 is operational and the independent IFS/HRDPS archive has passed a populated encrypted recovery check. Merged v0.5.2 awaits deployment and physical acceptance. [Approved research](../forecast-intelligence-followup/README.md)

- [Offline verifier and private Pi procedure](../../analysis/README.md)
- [Compact ECCC WCS qualification and resource estimates](wcs.md)
- [Historical backfill, verified coverage and November pilot results](backfill.md)

Start by applying the offline tool to a detached private archive copy and 48 hours of matching Climate Hourly observations. After the smoke check, run the approved 14-day assessment if enough overlap and weather diversity are available. No private forecast archive was used in development. The retrospective November example demonstrates the join and quantifies short-period bias, with provenance kept distinct from prospective replay.

WCS returned paired HRDPS profiles and the three required surface fields with close native-GRIB agreement at both sites. One coverage and valid hour per request remains the supported tested interface. The service also returned unmarked numeric zeros outside the native footprint and could lag the appearance of a new run on Datamart. Keep WCS at the research stage pending a reliable validity mask, explicit provenance/freshness checks and realistic ARM64 measurements.

The Whitewater clock gate stays disabled. Hall Creek, direct ECCC production collection and WEonG remain deferred. This change adds an offline CLI, synthetic tests and research documentation. It adds no service integration, schedule, writer/schema change or backup change.
