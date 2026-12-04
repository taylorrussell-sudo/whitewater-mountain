# Whitewater Mountain forecast archive installation adapter

Completed at `2026-12-03T22:31:02-07:00` (America/Vancouver). Prepare a reversible adapter for the confirmed Pi backup architecture and keep production outside the work.

## Repository and status

- Branch `feature/forecast-archive-installation` starts at `36fc3949c00946225efd8cc694386ddfb4c2a645`. Verified implementation `be92857eae8bd329fa12c8930e1d28174debe94a`. [Draft PR #23](https://github.com/taylorrussell-sudo/whitewater-mountain/pull/23)
- Owner reports production v0.5.1 finalized and physically accepted, with the writer absent and handoff off. This candidate was committed and proposed. No merge, deployment, production access, live backup change or enabled collection occurred.

## Changes and validation

- The standalone adapter checks the reviewed shell structure and private digests, pins the archive runtime independently, and atomically installs the writer and System hook. It keeps the existing category selection, relative System prefix, shared lock, credentials, alerts and outer timeouts. It requires one exact verified empty System snapshot before activation. A second verified snapshot includes both existing forecast sources and the activated policy. [Installation commands and recovery procedure](../deploy/pi/forecast-archive.md)
- 41 Pi/upgrader tests passed, including the seven installer tests. The installer tests were rerun after the final preparation change. 16 archive tests passed in Cloud and the explicit root cross-UID test passed in an isolated offline x86-64 guest. Real Restic recovered the usual Mountain files, including the new app drop-in after activation, from mixed-path System snapshots. The rendered unit and seven runbook shell blocks passed local validation. [Test evidence](../review/forecast-archive-installation/README.md)

## Approval and rollback

- Privately verify the installed script and wrapper and its actual effective wait. Review exact staging and restore paths, alert delivery and timeout headroom. Complete the bounded ARM64 sandbox, disk and recovery checks during a separately approved migration. The installer does not inspect the private wrapper configuration automatically.
- Preserve the prior verified encrypted checkpoint and root-private script copy. Use the adapter's rollback to restore the original System invocation, remove handoff and stop the writer while retaining its pin, data and snapshots. The dashboard upgrade workflow remains separate.
