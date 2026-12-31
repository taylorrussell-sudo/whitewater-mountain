# Fabricated December-like case only

Run `python3 -B -m analysis.snowstudy.test_replay` at repository root. No snapshot required. Synthetic Lodge guidance is below a hypothetical 6 cm daily report at a different elevation with unknown interval. The illustrative report cannot verify either forecast. A synthetic late update crosses 5 cm after the 21:00 decision. At exactly 22:00 ingestion is still one microsecond away. At 06:00 the remaining prediction falls to zero with no same-hour revision. No actual December findings follow.

```text
SYNTHETIC ONLY
WW10A | Lodge | through 2026-12-30T09:00:00-07:00 | unscored | Nelson local
2026-12-30 cm. IFS then HRDPS. got DDTHH:MM day night left change half tier
* retained/mixed  = reused payload  ~ near freezing  - unavailable
left = complete hours within day. change vs prior vintage on same left hours.
half = DDTHH reaching half of left. pair = left agreement, leader, gap.
27T09:00 | absent | absent | missing - -
28T09:00 | absent | absent | missing - -
29T05:00 | absent | absent | missing - -
29T08:05 | 29T06:00 2.50 1.50 2.50~ - 30T06 1 | 29T06:00 1.20 1.20 1.20 - 30T06 1 | moderate ifs 1.30
29T09:00 | 29T06:00 2.50 1.50 2.50~ - 30T06 1 | 29T06:00 1.20 1.20 1.20 - 30T06 1 | moderate ifs 1.30
29T12:00 | 29T11:00 2.50* 1.50 2.50 0.00 30T06 1 | 29T11:00 1.20* 1.20 1.20 0.00 30T06 1 | strong ifs 1.30
29T16:00 | 29T11:00 2.50* 1.50 1.50 0.00 30T06 1 | 29T11:00 1.20* 1.20 1.20 0.00 30T06 1 | strong ifs 0.30
29T18:00 | 29T17:00 2.00* 2.00* 2.00 0.50 30T06 1 | 29T17:00 1.00* 1.00* 1.00 -0.20 30T06 1 | strong ifs 1.00
29T20:00 | 29T17:00 2.00* 2.00* 2.00 0.50 30T06 1 | 29T17:00 1.00* 1.00* 1.00 -0.20 30T06 1 | strong ifs 1.00
29T21:00 | 29T17:00 2.00* 2.00* 2.00 0.50 30T06 1 | 29T17:00 1.00* 1.00* 1.00 -0.20 30T06 1 | strong ifs 1.00
29T22:00 | late_or_clock | late_or_clock | missing - -
30T00:00 | 29T22:00 6.00* 6.00* 6.00 4.00 30T06 2 | 29T22:00 1.00* 1.00* 1.00 0.00 30T06 1 | split ifs 5.00
30T03:00 | 29T22:00 6.00* 6.00* 6.00 4.00 30T06 2 | 29T22:00 1.00* 1.00* 1.00 0.00 30T06 1 | split ifs 5.00
30T05:00 | 30T04:00= 6.00* 6.00* 6.00 0.00 30T06 2 | 30T04:00 1.00* 1.00* 1.00 0.00 30T06 1 | split ifs 5.00
30T06:00 | 30T04:00= 6.00* 6.00* 0.00 0.00 - 0 | 30T04:00 1.00* 1.00* 0.00 0.00 - 0 | strong tie 0.00
30T07:00 | 30T04:00= 6.00* 6.00* 0.00 0.00 - 0 | 30T04:00 1.00* 1.00* 0.00 0.00 - 0 | strong tie 0.00
08:05 hypothetical prior-day totals ending 06/07/08/09 local, then 16-06 cm (* includes past)
ifs 2.50* 2.50* 2.50* 2.50 1.50
hrdps 1.20* 1.20* 1.20* 1.20 1.20
Capture sequence: sightings / selected at ingestion / reused. Largest same-left change cm at ingestion.
ifs 5/5/1 4.00 at 2026-12-29T22:00:00.000001-07:00
hrdps 5/5/0 -0.20 at 2026-12-29T17:00:00.000001-07:00
2026-12 openings | left | lead h, scheduled, IFS/HRDPS complete:up/down/flat:>=15, strong/moderate/split, gap narrower/wider
ifs month sightings 5 reused 1 first 2026-12-29T06:00:00-07:00 last 2026-12-30T04:00:00-07:00
hrdps month sightings 5 reused 0 first 2026-12-29T06:00:00-07:00 last 2026-12-30T04:00:00-07:00
72.00 31 0:0/0/0:0 0:0/0/0:0 0/0/0 0/0
48.00 31 0:0/0/0:0 0:0/0/0:0 0/0/0 0/0
36.00 31 0:0/0/0:0 0:0/0/0:0 0/0/0 0/0
28.00 31 0:0/0/0:0 0:0/0/0:0 0/0/0 0/0
24.92 31 1:0/0/0:0 1:0/0/0:0 0/1/0 0/0
24.00 31 1:0/0/0:0 1:0/0/0:0 0/1/0 0/0
21.00 30 1:0/0/1:0 1:0/0/1:0 1/0/0 0/0
17.00 30 1:0/0/1:0 1:0/0/1:0 1/0/0 0/0
15.00 30 1:1/0/0:0 1:0/1/0:0 1/0/0 0/1
13.00 30 1:1/0/0:0 1:0/1/0:0 1/0/0 0/1
12.00 30 1:1/0/0:0 1:0/1/0:0 1/0/0 0/1
11.00 30 0:0/0/0:0 0:0/0/0:0 0/0/0 0/0
9.00 30 1:1/0/0:0 1:0/0/1:0 0/0/1 0/1
6.00 30 1:1/0/0:0 1:0/0/1:0 0/0/1 0/1
4.00 30 1:0/0/1:0 1:0/0/1:0 0/0/1 0/0
3.00 30 1:0/0/1:0 1:0/0/1:0 1/0/0 0/0
2.00 30 2:0/0/1:0 2:0/0/1:0 2/0/0 0/0
ifs lead 24h complete day/night 1/1 median day-night 1.00 cm n=1
hrdps lead 24h complete day/night 1/1 median day-night 0.00 cm n=1
After lead h: openings with crossings / openings with comparisons, by >0 >=5/10/15/25/40 (tiers 1-6)
hrdps/12 0/1 0/0/0/0/0/0
hrdps/17 0/1 0/0/0/0/0/0
hrdps/24 0/1 0/0/0/0/0/0
hrdps/48 0/1 0/0/0/0/0/0
hrdps/72 0/1 0/0/0/0/0/0
ifs/12 1/1 0/1/0/0/0/0
ifs/17 1/1 0/1/0/0/0/0
ifs/24 1/1 0/1/0/0/0/0
ifs/48 1/1 0/1/0/0/0/0
ifs/72 1/1 0/1/0/0/0/0
Overlapping targets. No qualified observation or skill estimate. Open-Meteo / ECMWF / ECCC
```
