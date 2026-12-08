# Codex handoff · Whitewater Mountain v0.5.3

Completed **2026-12-07T21:03:09-07:00** (America/Vancouver). Prepared the next compatible release after reviewing merged PRs #26–30, the backlog, data-source notes and verification studies. [Draft PR #31](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/31)

## Repository and release status

Repository `taylorrussell-sudo/whitewater-mountain`, branch `feature/v0.5.3-snowfall-outlook`. Main base `a21ea4b61e866e54bfd16da203529bee50dd493f`, implementation and evidence commit `8be83c1aec0af7530f77aa6f508abf8811411497`. v0.5.3 is proposed and committed. Production v0.5.1 remains operational. Merged v0.5.2 awaits deployment and physical acceptance. This work used the development checkout and synthetic loopback services.

## Changes and decisions

- Put resort-reported overnight and 24-hour snow and base depth alongside Lodge's evening-to-opening forecast. Use 4 p.m. to the next assumed 9 a.m. opening in Nelson civil time. Use the remaining complete preceding-hour bins only. Keep measured snowfall and model totals separate because the resort's accumulation cutoff remains unverified.
- Compare IFS and HRDPS over identical before-lifts, 24-, 48- and 72-hour periods. Label single-model guidance and suppress a total with any missing required bin. The Overview span represents model disagreement. Forecast retains the attributed IFS weekly outlook and existing rolling powder alert.
- Highlight atmospheric GFS crossings and shaded coverage below the lowest usable sample. Keep multiple crossings, exact-zero bands and separate unavailable and insufficient states. The surface estimate remains clock-gated and off by default.
- Plot Nelson and Lodge model air temperatures and available fresh measured dots. Display latest Summit Top measurement and valid time without model guidance. Keep existing temperature-contrast analysis in Forecast details. The research still lacks qualified paired fresh-snow intervals and independent Whitewater station-clock evidence.
- Updated requirements, backlog, service guidance and release notes. Twelve synthetic screenshots cover Overview and Forecast in light and dark modes. [Review and window definitions](../review/v0.5.3/README.md) · [Release notes](../CHANGELOG.md) · [Backlog](../BACKLOG.md)

## Verification

- Cloud x86-64 with installed Chromium. All **46 browser tests** passed, including wall theme protocol, kiosk fixture clearance and touch webcam regression checks. All **11 private dashboard tests** passed again with the final extreme-snow and unavailable-profile fixtures. Captures and layout assertions passed at **1920 × 1080**, **1920 × 900** and **390 × 844**. Browser tests also checked 320 px width.
- **53 of 56 service tests**, **16 prototype tests**, **24 offline analysis tests** and **40 of 42 Pi utility tests** passed. Five optional checks skipped because this environment lacks the configured Nginx and Restic binaries or the opt-in root recovery drill. The first restricted Chromium run hit the sandbox's Crashpad restriction and succeeded with the authorized loopback runner. The initial 900p layout overflow was fixed and retested. The first analysis discovery command imported tests outside their package, and the package-qualified rerun passed.
- Confirmed the CLI reports 0.5.3 and the collector, persistence, archive, API and deployment files match the requested base. The tests and visual evidence used synthetic data. Pi preflight, installed-frame acceptance and live recovery were outside this development run.

## Operations and acceptance

No provider calls, collection schedule, archive handoff/schema, dependency, ingress, kiosk or backup architecture changes. For a separately approved future activation, use the permanent upgrader and the verified pre-upgrade System snapshot. Keep the independently pinned forecast archive in place. The schema-compatible app can roll back to the previous release with its existing state. Reject a pending candidate through the existing utility if physical checks fail. Finalize only after physical acceptance and the established System restore verification. [Upgrade safeguards](../deploy/pi/README.md#one-command-activation-for-a-reviewed-release) · [Archive operations](../deploy/pi/forecast-archive.md)

Independent review and separate activation and physical-acceptance approval are pending. Closing the draft withdraws the candidate. If approved and merged later, reverting the PR removes the proposed application change.
