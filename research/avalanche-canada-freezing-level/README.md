# Avalanche Canada weather and local freezing elevation

Research dated **December 4, 2026**. Reviewed repository baseline `6f99edd726585a3a8de4254bbc2ab0b97497cb21` on `main`. The owner reports production v0.5.1 accepted and the independent IFS/HRDPS archive installed, collecting and restored from a populated encrypted backup successfully. This sprint proposes design and implementation gates. It touched no production service, data, schedule, schema, backup or pinned archive runtime.

- [Source assessment and bounded results](sources.md)
- [Data contract, calculation and interface design](design.md)
- [Priorities, acceptance criteria and verification plan](implementation.md)

Start with an observed surface 0°C estimate from existing Nelson, Lodge and Summit observations, and clearer diagnostics for the existing GFS atmospheric profile. Keep Avalanche Canada Mountain Weather and the nearby Sherpa meteogram as official links. Use direct ECCC HRDPS fields for a separately labeled atmospheric prototype. A same-hour, one-cycle GeoMet sample found an atmospheric crossing near 1,280 geopotential metres in the Nelson column, below the GFS column's sampled lower edge. Hall Creek is a promising extra surface reference at 860 m. Its identity, reliability and use rights are separate from Apex Nordic's schematic elevation.
