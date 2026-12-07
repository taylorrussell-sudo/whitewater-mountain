# Nelson winter forecast verification · December 7, 2026

Research starts from main `27d4c777abe9a67227a797d2191d5a867025850e` after PR #28. The operator reported a verified Pi archive snapshot, 23 captures from each model over 66 hours, and eligible forecasts for all 41 targets at all three cutoffs. There were 23 eligible Nelson observations, all above +1°C, and 18 missing. Prospective IFS MAE was 1.92/1.92/1.82°C at the 6/12/24-hour cutoffs. HRDPS MAE was 1.16/0.93/1.31°C. These are operator-reported aggregates. The retrospective study below uses public historical forecast data and does not use the Pi archive.

- [Locked winter windows and requested periods](study.json)
- [Coverage, scores and interpretation](results.md)
- [Regional mountain verification feasibility](mountain-stations.md)
- [Operator commands for retrospective studies and renewed observation editions](../../analysis/README.md)

The 2025–26 sample supports further investigation of regime- and clock-dependent errors. Compare future candidates against the equal-weight mean as well as each individual model. Keep operational model presentation separate. The 2024–25 IFS Previous Runs gap and the lack of matched winter HRDPS Single Runs leave a two-winter comparison and shorter-lead claims unresolved. The first priority remains a renewed observation edition for a fixed prospective window and additional independent weather episodes.

Keep compact ECCC WCS qualification, Whitewater station-clock determination and WEonG snow-level integration on the backlog. Hall Creek and Southridge remain research sources. The Whitewater clock gate remains off. This PR changes development tools and documentation. Production, provider budgets, archive schema, writer and backups were outside the work.
