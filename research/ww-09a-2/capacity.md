# January decision model

One daily archive-bearing System job is now the correct baseline. **Budget at least 1,688 MiB of additional remote space for this archive through April under the stress allowance below, plus the rest of the household and operating reserves.** Round the archive allocation up to 1.7 GiB. This is a proposed acceptance floor for the stated assumptions. Unknown shared quota, selector safety or loaded restore speed blocks admission. No reclamation credit.

## Fresh daily measurements

[252 observations](winter.jsonl) · [Reproduction](lab.md) · [Model](model.py) · [Prior comparison](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/a994b9a058afddeb4401214f043b033bf69889de/research/ww-09a-1/capacity.md)

Pairs are normal / stress in MiB. Each local encrypted repository starts empty. The 434-row seed, initial objects, one synthetic category marker, manifests, catalog, stable seals, daily randomized active paths and compression are included in repository bytes. Growth is DB bytes beyond initial monthly DBs. Peak stage includes the copied active DB and metadata. Full recovery includes every seal. Last column sums the daily logical archive selections, useful for traffic planning if fully downloaded each day. No household data.

| Days | DB growth | Peak stage | Full recovery | Encrypted repository | Cumulative logical recovery |
|---:|---:|---:|---:|---:|---:|
|30|3.30 / 22.55|3.33 / 22.57|5.35 / 24.60|40.19 / 308.63|113 / 410|
|60|6.66 / 45.11|3.44 / 23.32|8.71 / 47.17|78.00 / 592.80|325 / 1,498|
|90|9.97 / 67.65|3.44 / 23.32|12.02 / 69.70|119.86 / 907.15|638 / 3,263|
|120|13.29 / 90.18|3.44 / 23.32|15.35 / 92.23|159.55 / 1,199.99|1,050 / 5,703|
|121|13.42 / 90.95|3.44 / 23.32|15.48 / 93.00|160.02 / 1,201.15|1,066 / 5,796|

January 1 through April 30 inclusive spans 120 Nelson days. The simulation starts 00 UTC January 1, samples after each UTC day and rolls at the next day's first event. The extra day exercises May publication, which can occur late April 30 locally. Allow for actual timer phase, timezone version and a later start. Keep the longer budget if activation slips. If the legacy segment grows before launch recompute H below. Refresh a **rolling** minimum 90 days at every review, even near season end. Data never expires at season end.

The earlier November-start 120-day runs cost 142.25 / 1,063.61 MiB, 180-day runs 224.11 / 1,668.90 MiB. Month position, different seed, page churn and repository chunker make straight prorating unreliable. Biggest January-series day increment was 2.62 / 19.06 MiB. Already sealed data usually deduplicates by content. Randomized paths can foil parent selection and split default host+paths retention groups even where restore names are stable. All packs, index/metadata, orphan uploads, other clients and trash can consume quota. Neither new logical input nor referenced chunks equal marginal remote cost. The earlier v1/control 120-day totals 346/1,326 and single-file v2 679/2,757 MiB were separate alternatives. Existing retained v1 objects stay. Do not add future v1 and v2 trajectories together.

## Local and remote admission

Let D be current DB+WAL in MiB (2.445 at inspection), H = ceil(D)+1 = 4 for a padded initial set, A = ceil(peak stage)+1 (5 / 25 at season scale), G = larger of measured growth and 275 × days / 365 MiB. Reprice using adverse site measurements if larger. The safety factors and allowances are engineering choices. They do not change any software limits.

| Days | Further free locally after installation | New remote archive allowance | Upload / download floor normal | Upload / download floor stress | Symmetric normal / stress |
|---:|---:|---:|---:|---:|---:|
|30|337 / 356|112 / 566|0.188 / 0.087|0.584 / 0.294|0.122 / 0.393|
|60|405 / 425|159 / 928|0.188 / 0.120|0.605 / 0.544|0.143 / 0.565|
|90|473 / 493|212 / 1,321|0.188 / 0.153|0.605 / 0.783|0.165 / 0.722|
|120|541 / 561|261 / 1,687|0.188 / 0.196|0.605 / 1.033|0.193 / 0.886|
|121|543 / 563|262 / 1,688|0.188 / 0.196|0.605 / 1.033|0.193 / 0.886|

