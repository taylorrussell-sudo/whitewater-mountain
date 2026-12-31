# Seasonal implementation plan

## 1 · Ship first after owner UI approval

Reuse the existing Snow forecast action. In its comparison, add a **Regional weather** section below the two model amounts, with the exact target in Nelson time. Offer the [MSC forecast via Avalanche Canada](https://avalanche.ca/weather/forecast) through existing external navigation and an internal route to Weather & Avalanche. Guide the reader to Surface Analysis → applicable day/night → Kootenays and South Rockies. Label the second route “Bulletin weather discussion”. Keep the existing product opt-ins and tab lifecycle. No prefetch, background checks, new provider calls from Overview, copied prose or “fresh” badge inferred from the clock.

Make this useful at decision time. At evening review, prompt the household to check whether the night preceding the selected date is covered, whether enhancement actually names the southern Selkirks, and whether the freezing level could cross Lodge elevation during precipitation. At morning review, show the remaining complete hours before the assumed 09:00 opening and flag the final hour in progress as today. Reuse existing Mountain air where available, clearly labelled as a model profile. A link can work even if the bulletin is disabled. Show the link regardless of season without promising a new issue.

## 2 · Confirm existing scope before moving content

The owner reports verbal permission for household use. Preserve current behavior pending review. The [Dec 21 policy](https://avalanche.ca/data-sharing-policy) lists avalanche forecasts as available, stations as forthcoming and an additional data request path. This differs from [earlier public documentation](../avalanche-canada-freezing-level/sources.md). The [developer portal](https://avalanche.ca/developers) now requests account sign-in for keys and docs. No login attempted. Neither a broken legacy route nor continued keyless support can be inferred. Confirm migration, key requirements, permitted displays, terms and rates before extending any existing integration. [Site terms](https://avalanche.ca/terms-of-use) require prior written consent for copying and restrict marks. No inference from public readability or government authorship.

If current rights and supported access are confirmed, render only the already authorized weather field with bulletin source, region, issue, expiry and official link in expanded comparison. Keep the wording and qualifications intact where authorized. Do not summarize automatically. Preserve the distinction from the MSC product and exclude problems, ratings and avalanche confidence from the forecast calculation and comparison. No resort safety, suitability or ski advice from danger ratings.

**Implementation trap.** Calling the current local status endpoint from Overview can initiate an upstream fetch. In [Backcountry.status](../../mountain_service/backcountry.py) the default is a refreshing view. Use a purpose-limited, same-origin projection from `bulletin.view(refresh=False)` after opt-in, with the same expiry checks. Never activate the existing tab watcher on Overview. A cold cache simply offers the tab. Drop all view state on navigation or expiry. Verify zero added upstream requests across two clients, resumes and rapid toggles. No Sherpa request until enlargement.

## 3 · Integrate separate MSC context only with a supported contract

Obtain written permission from the relevant rights holders for machine access, display and any derived labels. Credit and link Avalanche Canada and the issuing agency MSC/ECCC, with required notices and station owners if applicable. No logos. No parsing page payloads, app calls, OCR, graphics sampling, guessed historical routes, subscriber products or automated calendar traversal.

Accept only provider-defined fields from an approved interface. Keep one current edition per product in memory. Proposed minimum record:

* Product, issuer, attribution URL, language, edition ID, revision, issued and received instants, valid start/end per period, expiry, authoritative zone/offset and cancellation status. Keep model initialization separate if supplied.
* Provider region ID and boundary version, named geographic qualifiers, point coordinates and elevation/datum if applicable, text or structured field, quantity, units, accumulation basis, lower/upper limits, phase, freezing-level definition, timing and explicit uncertainty. Preserve unknowns. No inferred confidence.
* Reject cancelled, future-issued, superseded, malformed, untrusted or stale records. Match UTC half-open periods to the displayed model window, converting for display only. Label partial intersection in hours with both ranges. With zero overlap show “Outside this period” in detail only. Never splice older night and newer day. Unknown boundaries or attribution mean link only.

**A/E · Regional context.** Show explicit timing, phase transitions, named storm focus and uncertainty where supplied. A named remote hotspot must not trigger a Whitewater indicator. Keep regional mm, regional cm and descriptive guidance in their native context. A regional forecast without comparable amounts gets “Regional only”. No qualitative-to-cm conversion or automatic keyword classification. An explicit contrast such as a later phase transition can be described only with matching definitions and approved fields. Otherwise display the two accounts separately.

**B/C · Disagreement.** Reserve numerical badges for actual fresh-snow depth at the same accepted point, elevation, accumulation definition and exact start/end, with both complete current model totals and a valid expert amount or closed range. No interpolation, partial totals, disaggregation, rounding before comparison or substituting zero for missing/trace. For ordered raw model values a ≤ b and expert limits L ≤ U:

| Condition | Label |
|---|---|
| L ≤ a and b ≤ U | Expert supports both (range containment only) |
| L > b | Expert above both |
| U < a | Expert below both |
| Other overlap, between models or ambiguous displayed rounding | Show amounts in detail without direction |

If whole-cm display would obscure the direction, suppress it. Collapse equal rounded endpoints. Wide ranges are weak evidence even when they contain both models. Keep model agreement separately labelled. No such point feed was verified. These tests are specifications for synthetic fixtures only.

**D · No change to ranges this season on present evidence.** Preserve model endpoints, powder thresholds, opening rankings, alerts and archive schema exactly. No averaging or uplift. Reconsider a separately labelled experimental interval only after permission, comparable observations, independent holdout gains, documented uncertainty and owner review.

### Request and expiry budgets

| Product | Recommended limit |
|---|---|
| Existing bulletin and Sherpa | Retain independent default-off switches, one coalesced provider GET per product per two hours per running process on eligible demand, one RAM result, deadline at earliest provider expiry, applicable slot turnover or check start + 2 h 30 s. Old content drops on failure. Local 15 s visible checks are not provider polls. Restart clears state and budget, so avoid restart loops. |
| New expert feed | **Zero now**. With approval prefer provider notification/version checks. Proposed starting ceiling one conditional check on demand after the expected afternoon issue plus one next morning for corrections, at least 8 h apart, at most two per rolling day across clients. Count failures and 304s. Respect stricter rules and stop outside confirmed season. For a RAM-only process require conservative restart cooldown if budget cannot be proved. Never promise immediate updates. |
| Expert freshness | Cap display at earliest of provider expiry, replacement/cancellation, next scheduled issue under the confirmed contract or 24 h from issue. Hide elapsed periods. A 304 cannot extend issuance. Clear on error, clock ambiguity, withdrawal, view exit on client, or resume past deadline. If revision safety or expiry cannot be established use only the official link. |

Follow [existing bounds](../../review/v0.6.0/source-qualification.md) including allowlisted HTTPS, no redirects, single flight, deadlines, bounded bodies, schema checks and escaped text. Use Retry-After for 429/503, no burst retries, stop on 401/403 or contract change. No credential in client or Git. No provider data or derived labels in logs, browser storage, proxies, telemetry, screenshots, service workers, SQLite, archive, backups, fixtures or public simulation. Same-origin no-store, no proxy buffering. Show unavailable/expired without old values. Model display survives independently.

### Optional open-data pilot

For covered data only, [ECCC licence v2.1.1](https://eccc-msc.github.io/open-data/en/licence/) allows reuse and modification, including retention, subject to terms. Credit originators, link licence, use specified attribution or required fallback, preserve alert content and intent, exclude third-party rights and marks, imply no endorsement. This does not license the Avalanche Canada presentation. [Usage policy](https://eccc-msc.github.io/open-data/en/usage-policy/) calls for meaningful User-Agent, no no-cache requests, layer-specific capabilities, no batch WMS tiles, Datamart for archives and AMQPS for systematic downloads. No directory polling. No subscription or collection here. After separate owner/resource approval, qualify one regional PA period or native RDPS grid and the HRDPS phase diagnostic against existing hours first. Reuse prior [limits and transport design](../forecast-intelligence-followup/eccc.md). No extra collector until a measured benefit justifies it.

## 4 · F · Test the household hypothesis separately

Request authorized as-issued history and revision/availability metadata for December first. Public viewing cannot establish the edition actually available at a cutoff. Confirm observation rights separately, board reset, exposure, report timestamps and interval. No use for ML or retention of derived features without explicit terms.

* WW-09A.2 owns capture integrity. Request only an approved read-only interface supplying product, received-at, run if known, target, coverage, precision, freshness and gaps. The current archive remains untouched. Any later licensed expert series needs isolated access, retention, deletion and backup rules.
* WW-11B owns snow conversion and elevation. Exchange water/depth basis, phase, site/grid elevations and method version. Test expert context with the numerical baseline held constant before any joint experiment.
* Predefine local morning, 16:00 and 20:00 cuts, use only receipts by cutoff, separate full opening, full overnight and remaining windows. Score only like-for-like observations. Include dry days, missingness and revisions. If only Summit totals exist, exclude them from Lodge scoring. Never grade a regional amount against one board.
* For licensed qualitative signals, prospectively record explicit region/phase/timing flags before outcomes with an agreed rubric. Compare matched event hit rate, misses and false alarms against each model and the unchanged two-model rule. Measure changes in correct decisions and coverage, including when neither guidance source changes the decision. Do not score unrelated geography or ambiguous wording as a negative. Without a matching regional observation, study usefulness descriptively only.
* For comparable depths report paired bias, MAE, range coverage and width by lead and phase, with storm-block uncertainty and a later chronological holdout. Compare like coverage, report sample sizes and abstentions. No promotion on a single storm, overlapping hours or an unverifiable archive.

## Draft inquiry for owner review · unsent

To research@avalanche.ca, per the [data policy](https://avalanche.ca/data-sharing-policy)

> I run a private, non-commercial household weather display near Nelson. I’d like to compare the MSC Mountain Weather Forecast for Kootenays and South Rockies with two numerical forecasts at Whitewater. Results would remain private, with no redistribution or machine learning.
>
> Is there an approved feed and written permission for attributed regional commentary, timing, freezing levels and any snow amounts in a memory-only display? May we also show the existing point bulletin’s weather section beside our model comparison? Please advise on current API keys, allowed polling, caching, derived comparisons, credits and any separate MSC approval.
>
> Could you confirm issue and revision times, Pacific offsets, seasonal dates, regions, elevation and accumulation periods, and whether the app’s treeline data is available? Separately, could we obtain December 2026 as-issued history, particularly the December 29 issue for December 30, with revision times and terms for limited private verification and deletion? Thank you.
