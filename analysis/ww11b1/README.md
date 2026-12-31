# WW-11B.1 · Offline snowfall experiments

**Use v1 for timing, revisions and raw model comparisons now.** Compare fresh-depth conversions as soon as separately supplied solid water and matched, verified boards overlap. There is no local accuracy estimate yet. An existing model can miss snow even when its conversion is exactly 7:1.

[Scientific audit and mathematics](science.md) · [Synthetic output](demo.txt) · [January protocol and roadmap](january.md) · [Verification](verification.md)

## Run a practice session

From the checkout root with Python 3.11+ and current America/Vancouver rules. Standard library only. No network, services or private files.

```bash
python -B -m analysis.ww11b1
python -B -m analysis.ww11b1 --technical
python -B -m analysis.ww11b1 --metrics
python -B -m unittest discover -s analysis/ww11b1 -t . -v
```

The first command prints 12 invented cases and a separate pilot. Read each model independently. Δ is delivered minus board, including an explicitly marked non-scoring transfer gap. S is solid water. The phase range is in mm of possible solid under a specified sensitivity. Temperatures and speeds cover hours with delivered snow, Tw covers all precipitating hours. Missing inputs can leave a range based on only some samples. The hourly audit preserves the masks. The second command shows three decimals for depths. The last report option prints full pilot metrics, including thresholds, exclusions, block errors and sensitivity. Decimal results in JSON output use strings. Input numbers must be numeric.

To exercise the file entry point with **synthetic data only** in disposable private scratch:

```bash
(
  set -eu
  umask 077
  work=$(mktemp -d)
  python -B -c 'import json; from analysis.ww11b1.demo import january; print(json.dumps(january()))' > "$work/pilot.json"
  python -B -m analysis.ww11b1 --pilot "$work/pilot.json" --technical
  python -B -m analysis.ww11b1 --pilot "$work/pilot.json" --metrics
)
```

This reads one detached JSON document, writes only stdout and shows the last included pilot opening in compact mode. Use the structured [case API](experiment.py) for separate windows. No database, recovery or production reader is installed. Keep real paths, exceptions, digests, sighting records and results private.

## Analysis edition ww11b1-1

[Executable example](demo.py) and [upstream contract](../snowstudy/contract.md). This interchange belongs only to analysis. It changes **no archive fields**. A trusted projection must first verify source, edition, units, timestamps, authorization and integrity outside this program. Metadata assertions cannot authenticate themselves.

|Input or support|Existing v1|Proposed expanded capture|Use in this edition|
|---|---|---|---|
|snowfall → snow_cm|cm|same|Required for delivered totals, timing, raw scores and paired comparison|
|snowfall_water_equivalent → solid_mm|Unavailable|Optional mm|Required independently of cm for parity, all density scenarios and partition|
|precipitation → total_mm|Unavailable|Optional mm|Required for fraction, amount/phase split and stress range. Optional for density|
|rain → rain_mm|Unavailable|Optional mm|Residual context only, never a summand or replacement|
|temperature_2m → air_c|°C|same|Required on positive S for Crocus and CLM. Optional v1 snow-hour context|
|wind_speed_10m → wind_ms|km/h|same|Divide by 3.6. Required on positive S for Crocus only|
|wet_bulb_temperature_2m → bulb_c|Unavailable|Optional derived °C|Required where P > 0 for complete phase stress test. Near-zero flag possible with P alone plus Tw|
|Model, source, rights, requested point, returned centre and elevation, version, selection policy|Required projection|same|Lock to site and source editions. Keep original metadata, point order and canonical digest privately|
|Native terrain, exact run, publication|Generally unknown|Generally unknown|Leave null. Exact run and common processing necessary for controlled site contrasts|
|UTC endpoint and support|Per field|same|Preceding hour (t−3600s,t] for cm/mm, instant t for air, bulb, speed|
|Retrieval, ingestion, sighting ID and snapshot bound|Available from verified detached edition|Required as well|Both clocks required for as-of claims. Distinguish decision, run, receipt, insertion and observation|
|GFS profile|Unavailable in v1|Separate proposed 17 pressure-level paired heights and temperatures|Optional context via [atmosphere](../atmosphere.py), independent vintage and terrain. No IFS/HRDPS phase substitution|
|Matched clean board, gauge, phase, weather-event coverage|External|External|Board required for scores. Independent observed precipitation (including rain) required for wet-event counts|

