# Offline snowfall attribution handoff

**Completion** 2026-12-09T08:32:42-07:00 (America/Vancouver)

**Repository and draft** [Whitewater Mountain PR #38](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/38), branch `research/snowfall-attribution`. Base `db65ddce218f77502ca67d30af48278af5c74ee5`. Implementation commit `eb7d281aa0afa1c63938192387e7c91d99a76453`.

**Status** Draft research and fixture-driven visual review. No merge, publish, installation or production verification.

## Work

- Add an hourly point-product ledger, detached archive replay, exact-run elevation and cycle controls, and a profile context helper. Expose common coverage, signed and absolute contributions, and closure. [Offline procedure](../analysis/README.md#reconcile-the-snowfall-difference-at-a-point)
- Reconcile the published 42-hour Lodge comparison at +10.78 cm HRDPS minus IFS, +8.92 cm amount and +1.86 cm solid fraction. The separate Nelson HRDPS elevation option changed snow water by −13.3 mm at fixed precipitation over +1 to +48 h. IFS exact initialization and native control are unavailable. [Event evidence](../research/snowfall-attribution/events.md)
- Add seven synthetic scenarios to the existing Forecast snow detail through a loopback runner. Screenshots show wall and mobile light and dark themes. [Visual review](../review/snowfall-attribution/README.md)
- Document production and expanded archive field availability, bounded future acquisition and the independent observation and held-out verification plan. [Backlog](../BACKLOG.md) · [Verification plan](../research/snowfall-attribution/verification.md)

## Verification and limitations

- Cloud Linux x86-64, Python and installed Chromium. 45 analytical tests and 46 existing dashboard regressions passed. Synthetic Chromium checks passed at 320, 390 and 1920 CSS px in the documented theme matrix. Checked numerical closure, incomplete fields and windows, exact and unknown initialization, profile gaps, keyboard controls and touch target size.
- The first sandboxed browser launch could not open local sockets. The approved loopback run passed. Analysis discovery could not import the namespace package, so the test modules were selected explicitly and passed.
- Actual December and regional evidence is reproduced from published study aggregates. No additional saved real editions were available in workspace scratch to rejoin hourly. Only one Lodge snowfall event supports a complete IFS/HRDPS depth ledger, and its cycle comparison is unequal in provenance. Neither model was scored against a qualified fresh-snow observation. No physical device acceptance.
- Runs against real data must use verified detached copies, keep inputs and detailed reports private, and apply the study cutoff and age screen. The repository contains original synthetic inputs only. Deployment, archive writers, backups and the Whitewater clock gate were outside this draft.

**Rollback** Close the draft or revert its commits if ever merged. No operational rollback applies.

**Next step requiring separate approval** Review the interpretation and obtain station-specific Rixen Creek cutoffs and observation method before scoring. Independently qualify Whitewater plot intervals and exact-cycle event acquisition, including provider permissions and limits, before further external data work.
