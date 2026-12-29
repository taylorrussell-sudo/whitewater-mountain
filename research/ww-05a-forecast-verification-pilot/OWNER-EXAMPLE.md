# SYNTHETIC · December 28 owner diagnostic

Fabricated 396-sighting example. No private data or observed skill. The final JSON line and the text come from the same analysis.

```text
Whitewater | detached v1 through 2026-12-28T15:29Z | forecasts only
IFS then HRDPS. No observed skill or known initialization. - = unavailable.
IFS  2026-12-04T07:02Z to 2026-12-28T13:06Z  25 Nelson dates
  198 captures, 195 unique revisions, 3 reuses
  Of 197 adjacent pairs, 3 identical, 194 axes moved, 97 unchanged on shifted overlap, 97 with value changes, 0 no numeric overlap
  Changed/common numeric bins across fields 41794/197448, mask changes in 0 pairs, grid changes in 0
  Hours median/p95/max 3.0003/3.0003/3.0003, idle 2.382, gaps >=6h 0, writer flags 0
  Possible missed 3h checks inside/after history 0/0 (schedule unknown)
  Snow leading/interior/tail/all-null slots/axis holes  Lodge 0/0/0/0/0  Nelson 0/0/0/0/0
  Lodge consecutive whole snow hours after ingest median/p95/max 168.0/168/168
HRDPS  2026-12-04T07:02Z to 2026-12-28T13:06Z  25 Nelson dates
  198 captures, 195 unique revisions, 3 reuses
  Of 197 adjacent pairs, 3 identical, 194 axes moved, 95 unchanged on shifted overlap, 97 with value changes, 0 no numeric overlap
  Changed/common numeric bins across fields 9490/45534, mask changes in 98 pairs, grid changes in 0
  Hours median/p95/max 3.0003/3.0003/3.0003, idle 2.38, gaps >=6h 0, writer flags 0
  Possible missed 3h checks inside/after history 0/0 (schedule unknown)
  Snow leading/interior/tail/all-null slots/axis holes  Lodge 0/0/1290/0/0  Nelson 0/0/1290/0/0
  Lodge consecutive whole snow hours after ingest median/p95/max 38.0/41/41
  Lodge 40/48 tail-only/all 100/100, 43/48 tail-only/all 98/98
Lodge snow | tiers >0, >=5/10/15/25/40 cm | end 09 Nelson
16 to 09  paired 23/24, single IFS/HRDPS 0/0
  Joint yes 9/5/4/2/0/0, split 1/0/0/1/2/1 on pairs
  Lead to start | both | IFS then HRDPS n/equal/mean absolute change cm | early >=5 cm n/up/down
   6h -> 0h       23   23/14/0.475 | 5/2/3     23/13/0.638 | 5/2/3
  12h -> 0h       23   23/14/0.756 | 5/1/4     23/13/0.715 | 5/1/4
  24h -> 0h       22   22/11/1.425 | 6/2/4     22/11/1.637 | 6/2/4
  36h -> 0h        0   22/12/1.675 | 6/2/4     -
09 to 09  paired 23/24, single IFS/HRDPS 0/0
  Joint yes 11/6/5/4/2/1, split 1/1/1/0/0/0 on pairs
  Lead to start | both | IFS then HRDPS n/equal/mean absolute change cm | early >=5 cm n/up/down
   6h -> 0h       23   23/12/1.076 | 7/3/4     23/11/1.703 | 7/4/3
  12h -> 0h       22   22/10/2.22 | 7/3/4     22/10/2.752 | 8/4/4
  24h -> 0h        0   22/11/2.107 | 7/4/3     -
  36h -> 0h        0   21/10/1.465 | 6/3/3     -
08-09 snow bin, next 3h update | IFS then HRDPS new sightings/equal/mean absolute change cm/reused selection
   6h ->  3h   24/20/0.057/0     24/18/0.081/0
  12h ->  9h   23/19/0.042/0     23/19/0.035/0
  24h -> 21h   23/19/0.029/0     23/19/0.037/0
  36h -> 33h   22/15/0.15/0     22/16/0.131/0
Nelson 48h [2026-12-05T08:00Z, 2026-12-07T08:00Z) 6/12/24h temperature pairs 48/48/48 of 48
Revisions and agreement share storms. Neither measures accuracy.
Need matching Nelson CS hourly temperatures or timed fresh Lodge board snow.
{"study":"WW05A/1-owner","verification":"unscored","models":{"ifs":{"n":198,"distinct":195,"reused":3,"cycles":null,"utc":["2026-12-04T07:02Z","2026-12-28T13:06Z"],"whole24_n_utc":[198,"2026-12-04T07:02Z","2026-12-28T13:06Z"],"days":[25,25],"per_day":7.92,"interval_h":[3.0003,3.0003,3.0003],"idle_h":2.382,"suspect_slots":0,"idle_slots":0,"gaps6":0,"writer_flags":0,"out_of_order":0,"lag_s":[2.0,2.0,2.0],"negative_lag":0,"lag_gt60":0,"changes":[194,97,0,0,0,97,3],"numeric_slots":{"lodge.temperature_2m":[33660,33660],"lodge.snowfall":[33660,33660],"lodge.wind_speed_10m":[33660,33660],"nelson.temperature_2m":[33660,33660],"nelson.snowfall":[33660,33660],"nelson.wind_speed_10m":[33660,33660]},"lodge_snow":{"numeric":33660,"slots":33660,"leading":0,"inside":0,"tail":0,"empty_slots":0,"axis_holes":0,"no_next":0,"full24":198,"full48":198,"40of48":0,"tail8_only":0,"43of48":0,"tail5_only":0,"common":32908,"changed":3109},"phase_n_median":{"1":[100,169.0],"4":[98,169.0]},"lodge_whole_h":[168.0,168,168],"overlap_changed_common":[41794,197448],"snow_nulls":{"lodge":[0,0,0,0,0],"nelson":[0,0,0,0,0]},"grid_n_ok_lodge24_late":[195,195,195,0]},"hrdps":{"n":198,"distinct":195,"reused":3,"cycles":null,"utc":["2026-12-04T07:02Z","2026-12-28T13:06Z"],"whole24_n_utc":[198,"2026-12-04T07:02Z","2026-12-28T13:06Z"],"days":[25,25],"per_day":7.92,"interval_h":[3.0003,3.0003,3.0003],"idle_h":2.38,"suspect_slots":0,"idle_slots":0,"gaps6":0,"writer_flags":0,"out_of_order":0,"lag_s":[2.0,2.0,2.0],"negative_lag":0,"lag_gt60":0,"changes":[194,97,98,0,0,95,3],"numeric_slots":{"lodge.temperature_2m":[8214,9504],"lodge.snowfall":[8214,9504],"lodge.wind_speed_10m":[8214,9504],"nelson.temperature_2m":[8214,9504],"nelson.snowfall":[8214,9504],"nelson.wind_speed_10m":[8214,9504]},"lodge_snow":{"numeric":8214,"slots":9504,"leading":0,"inside":0,"tail":1290,"empty_slots":0,"axis_holes":0,"no_next":0,"full24":198,"full48":0,"40of48":100,"tail8_only":100,"43of48":98,"tail5_only":98,"common":7589,"mask_changes":585,"changed":766},"phase_n_median":{"1":[100,39.0],"4":[98,42.0]},"lodge_whole_h":[38.0,41,41],"overlap_changed_common":[9490,45534],"snow_nulls":{"lodge":[0,0,1290,0,0],"nelson":[0,0,1290,0,0]},"grid_n_ok_lodge24_late":[195,195,195,0]}},"days_both":25,"overnight":{"n":24,"both":23,"only":[0,0],"abs_cm":1.697,"ifs":[9,5,4,2,0,0],"hrdps":[10,5,4,3,2,1],"joint":[9,5,4,2,0,0],"split":[1,0,0,1,2,1],"to_start":{"6":[23,[23,14,0.475,5,2,3],[23,13,0.638,5,2,3]],"12":[23,[23,14,0.756,5,1,4],[23,13,0.715,5,1,4]],"24":[22,[22,11,1.425,6,2,4],[22,11,1.637,6,2,4]],"36":[0,[22,12,1.675,6,2,4],[0,0,null,0,0,0]]},"last_step_n":[23,23],"last_step_flips15":[[0,1],[0,1]]},"day24":{"n":24,"both":23,"only":[0,0],"abs_cm":1.505,"ifs":[11,6,5,4,2,1],"hrdps":[12,7,6,4,2,1],"joint":[11,6,5,4,2,1],"split":[1,1,1,0,0,0],"to_start":{"6":[23,[23,12,1.076,7,3,4],[23,11,1.703,7,4,3]],"12":[22,[22,10,2.22,7,3,4],[22,10,2.752,8,4,4]],"24":[0,[22,11,2.107,7,4,3],[0,0,null,0,0,0]],"36":[0,[21,10,1.465,6,3,3],[0,0,null,0,0,0]]},"last_step_n":[23,23],"last_step_flips15":[[1,0],[1,1]]},"through":"2026-12-28T15:29Z","at09_next3":{"6":{"ifs":[24,20,0.057,0],"hrdps":[24,18,0.081,0]},"12":{"ifs":[23,19,0.042,0],"hrdps":[23,19,0.035,0]},"24":{"ifs":[23,19,0.029,0],"hrdps":[23,19,0.037,0]},"36":{"ifs":[22,15,0.15,0],"hrdps":[22,16,0.131,0]}},"nelson_candidate":{"start":"2026-12-05T08:00Z","end_exclusive":"2026-12-07T08:00Z","pair_hours":[48,48,48]}}
```
