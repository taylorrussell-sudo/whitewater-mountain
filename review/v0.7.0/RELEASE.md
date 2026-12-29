# v0.7.0 · Release and recovery gates

**Stop before production.** This branch is for review only. No installation or activation is authorized. The current authenticated host rejects this application. Keep v0.6.0 and the accepted host together.

|Identity|Immutable reference|
|---|---|
|Mountain candidate, CLI 0.7.0|`9d991908c9292e72c94ab619a7cc8f55209aff40`|
|Accepted application and rollback, CLI 0.6.0|`d114cfc567e660edf4edf35c2a7982280dad5a2c`|
|Approved study, preserved separately|`32d58c0c5d7dd58740c44d846fc68b2d4849c237`|
|Reviewed host and documented merge|`26b28ce79e1b7cca13f111d70fb0087e71b11009` and `43c3968936ccac07d2bf2dd115a072e774f52126`|
|Unchanged upgrade utility SHA-256|`ccc2478ab948257b04c46f5eee4fc650b670f1029ee6305cf98d8beccc2a33af`|

The candidate is the application commit. Later evidence and handoff commits are outside the runtime archive. PR metadata identifies the review HEAD. If a later merge creates a different installation identity, requalify that exact SHA, archive contents, CLI version, served pairs and recovery record. No moving branch is a release identity.

## A · Mountain owner

- Runtime changes are `index.html`, `mountain_service/dashboard.js` and `mountain_service/__init__.py` only. No new build step, Python dependency, data path, migration, configuration key, flag, origin, port, unit, ingress or collector. Webcams and both guidance products retain their independent opt-ins. Static feedback remains simulated.
- Tests and evidence are in `tests/` and `review/v0.7.0/`. The five root project documents and the dated handoff describe the changes. No research branch, archive interface or infrastructure edits.
- The [stage check](stage_test.py) used the repository copy of the pinned utility against both commits in disposable directories. It validates archived paths, modes, blob identities and the CLI version. Runtime selection remains `index.html`, `mountain_service` and `poc`. The [release manifest](release.json) records the baseline → candidate → baseline exercise, including runtime Git object IDs and the exact HTTP response lengths and hashes. The stage check started the isolated loopback server from each archive twice, once per webcam setting. It verified no-store, MIME, CSP camera scope and the two served documents plus the script with system sha256sum. Both baseline stages were identical. This reproduces rollback staging only. No systemd action, switch, rollback journal or live backup interaction occurred.
- Reconcile runtime differences with the [manifest](manifest.json) and review the [test limitations](TESTS.md). Compare the review HEAD against the immutable candidate with the read-only checks below. An empty diff across all three paths verifies that evidence commits did not change the runtime. The release manifest must reproduce without edits. Any later runtime change requires fresh approval of every affected identity.

```sh
git diff --exit-code 9d991908c9292e72c94ab619a7cc8f55209aff40 HEAD -- index.html mountain_service poc
python -B review/v0.7.0/stage_test.py | diff review/v0.7.0/release.json -
```

## B · Infrastructure owner

Prepare a separate PR implementing [the exact dual-version contract](HOST.md). Test both camera variants of both versions and all negative cases in the HA lab. Require independent review of permissions, private session checks, CSP, memory-only guidance and recovery. Qualify external viewer return separately. Address/copy remains the safe fallback in embedded and fullscreen sessions. Do not broaden the kiosk allowlist or iframe sandbox.

Before any authorized host installation, verify a targeted encrypted restoration of the accepted pair. Preserve the pinned release, the original host, dashboard, resource registration and session policy. Install the reviewed dual host **first** with the existing v0.6.0 service still selected. Verify the native and authenticated v0.6.0 paths, restricted accounts, guidance and camera controls, frame recreation and recovery. If this fails, restore the prior host while Mountain stays at v0.6.0. Stop the release.

## C · Joint acceptance, under separate approval

1. Confirm the installed dual host identity and v0.6.0 acceptance, clean recovery journal, lock behavior, current encrypted checkpoint, exact restore receipt and operator approval. Verify target release and rollback are available. Reproduce paired recovery in isolation before activation.
2. Only after the preceding gates, activate the single approved Mountain SHA with the pinned compatible utility. Preserve current configuration and permissions. Confirm CLI version, served hashes, health, source timestamps and live reader behavior. Check through native desktop, Chromium kiosk and authenticated Companion routes without exposing a new endpoint.
3. Measure actual wall content height and dock, both themes, across-room amount/date recognition, camera return, touch, external copy and loss of focus. Test wake and outage recovery, one weather/status cycle, manual refresh cooldown, late delivery, bulletin expiry, PNG correction, app backgrounding, reconnect, revoked session and resource caching. Verify neighboring HA routes and Pi memory responsiveness under sustained use. Observe existing archive writer health without changing it. Explicitly accept or roll back.
4. Following successful acceptance, require a new encrypted checkpoint and isolated targeted recovery of the accepted combination. Keep v0.6.0 tuple support during the rollback period.

## Backup and rollback

The application adds no durable data and needs no backup include or exclude changes. Verify coverage of the actual release identity and selector, exact application configuration, environment, units and drop-ins, ingress, firewall, existing recovery records and upgrade tool. Reconstruct immutable code from a verified source if it is intentionally outside the backup. Privately verify HA configuration, credentials, authorized viewers, custom component including compiler and bridge, frontend resource bytes and registration, dashboard definition and original view. Validate owners, modes, digests and compatibility against the selected encrypted snapshot. Keep identifiers and secrets in private records. Require the existing exact-path, exclusion, template and receipt checks. An archive-only restore cannot recover the host.

Keep independently installed archive v1 and its existing separate consistency and encrypted recovery procedure untouched. No archive migration, reader, cadence change, backfill, database downgrade or deletion. Preserve existing exclusions for transient caches, imagery, guidance and scratch. No new provider data in backups or Git.

For a Mountain regression, failed health check, rejected renderer, authorization or provider regression, keep the dual host in place. Use the existing verified rollback path and journal to restore the accepted v0.6.0 release and configuration. Recheck both routes, camera/guide boundaries, service health and archive continuity. Restore the prior single-version host only **after** v0.6.0 is verified and only if necessary. If automated rollback or recovery validation fails, preserve the journal and escalate to the approved manual recovery procedure. Never force a selector or bypass a restore gate.
