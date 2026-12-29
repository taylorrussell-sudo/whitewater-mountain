# Synthetic demonstration · no measured skill

Overnight cm at 24 h decision lead. Dash means unavailable.

|Scenario|IFS|HRDPS|Mean|IFS 7:1|10:1|15:1|Cold|Crocus|Shadow|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Light|1.40|2.80|2.10|1.40|2.00|3.00|1.79|1.64|—|
|Cold dry|9.80|11.20|10.50|9.80|14.00|21.00|25.54|24.56|13.50|
|Near zero|6.30|7.70|7.00|6.30|9.00|13.50|6.13|5.89|10.00|
|Mixed|4.90|9.10|7.00|4.90|7.00|10.50|—|4.19|10.00|
|Powder|13.30|14.70|14.00|13.30|19.00|28.50|21.48|14.54|14.00|
|Major|35.00|42.00|38.50|35.00|50.00|75.00|72.46|40.80|35.50|
|Dry|0.00|0.00|0.00|0.00|0.00|0.00|—|0.00|0.00|
|Bounds|8.40|12.60|10.50|8.40|12.00|18.00|11.57|9.16|7.50|
|Trace|0.00|0.70|0.35|0.00|0.00|0.00|0.00|0.00|0.00|
|Tail|3.50|—|—|3.50|5.00|7.50|4.14|3.91|—|

## Availability and exact errors

|Candidate|Available / planned|Exact blocks|Bias|MAE|Median AE|RMSE|15 cm H/M/F/N|
|---|---:|---:|---:|---:|---:|---:|---:|
|IFS.raw|10/10|8|-0.49|1.86|1.90|2.27|1/0/0/9|
|IFS.7:1|10/10|8|-0.49|1.86|1.90|2.27|1/0/0/9|
|IFS.10:1|10/10|8|3.49|4.26|3.05|6.31|1/0/1/8|
|IFS.15:1|10/10|8|10.11|10.64|7.00|16.07|1/0/3/6|
|IFS.cold|8/10|6|9.57|10.96|6.90|16.52|1/0/2/5|
|IFS.crocus|10/10|8|2.18|3.32|2.67|4.74|1/0/1/8|
|HRDPS.raw|9/10|7|2.06|3.37|3.70|3.90|1/0/0/8|
|HRDPS.7:1|9/10|7|2.06|3.37|3.70|3.90|1/0/0/8|
|HRDPS.10:1|9/10|7|7.41|7.73|7.00|10.94|1/0/3/5|
|HRDPS.15:1|9/10|7|16.34|16.34|12.50|23.60|1/0/5/3|
|HRDPS.cold|7/10|5|16.37|16.98|12.74|24.78|1/0/3/3|
|HRDPS.crocus|9/10|7|5.47|5.99|3.78|7.99|1/0/2/6|
|mean|9/10|7|0.86|2.57|3.00|2.78|1/0/0/8|
|shadow|8/10|6|2.50|2.50|1.50|3.67|1/0/0/7|

Denominators differ. Use common support in the JSON report.

On 6 exact common blocks the rolling shadow minus mean MAE is 0.00 cm. Omitting one block gives -0.60 to 0.60 cm.

## Deliberate failure under a regime change

Fit MAE with a frozen +3.0 cm correction changes from 3.00 to 0.00 cm.

Held out MAE with a frozen +3.0 cm correction changes from 3.00 to 6.00 cm.

This two-block fit is distinct from the expanding shadow column.

## Eligibility

|Entry|Board|Event|Decision|
|---|---|---|---|
|E1|Lodge snow ruler|clear|confirmed clean start|
|E2|Lodge snow ruler|depth|verified board interval|
|E3|Lodge snow ruler|clear|new clear replaces prior start|
|E4|Lodge snow ruler|depth|verified board interval|
|E5|Lodge snow ruler|clear|new clear replaces prior start|
|E6|Lodge snow ruler|depth|verified board interval|
|E7|Lodge snow ruler|clear|new clear replaces prior start|
|E8|Lodge snow ruler|depth|verified board interval|
|E9|Lodge snow ruler|clear|new clear replaces prior start|
|E10|Lodge snow ruler|depth|verified board interval|
|E11|Lodge snow ruler|clear|new clear replaces prior start|
|E12|Lodge snow ruler|depth|verified board interval|
|E13|Lodge snow ruler|clear|new clear replaces prior start|
|E14|Lodge snow ruler|zero|verified board interval|
|E15|Lodge snow ruler|clear|new clear replaces prior start|
|E16|Lodge snow ruler|depth|thresholds only where unambiguous|
|E17|Lodge snow ruler|clear|new clear replaces prior start|
|E18|Lodge snow ruler|trace|thresholds only where unambiguous|
|E19|Lodge snow ruler|clear|new clear replaces prior start|
|E20|Lodge snow ruler|depth|verified board interval|
|E21|Summit snow plot|unknown|unknown — continuity broken|
|E22|Summit snow plot|depth|board state only — unknown — continuity broken|
|E23|Summit snow plot|depth|board state only — unknown — continuity broken|
|E24|Summit snow plot|clear|confirmed clean start|
|E25|Summit snow plot|missed|missed — continuity broken|
|E26|Summit snow plot|depth|board state only — missed — continuity broken|
|E27|Summit snow plot|approximate|approximate — continuity broken|
|E28|Summit snow plot|obscured|obscured — continuity broken|
|E29|Summit snow plot|clear|confirmed clean start|
|E30|Summit snow plot|clear|new clear replaces prior start|
|E31|Summit snow plot|depth|verified board interval|
|E32|Summit snow plot|depth|wind|
