# Forecast archive installation adapter verification

Base `36fc3949c00946225efd8cc694386ddfb4c2a645`. The owner reports v0.5.1 finalized and physically accepted, without archive infrastructure installed. Development used synthetic scripts, isolated encrypted repositories and scratch state. The production script, host, credentials, providers and backup repository were outside the work.

## Exercised behavior

| Check | Result |
| --- | --- |
| `RESTIC_PATH=<restic> python -B -m unittest discover -s deploy/pi/tests -v` | 41 passed on x86-64 Debian with Restic 0.18.0. Includes seven installer tests and 34 permanent upgrader tests. The latter include native encrypted Restic through synthetic local Rclone. |
| `RESTIC_PATH=<restic> python -B -m unittest mountain_service.tests.test_forecast_archive mountain_service.tests.test_archive_system -v` | 16 passed on Cloud. The explicitly opt-in root drill ran separately. |
| `ARCHIVE_ROOT_DRILL=1 RESTIC_PATH=/usr/bin/restic python3 -B -m unittest mountain_service.tests.test_archive_system.ArchiveIntegrationTest.test_root_cross_uid_configuration_and_archive_restore -v` | Passed in a network-disabled x86-64 QEMU guest with Debian Linux 6.12, Python 3.13 and Restic 0.18.0. The root callout restored original archive UID/GID and private modes, and its lower-privilege SQLite process saw exactly the expected locale-only environment and no supplementary groups. |
| Rendered writer unit and runbook | User-mode `systemd-analyze verify` and syntax checks on all seven Bash blocks passed. |

The installer fixtures exercised independent pin staging and its unit reference, unchanged app at install, empty verification required before activation, boot enablement and opt-in, activation with both source watermarks, and restoration of the original script after normal or interrupted operation. Changed loop, stage order, lock number, reviewed digest and incompatible timeout inputs failed before publication. A competing lock blocked both the adapter and the fixture's backup script. The local state-machine tests simulate systemd starts and restarts. The verified Git staging primitive also staged the candidate runtime and checked its Git tree, CLI version 0.5.1 and relative-System interface.

The sanitized job used the relative input `raspberry-pi-system` from its randomized stage and appended absolute archive paths to one native Restic System command. It produced the expected four tags with the existing credential context and inherited fd 9. Both successful System snapshots selectively restored the configuration set and archive. The ordinary Mountain recovery functions discovered the relative configuration and unit prefixes and verified the app files, including the activated app drop-in in the second snapshot. The empty capture list and both activated source watermarks were checked against the same archive UUID. Each milestone used one System invocation.

Missing runtime and rejected configuration staging each performed one original System backup and exited through the fixture trap with status 3. A failure after launch invoked System Restic once and exited with status 1. Other categories, shared lock and fixture emergency cleanup behavior remained in place. No retention or pruning command was added.

An early test found that umask 077 created the independent release parent as 0700. The installer now applies the service-readable mode only when creating that directory and rejects incompatible existing permissions. The Cloud container's synthetic sticky directory ownership differs from the credential validator's root expectation, so the protected-lock fixture runs under an owner-only workspace directory. The root credential-boundary test ran in an isolated guest with separate numeric IDs. Browser tests were outside this infrastructure change.

## Installed-host gates

On ARM64 inspect exact anchors, the private randomized stage, the permanent wrapper's effective wait and Restic executable in its credential context, System timeout, real alert path and restore selection. Check actual mount capacity, 16 KiB pages, the approved state ownership and sandbox behavior. Complete the two exact snapshot verification milestones and confirm dashboard health and rollback using the approved window. The x86 tests did not start the installed service, inspect the production wrapper or execute a Raspberry Pi test. [Executable runbook](../../deploy/pi/forecast-archive.md)

## Confirmed script header follow-up

The System staging anchor and fixture now include the exact logging statement between the function declaration and the local target. The shell options, lock and stage variables, fd 9 acquisition, randomized stage template, staging-before-upload order and ordered four-category upload loop were rechecked against the supplied excerpts. The patch splices only the one matched upload statement. The targeted byte-preservation test compares every byte outside that statement, including a multibyte comment, for both supported loop indentations.

The launcher imports the callable from the pinned runtime in the same interpreter that runs it. It publishes the prepared configuration only after that check. The targeted suite covers the original fallback for an absent runtime and a readable module that fails to import, with a single base System invocation and no archive configuration published. The mixed-path Restic drill retains the post-launch failure case to check that no second upload occurs. Production was outside the work.

All eight targeted installer tests passed with Restic 0.18.0, including real recovery from the empty and activated mixed-path snapshots. No unrelated regression suites ran for this follow-up.
