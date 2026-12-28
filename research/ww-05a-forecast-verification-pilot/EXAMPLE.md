# SYNTHETIC demonstration only

Fabricated data throughout. No evidence of local skill. Context outside v1 follows.

`{"synthetic_only": true, "gfs_hours": [72, 22, 50, 0], "station_age_min": {"nelson": 5, "lodge": 116, "summit": 176, "official": 1020}, "measured_inversion": null, "ready": true, "drops_since_start": 0, "used_budget_mib": [2.14, 512]}`

## SYNTHETIC compact diagnostic stdout

```json
{"study":"WW05A/1","verification":"unscored","models":{"ifs":{"n":195,"distinct":192,"reused":3,"cycles":null,"utc":["2026-12-04T00:02Z","2026-12-27T21:06Z"],"whole24_n_utc":[195,"2026-12-04T00:02Z","2026-12-27T21:06Z"],"days":[25,25],"per_day":7.8,"interval_h":[3.0003,3.0003,3.0003],"idle_h":2.283,"suspect_slots":0,"idle_slots":0,"gaps6":0,"writer_flags":0,"out_of_order":0,"lag_s":[2.0,2.0,2.0],"negative_lag":0,"lag_gt60":0,"changes":[191,96,0,0,0,95,3],"numeric_slots":{"lodge.temperature_2m":[33150,33150],"lodge.snowfall":[33150,33150],"lodge.wind_speed_10m":[33150,33150],"nelson.temperature_2m":[33150,33150],"nelson.snowfall":[33150,33150],"nelson.wind_speed_10m":[33150,33150]},"lodge_snow":{"numeric":33150,"slots":33150,"leading":0,"inside":0,"tail":0,"empty_slots":0,"axis_holes":0,"no_next":0,"full24":195,"full48":195,"40of48":0,"tail8_only":0,"common":32407,"changed":3156},"phase_n_median":{"0":[98,169.0],"3":[97,169]},"grid_n_ok_lodge24_late":[191,191,191,0]},"hrdps":{"n":195,"distinct":192,"reused":3,"cycles":null,"utc":["2026-12-04T00:02Z","2026-12-27T21:06Z"],"whole24_n_utc":[195,"2026-12-04T00:02Z","2026-12-27T21:06Z"],"days":[25,25],"per_day":7.8,"interval_h":[3.0003,3.0003,3.0003],"idle_h":2.281,"suspect_slots":0,"idle_slots":0,"gaps6":0,"writer_flags":0,"out_of_order":0,"lag_s":[2.0,2.0,2.0],"negative_lag":0,"lag_gt60":0,"changes":[191,96,96,0,0,95,3],"numeric_slots":{"lodge.temperature_2m":[8088,9360],"lodge.snowfall":[8088,9360],"lodge.wind_speed_10m":[8088,9360],"nelson.temperature_2m":[8088,9360],"nelson.snowfall":[8088,9360],"nelson.wind_speed_10m":[8088,9360]},"lodge_snow":{"numeric":8088,"slots":9360,"leading":0,"inside":0,"tail":1272,"empty_slots":0,"axis_holes":0,"no_next":0,"full24":195,"full48":0,"40of48":99,"tail8_only":99,"common":7475,"mask_changes":573,"changed":765},"phase_n_median":{"0":[98,39.0],"3":[97,42]},"grid_n_ok_lodge24_late":[191,191,191,0]}},"days_both":25,"overnight":{"n":24,"both":23,"only":[0,0],"abs_cm":1.697,"ifs":[9,5,4,2,0,0],"hrdps":[10,5,4,3,2,1],"joint":[9,5,4,2,0,0],"split":[1,0,0,1,2,1],"last_step_n":[23,23],"last_step_flips15":[[0,1],[0,1]]},"day24":{"n":24,"both":23,"only":[0,0],"abs_cm":1.804,"ifs":[12,6,4,4,2,1],"hrdps":[13,7,5,4,2,1],"joint":[12,6,4,4,2,1],"split":[1,1,1,0,0,0],"last_step_n":[23,23],"last_step_flips15":[[0,0],[0,0]]}}
```

## SYNTHETIC overnight ending Dec 20 at 09 Nelson

Hours before start | IFS cm | HRDPS cm | absolute difference cm
---:|---:|---:|---:
96 | 21.04 | — | —
72 | 32.32 | — | —
48 | 22.12 | — | —
36 | 32.75 | — | —
24 | 31.02 | — | —
12 | 27.03 | 41.28 | 14.25
7 | 20.88 | 37.67 | 16.79
6 | 20.88 | 37.67 | 16.79
0 | 22.25 | 40.16 | 17.91

## SYNTHETIC Lodge overnight decisions at 16 Nelson

Tier (cm) | IFS | HRDPS | joint | split | joint count
---|---:|---:|---:|---:|---
>0 | 9 | 10 | 9 | 1 | ▰▰▰▰▰▰▰▰▰
≥5 | 5 | 5 | 5 | 0 | ▰▰▰▰▰
≥10 | 4 | 4 | 4 | 0 | ▰▰▰▰
≥15 | 2 | 3 | 2 | 1 | ▰▰
≥25 | 0 | 2 | 0 | 2 | —
≥40 | 0 | 1 | 0 | 1 | —

23 complete pairs in 24 targets. All tiers use complete pairs.

## SYNTHETIC Nelson °C on common hours only

Lead | targets | forecast pairs | scored | method | bias | MAE | RMSE | median AE
---:|---:|---:|---:|---|---:|---:|---:|---:
6 | 336 | 336 | 322 | ifs | -0.385 | 0.672 | 0.802 | 0.600
6 | 336 | 336 | 322 | hrdps | 0.615 | 0.765 | 0.935 | 0.700
6 | 336 | 336 | 322 | equal | 0.115 | 0.640 | 0.713 | 0.700
12 | 336 | 336 | 322 | ifs | -0.391 | 0.689 | 0.813 | 0.600
12 | 336 | 336 | 322 | hrdps | 0.609 | 0.758 | 0.937 | 0.600
12 | 336 | 336 | 322 | equal | 0.109 | 0.649 | 0.721 | 0.700
24 | 336 | 336 | 322 | ifs | -0.412 | 0.687 | 0.811 | 0.600
24 | 336 | 336 | 322 | hrdps | 0.588 | 0.734 | 0.913 | 0.500
24 | 336 | 336 | 322 | equal | 0.088 | 0.629 | 0.704 | 0.700

Synthetic hourly errors share weather and targets. Ranking withheld.
