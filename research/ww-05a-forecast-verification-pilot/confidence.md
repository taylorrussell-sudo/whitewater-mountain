# From forecast comparison to confidence

Proposed research gates only. No change to dashboard semantics, runtime interfaces, collection or weighting. Distinguish data quality, forecast behaviour, error against observations and calibration. A small model difference can coincide with large common error. Retain both amounts, time support, data age and reason for abstention.

| Stage and possible statement | Required evidence and effective sample | Validation, frequency, suppression and disclosure |
|---|---|---|
| A · “Both reach 15 cm” or “models agree on amount” | No observations. One current complete pair at identical site, cutoff, window and units. State joint/split at each tier. For similar amounts require same tier and absolute spread ≤max(1 cm, 15% of larger), proposed. | Recompute at each capture and expiry, replay exact decimal boundaries. Any split overrides generic agreement. Both zero → both forecast dry. One model → name it, suppress agreement. Neither → insufficient. Shared conversion, local skill unknown. No probability. |
| B · “Stable”, “trending snowier” or “trending drier” | No truth for descriptive change. Require ≥3 usable decision vintages per named model spanning ≥12 h, separated ≥3 h, with independent evidence of refreshed overlapping guidance (changed numeric meteorological fields on the same hours or confirmed new cycles). Axes, hashes and identical retrievals alone do not count. | On each new vintage compare **same entire interval**. Proposed stable if total range ≤1 cm, no tier crossing or timing shift. Trend requires two same-direction increments and net ≥3 cm, annotate crossings. Recheck tolerances on a month of eligible history before display. Conflicting signals → name models separately. Unknown initialization disclosed. |
| B · “Storm timing shifting” or “timing uncertain” | No truth required for scenario comparison. Two qualified wet vintages of a model, or one matched pair, ≥5 cm each, complete hourly profiles. Compare weighted midpoint shift or difference ≥3 h. | Recompute per update. Inspect peak and weighted median as robustness checks, suppress directional claim on multi-peak ambiguity, coarse resampling, edge truncation or low totals. Show disagreement in hours, no observed timing guarantee. |
| B · “Converging” or “diverging” | No truth. ≥3 refreshed four-way comparable pair snapshots over ≥12 h on same window. Absolute spread moves monotonically in two steps with net change ≥3 cm. | Recompute per update. Require both contributing models refreshed over span, no substitution. Never call convergence improved skill. Suppress if schedule offsets, changed cell or gaps explain signal. |
| C · “Similar forecasts historically overpredicted” | Qualified board data at same site/window, forecast-selected regime fixed in advance. Proposed ≥30 effective comparable blocks including ≥10 out of time plus replication in another untouched season. | Paired block 95% bias interval above a predeclared useful margin, show bias, range, years and effective n. Reassess monthly for drift and each season for full validation. Withhold for unstable sign, changing instruments/models, poor coverage, post hoc similarity or sensitivity to one storm. |
| D · “Probability of ≥15 cm” | Independent event labels, complete prior predictors and genuinely out-of-time probabilistic forecasts. Proposed ≥100 effective training blocks, ≥50 later effective test blocks including ≥20 event and ≥20 nonevent blocks, additional independent season. Per displayed probability band require ≥30 effective evaluations and 95% interval half-width ≤0.10, otherwise pool in advance or abstain. | Check calibration and Brier skill against climatology and available raw probabilistic baseline, blocked by storm, by lead and season. Require stable positive skill, no important reliability defect, report observed rate interval and support. Check drift monthly, refit only on reviewed version/season boundaries and retest on new future data. Suppress unsupported tiers and extrapolation. |
| D · weighted guidance | Qualified observations, train/holdout and replication per [verification](verification.md). ≥30 blocks including 10 holdout is only an exploratory floor. | Compare held-out losses to individual and equal blends. Re-evaluate each winter and on provider/site changes. If gains uncertain or one model missing, suppress blend and show available raw guidance. Include validation period and loss uncertainty. |

All proposed numerical display tolerances and stricter probability floors are design choices for review, without inferred local optimization. Verify A/B wording with blinded examples including failed thresholds, changed windows and extended-only cases. Review against subsequent revisions before claiming predictive usefulness. “Insufficient history” applies whenever the target, cutoff, comparable updates or an evidence gate fails. Suppress unstable labels around stale transitions. Phase sensitivity near freezing, terrain mismatch, recent disagreement and competing peak times can be described separately. A near-zero air sample alone cannot diagnose precipitation type. Missing profile data conveys no reassurance.

### Illustrative future view model

Static **synthetic** design example for independent UI review. A future UI could consume the following conceptual fields from its own reviewed code. No new interchange or endpoint. Real values would require site, time, expiry and permission checks.

```json
{
  "example": "synthetic",
  "site": "Lodge",
  "support": "(16:00,09:00] Nelson",
  "cutoff_utc": "2026-12-19T23:00Z",
  "end_utc": "2026-12-20T16:00Z",
  "expires_utc": "2026-12-20T00:00Z",
  "coverage": "complete pair",
  "cm": {"ifs": 14, "hrdps": 17},
  "at_least_15_cm": "split",
  "revision": "insufficient history",
  "skill": "unverified",
  "probability": null,
  "caveat": "Shared nominal conversion. Model cycles unknown."
}
```

No paths, hashes, raw histories, machine identities or station records. Stale or absent view → no claim. Keep official observations separate from forecasts and forecast uncertainty separate from avalanche information.