* Shared disk migration tool minimum **4D+256 ≈ 265.78 MiB free**. Retain original plus final v1 and monthly. After installation reserve G + 2(H+G) + A + 256 for growth, two fresh recoveries, concurrent stage and floor. Before change allow at least max(migration minimum, further free + 2H) = **571 MiB** under day-121 stress plus unmodeled journals, failed attempts, installation staging, all category contents, cache, inodes and household peak. Near-cap stage sensitivity adds ~488 MiB (513 in place of 25). Observed free space easily covers the modeled component alone. Always remeasure between attempts.
* Active DB+WAL peaked at 3.91 / 23.70, WAL at 0.69 / 1.06 with daily closes. Under 512 MiB including 1 MiB transaction reserve, 130,816 main pages of 4 KiB. No conversion for 16 KiB kernel pages. A held reader may still prevent truncation and cause an early pause. Require through-seal growth plus reserve below the cap. Keep the 256 MiB free floor. The writer's 235 MiB/year advisory alone is insufficient.
* Remote allowance = ceil(1.25 × (measured repository + H + 5 × (A+H))). Includes four extra gate jobs and one failed upload at full stage plus legacy allowance each, 25% uncertainty. Add any extra v1 refresh, reruns, missed-seal catchup, unrelated failed objects and measured excess, including larger metadata. Use the larger of this and observed upper archive trend with equivalent reserves. If the real site has longer history, more attempts or less dedup, recompute. This is neither a hard bound nor a guarantee.
* **Whole account** free now must cover that incremental archive allowance **plus** conservative non-archive growth across all categories and other users through the horizon, the extra jobs' ordinary data, shared account drift, trash, any already planned operational overlap and owner reserve. For a total quota comparison add current provider-used bytes once. If incremental separation is impossible, conservatively add the full observed household growth trend, explicitly double-counting some old archive traffic. Do not infer a whole-household number from the Pi disk or a snapshot's size. See [capacity inspection](remote.md).

## Can recovery fit 300 s?

Conditional only. The reviewed [callout](../../mountain_service/archive_system.py) shares 295 s across stage, System backup, resolution, configuration restore, full archive restore and verification, leaving 5 s cleanup. Stage ≤75 s, default copy timeout 60 s. Additional configuration preparation can consume up to 17 s outside. 300 + 150 reserved = 450 ≤ 900 wrapper ≤ 1,800 service start. Confirm measured other work fits the 150 including dispatch and staging under load. The 90 s stop timeout grants no work budget. A driver or scheduler stall can still fail independently. The [independent proof](../../deploy/pi/archive_migrate.py) is additional, with separate 300 s restore defaults, 120 s verifier (60 internal), 60 s coverage, 600 s audit (610 outer), individual 15 s probes and 1,800 s copy preparation. Never count one proof twice.

For the speed columns use effective **MiB/s** of delivered bytes, sequential transfers. Reserve 60 s non-transfer costs and 60 s safety out of 295, allow 60 upload + 115 download. U = 1.25 × (A+H), B = 1.25 × (ceil(measured DB growth)+H). These include illustrative overhead. Increase for real System files, backend index/pack amplification, retries, cold cache, missed seals and measured tails. Use actual total U, B and fixed F. Require **F + U/u + B/d + 60 ≤ 295**, with strictly positive remaining window. Given u, minimum d = B / (235 − F − U/u), similarly swap directions. The split rates are a sufficient pair for the assumptions. Equal-rate minima divide U+B by 175. All floors round up. If F exceeds 60 recalculate. Include other categories in the outer budget. Do not use a broadband speed test.

At the April guard stress point U=36.25, B=118.75. Split floors are ~5.08 / 8.67 decimal Mbit/s. At 1 MiB/s both ways estimate 215 s total before safety, with 80 s to cleanup. At 0.5 both ways, 370 s fails. A 0.5 download alone needs 237.5 s, already over the available 175. A full independent archive download at 1 takes 119 s plus verification/latency. Prior cold local Rclone day-120 response was 12.87 / 88.38 MiB. Real cold index/download bytes, retries, configuration, category timings and effective link remain unknown. A just-missed end-of-month upload can require an extra changed seal. Recompute U and margins before retry.

One failed daily job can stretch the verified interval toward 48 h if the next succeeds. Up to roughly 32 points and eight profiles at nominal cadence could then lie beyond the previous checkpoint, plus retries. Local commitments remain authoritative. A base-only upload does not advance recovery. An interrupted job can consume bytes without usable proof. Preserve prior evidence, confirm no outstanding holder or publication uncertainty, reconcile the exact ID and investigate immediately. Count each additional attempt separately. No expiration, cleanup or timeout change is assumed.