See [v1 support](../../mountain_service/archive.py#L186), [expanded projection](../../mountain_service/archive_format.py) and [qualification evidence](../../research/forecast-archive-expansion/production.md). Optional means the column or particular hours may be unavailable. A historical probe populated 40/48 HRDPS extra slots, which is no guarantee for any particular horizon. Even a valid response can have no usable Lodge snow. Keep rejected, omitted and all-null states in the private provenance record. No minimum additional meteorological fields beyond the proposed seven for this test. S alone adds conversion diagnostics to v1. P and Tw unlock phase sensitivity. Further variables or sites need separate review.

### Document layout and invariants

* Top level **plan, book, site, first, last**, optional **weather, separation**. ISO first/last are inclusive opening dates (maximum 366). One site edition per comparison. Generate every day regardless of missing forecasts or reads. Use the same synthetic or approved scope throughout.
* **plan** extends forecast-1 with edition ww11b1-1, snapshot **through**, sites and forecasts. The pilot calendar replaces tasks. Expected site includes point [latitude, signed longitude, metres], instrument, method and IFS/HRDPS specs with cell [returned latitude, longitude, returned elevation], source and version. Encode product, processing and selection policy in version. Preserve nominal 9 km ecmwf_ifs and 2.5 km gem_hrdps_continental separately. Use immutable editions, including distinct instrument/exposure changes.
* Each capture carries forecast-1 id, site, model, source, version, point, cell, rights, product **capture**, retrieved, ingested, nullable init and published, evidence for known publication and hours. Preserve UTC microseconds with explicit offsets. Unique IDs, unique UTC whole-hour ends. For any solid data require water_kind **independent_solid** and water_source **snowfall_water_equivalent**. Never derive S from D, P−rain, ratios, another model, later runs or observations. Retain untouched inputs alongside separately versioned results.
* [project_hours](forecast.py) takes already verified, increasing epoch-second times, accepted point arrays, units and valid_intervals. It returns the normalized fields above plus end. Preserve raw km/h upstream. Reject unit/support/length drift, unknown columns, booleans, nonfinite numbers, negative precipitation or speed, S > P and impossible technical ranges (cm ≤500, mm ≤1000, °C −150…70, km/h ≤600). A failed document requires quarantine and review, never silent repair or older substitution. The low-level physics helper separately exposes an inconsistency flag for investigation.
* Align each field by UTC end. Null or absent bins cannot be counted as zero. A result needs every relevant hour. Known S = 0 contributes zero depth even without T or U. A missing D leaves independent sensitivities possible but prevents a pair. A nonzero **hourly** D − 0.7 S residual preserves inspection but quarantines Crocus scoring pending precision review. Separate rounding, provider interpolation and quantization may explain differences. No post hoc tolerance. A missing bulb has no effect on density. Ignore rain for closure.
* Accumulate Decimal values before comparison. Owner depths round half up with <1 and tier-crossing guards. Δ and MAE are rounded independently. Technical displays also round, while scores use unrounded forecasts. The inherited descriptive tables use floating-point rates and some float summaries. Forecast resolution cannot be increased by displaying decimals.
* **book** extends board-1 with as_of (edition cutoff). Include source and permission metadata, exact_clock and direct booleans on each event, optional published and uncertainty_cm. See [January](january.md). **weather** holds source, continuous verification, from/to with offsets and wet pairs of timestamps. See demo.january(). Supply only verified periods independent of forecasts and residuals. Missing continuity collapses to one unresolved block. Separation 24 or 48 hours. No probabilities.

### Window and archive use

```python
from datetime import date
from analysis.ww11b1.demo import january, SITE
from analysis.ww11b1.forecast import forecast, opening
from analysis.ww11b1.experiment import case

data = january()
t = opening(date(2027, 1, 2), "night", "09")
result = forecast(data["plan"], SITE, t)   # raw rows, alternatives, timing, previous, attribution
reading = case(data["plan"], data["book"], SITE, t)
```

Construct prior civil 09 or 16 separately from opening via [WW-10A bounds](../snowstudy/replay.py). Nelson 09:00 is 16Z in January 2027. Transition days can be 23/25 hours historically. Use "night" for 16–09 or "day" for 09–09. Integer decisions mean elapsed hours before opening (e.g. 72, 48, 36, 12, 6). Use support(at,start,end) for other aware instants. A cutoff after start yields a **remaining** interval clipped to the next whole boundary, unchanged at an exact hour. No complete hour means no prediction. The dashboard's final hour in progress cannot score as a fresh full hour. No fractional prorating or subtraction of elapsed board depth.

Choose latest retrieval by decision then greatest sighting ID. Require retrieval ≤ ingestion ≤ cutoff ≤ snapshot and age ≤6 h (research rule, distinct from UI freshness). Reject drift and late/invalid clocks. No splicing or fallback. Compare the prior complete, already available retrieval over identical future support, stopping at a product/cell break. A historical comparator may be older than six hours. It supplies no missing bins. Agreement, half-mass shift, tiers and timing are descriptive. An archive sighting proves neither actual screen display nor independent model initialization.

**Future read-only procedure, subject to separate authorization**

1. Retain the [WW-05A selective workflow](https://github.com/taylorrussell-sudo/whitewater-mountain/blob/d6a58a1e3c868031c53a372b56c1c85de9868677/research/ww-05a-forecast-verification-pilot/archive.md) and [WW-10A gates](../snowstudy/operator.md). Require independent review of exact source identities, permissions, recovery scope and pinned envelope. No changes to the sealed operator command. It cannot execute these new modules. A future hook needs its own reviewed isolated bundle and synthetic probe.
2. On an approved private analysis host accept only an already verified, minimized, detached read-only edition in protected expiring scratch. Verify manifest, source/edition IDs, rights, counts, bounds, snapshot, hashes, support, grid history and known gaps. Stop on mismatch. Never point this package at SQLite, a live service, backup credentials or a repository of backups.
3. For v1 the memory-only hook **detached_v1(series, through, day, decision, period)** accepts the same validated ifs/hrdps pilot timelines and UTC microsecond through as [brief.run](../snowstudy/brief.py). It returns same-support prior changes, missing bins, peak and half-total times, positive-snow air and wind ranges, thermal classification and model disagreement. Marginal means at least one snow hour within ±1°C. Cold requires all below −1. Review large splits, threshold changes, marginal bins, timing shifts and disappearing tails first. Neither dry guidance nor agreement establishes observed phase. Repeated captures are dependent.
4. For an approved projection use the format above and read-only --pilot on a trusted bounded file. Compare raw eligible results immediately, even if S is entirely absent. Keep v1-only, expanded, retrospective and prospective cohorts separate. Preserve raw inputs, exclusions, clock audit, method SHA and private report independently. Check reproducibility, then apply the approved expiry and cleanup procedure. Never upload real input or output. No approval to recover, export, collect or retain is implied.
