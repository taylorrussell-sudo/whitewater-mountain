# A usable snow observation when resets are irregular · 2026-12-29

The [resort](https://whitewatermountainresort.com/conditions/) describes a daily 15:30 Summit plot clear. The owner reports an expected morning routine and inconsistent ruler clearing this season. These statements may concern different boards. Neither supplies event times. Keep the official report, each camera scale, an independent board and the two weather stations as separate series until site and procedure are established. The [NWS board guide](https://www.weather.gov/gsp/snow) illustrates why greatest observed accumulation, read frequency and clearing matter. It does not establish the local method. Sources checked Dec 29.

## First choice

Obtain an authorized observer's paired clear/read ledger including zero days. Prefer existing staff records. An alternative is an independently permitted, stationary marked board in a representative undisturbed exposure read safely in person. Do not enter closed terrain or disturb resort equipment. Record the actual site, obstruction, wind exposure, grade, sensor precision and daylight accessibility before assigning any forecast match. A separate site gets its own forecast. With no approved observations, work only on synthetic forms and forecast sensitivity.

For an independently managed study, propose separate boards cleared at 16:00 and 09:00, both read at 09:00 before any clear. Keep each instrument's protocol fixed. Additional nonclearing observations at the evening and morning decisions distinguish visible accumulation from future snowfall. A sum of sub-board readings has a different settling history. A 15:30 clear to an early patrol reading cannot verify opening. No presumed daily reset. If an actual reset spans two days, score only that longer exact interval under its own protocol or mark unavailable. Never apportion by forecast fractions.

## Manual-first form (design only)

Use a small offline form with no embedded camera. Prepopulate the planned check, never the measurement, zero or reset. Record missed checks as explicit rows. Hide model values until submission. Suggested fields:

- Board ID, coordinate/elevation edition, method and rights ID. UTC observation time or earliest/latest bracket, raw label, zone, offset, evidence for clock, capture/last-modified/check/publication times separately. Keep revision time and superseded ID. No household identity.
- Read range [low, high] cm from visible ticks, precision and parallax, zero, trace below detection, unreadable, missing or out of scale. Flag skew, wind scour/drift, melt/rain, disturbed surface, lighting, glare, occlusion, camera movement, stale/duplicate, discontinuity. Preserve negative **changes**.
- Event type (read before clear, clear, confirmed clean after, unknown), event evidence and possible time bounds. Require independent clear confirmation and uninterrupted documented procedure, including any intervening clears. Second blind reading for uncertain cases. Reconcile by review or retain the union of uncertainty, never pick the closer forecast.

### Routing, illustrated with synthetic cm

|Evidence|Disposition|
|---|---|
|Documented zero at start, no interruption, end 9–11|Candidate settled board depth since clear. ≥5 yes, ≥10 indeterminate, ≥15 no. Exact point-error scoring withheld.|
|Old 7–9, later 10–12, same continuous scale|Net [10−9,12−7] = [1,5]. Settlement can mask more deposition and drift can add depth. Exclude from fresh scoring.|
|8 → 0 or sharp fall|Flag possible clear, melt, camera shift or scour. Confirm via log or independent before/after evidence. Do not infer a reset from a drop.|
|8 → gap → 11|Could be +3, or +5 then clear then +11, among many histories. No unique total or defensible finite upper bound from these readings alone.|
|Several documented clears|Close each segment at its pre-clear read. Require known clean restarts, continuous support and no missing accumulation during clearing. Score individual supports or a separately labeled sum-of-reads protocol. Never sum overlapping readings.|
|Dark, obscured scale, fresh HTTP check with old scene, clock unknown or shifted mount|Withhold. A repeated depth is possible. Equal frames or stale timestamps need independent freshness evidence. Re-establish geometry after movement.|

[shadow.board](shadow.py) exercises conservative routing after external checks, not reset detection. For a valid range [l,h] and forecast f the absolute error lies between distance to the interval and max(|f−l|,|f−h|). Report both for sensitivity, no midpoint truth. Unknown sub-hour clear timing gets no primary hourly score. Where the bracket is trustworthy, sum fully enclosed bins for a lower forecast bound and all touching bins with positive overlap for an upper bound, assuming nonnegative accumulation. Include read-time uncertainty. Never interpolate uniform intensity or resolve an ambiguous threshold for the model. Neither range covers unquantified wind or settlement bias.

## Permissions before any new use

1. Owner selects boards and authorizes private storage scope, duration, viewers, deletion and recovery. Obtain site/operator permission for physical installation, access, reads, log use and sharing. Separately obtain approved historical and ongoing factual exports, clocks, corrections, permitted normalization, linkage, model calibration, aggregate publication and attribution. Confirm suppliers including any third-party expert rights.
2. Existing private display grant alone supplies **none** of the following additional rights. For camera-assisted readings obtain explicit scope from rights holders per camera for human transcription and retention of numerical facts, timestamps, quality and reset annotations. Specify manual versus periodic requests, endpoints, authentication, rate, hours, backoff and duration. No circumvention.
3. Separately authorize automated access, transient decoding, crops, registration, duplicate fingerprints and numerical extraction, local inference versus any external processing, model training and evaluation. Separately authorize saving originals, thumbnails or training sets, retention periods, access controls, encrypted backup copies, restore, expiry and revocation. Minimize by excluding people and unrelated areas. No redistribution of images, derived series or aggregates without separate permission. Allow facts-only work if granted while leaving imagery disabled.

Only if permissions and human labels justify the cost, compare registration to fixed reference ticks, duplicate and visibility gates, snow-edge estimates with ranges and candidate reset alerts against blind readers. Review all suspected resets. Test by withheld storm, camera setup and lighting. Track false clear and missed clear counts, cm disagreement, fraction readable and eligible by storm severity, reviewer minutes and storage. Prefer manual entry until automation reduces effort at equal or better usable coverage and error. Synthetic tests validate logic only. No live images, automation or new rights assumed.
