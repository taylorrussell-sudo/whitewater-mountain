# Private Raspberry Pi installation

The owner reports that production v0.4.1 is operational and accepted for normal use. The reusable deployment utility is a separate review candidate. The target is a Raspberry Pi 5 with 4 GB RAM, NVMe, Raspberry Pi OS (Debian 13, ARM64), and a 1920 × 1080 Chromium touchscreen. Follow these stages after the owner approves the exact release and a maintenance window.

The Python service binds to IPv4 loopback. An optional dedicated, unprivileged Nginx instance provides trusted household LAN access. It can also receive traffic on a second loopback port from authenticated Tailscale Serve. There is no public ingress. The wall browser can use the direct loopback URL on the Pi. Keep the standalone simulation and existing simulated GitHub Pages preview until private operation is verified and the owner separately approves Pages retirement.

## 1. Preflight for the Pi

Record actual paths, ports, firewall rules, access decisions, service baselines, and backup details in the private operations handoff.

- [ ] Confirm Debian 13 ARM64 (`uname -m` should show `aarch64`), Python 3.10+ with `sqlite3`, systemd with cgroup v2, a working clock, DNS and upstream HTTPS. Check the installed Chromium build, actual 1920 × 1080 display and touch input. Verify the NVMe mount for application and state with `findmnt -T`. Check space and inodes with `df -h` and `df -i`.
- [ ] Inventory Calendar, Home Assistant, Music Assistant, the existing wall launcher, proxies and listeners, including IPv6 and containers. Check actual service names and health indicators and capture a baseline before the window. Use `ss -ltnp` and read the current firewall, route and ingress configuration. Verify every proposed port, unit name, account, path and current symlink is available or belongs to this app. Avoid global proxy, DNS, wall launcher and network changes.
- [ ] Reserve the Pi’s LAN IPv4 address in DHCP for the hardware address of the intended interface. Confirm the reservation is in the correct subnet, avoids conflicts and survives a lease renewal or reboot. Check the interface and assigned address with `ip -4 address show dev "$LAN_IFACE"`. Recheck the reservation when changing interfaces. Choose a dedicated unprivileged LAN port and an approved household source CIDR. Verify firewall filtering on the intended interface and source subnet. Check guest Wi-Fi, VLAN routing, IPv6, router port forwards and UPnP, reverse tunnels and any public proxies or Funnel rules. Binding to a LAN IP alone does not restrict routed traffic. Leave LAN ingress disabled until isolation is verified.
- [ ] If adding the edge, verify the path to a supported Nginx binary and modules. Use an available binary where possible. If absent, arrange approved provisioning that avoids starting any distro default listener or touching existing proxy configuration. The sample runs its own process, runtime directory and config. For optional Tailscale, also verify the installed CLI, current Serve and Funnel mappings, allowed identities and devices, access grants or ACLs, DNS/TLS and an unused Serve endpoint. A broadly accessible existing tailnet policy is insufficient. Leave Serve off if it would collide or require modifying an existing service.
- [ ] Verify the encrypted configuration backup, its exclusions, retention, key recovery and last successful restore drill. Identify a private drill location. Plan database or snapshot space separately if using the optional SQLite recovery procedure.
- [ ] Record which sources the owner authorizes to run continuously and read the current terms, retention and rate limits. Verify the site can be tested with no sources enabled first. [Source decisions](../../DATA_SOURCES.md)

## 2. Install the release and start locally

All values below are examples. Substitute the verified account, paths and ports everywhere, including the unit, environment and proxy files. Keep absolute data and configuration paths outside all release trees. Use paths without spaces in these templates. For an existing installation, follow the upgrade steps in section 7.

| Purpose | Example | Ownership and mode |
| --- | --- | --- |
| Immutable source releases | `/opt/whitewater-mountain/releases/v<version>-<short-sha>` | root-owned, service-readable, release directories 0755 |
| Active release link | `/opt/whitewater-mountain/current` | root-managed |
| Persistent SQLite and lock files | `/var/lib/whitewater-mountain` | dedicated service UID/GID, directory 0700 |
| Service settings | `/etc/whitewater-mountain/service.env` | root-owned 0600, read by systemd |
| Edge configuration | `/etc/whitewater-mountain/nginx.conf` and `ingress/` | root-owned, read-only to dynamic proxy user, directory 0755 and files 0644 |
| Optional LAN firewall | `/etc/whitewater-mountain/firewall.nft` | root-owned 0600, read by the firewall unit |
| Backup restore drill and optional snapshot staging | verified separate directories | private 0700 and files 0600, app maintenance user access as needed |

### Stage a reviewed release

With the merged, reviewed commit available in a trusted checkout, confirm its full SHA, version and provenance. Stage the runtime tree with the operator account first. Use an unused release path.

```sh
# Set APPROVED_SHA and APPROVED_VERSION to the reviewed release values before running.
set -eu
app=/opt/whitewater-mountain
sha=$(git --no-replace-objects rev-parse --verify "${APPROVED_SHA:?set reviewed SHA}^{commit}")
[ "$sha" = "$APPROVED_SHA" ]
short_sha=$(git --no-replace-objects rev-parse --short=12 "$sha")
release="$app/releases/v${APPROVED_VERSION:?set reviewed version}-$short_sha"
staging=$(mktemp -d)
git --no-replace-objects archive --output="$staging/release.tar" "$sha" index.html mountain_service poc
mkdir "$staging/code"
tar -xf "$staging/release.tar" -C "$staging/code"
version=$(cd "$staging/code" && /usr/bin/python3 -EsB -m mountain_service --version)
[ "$version" = "$APPROVED_VERSION" ]
```

### Prepare directories for a fresh installation

Verify the account name is unused before creating it. Reuse an existing account only if it is already assigned to this app.

```sh
conf=/etc/whitewater-mountain
state=/var/lib/whitewater-mountain
account=whitewater-mountain
sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin "$account"
sudo install -d -m 0755 "$app" "$app/releases" "$conf"
sudo install -d -o "$account" -g "$account" -m 0700 "$state"
```

### Copy the staged release

```sh
sudo mkdir -m 0755 "$release"
sudo cp -R "$staging/code/." "$release/"
sudo chmod -R a+rX,go-w "$release"
```

### Switch the active release

Use this two-step switch for installation, upgrade and rollback. For an upgrade, stop the running app and edge as directed in section 7 before switching.

```sh
sudo ln -sT "$release" "$app/.current-next"
sudo mv -Tf "$app/.current-next" "$app/current"
```

### Start a fresh installation

Copy [service.env.example](service.env.example) as the private mode-0600 `service.env`. Keep both argument lists empty. Review [whitewater-mountain.service](whitewater-mountain.service), then install the rendered copy at the verified system unit location with mode 0644. Use `systemd-analyze verify` before installing. Run `sudo systemctl daemon-reload` and `sudo systemctl start whitewater-mountain.service`. Run the HTTP readiness check below before starting the edge or enabling boot startup.

### Check HTTP readiness

An active unit can precede HTTP readiness. Run this bounded check with the verified loopback URL.

```sh
wait_for_health() {
    for attempt in 1 2 3 4 5 6 7 8 9 10; do
        if status=$(curl --noproxy '*' --silent --show-error --connect-timeout 1 \
            --max-time 3 --output /dev/null --write-out '%{http_code}' "$1") &&
            [ "$status" = 200 ]; then
            return 0
        fi
        [ "$attempt" = 10 ] || sleep 2
    done
    printf 'Health check did not return HTTP 200 after ten attempts.\n' >&2
    return 1
}
wait_for_health http://127.0.0.1:8765/healthz
```

The probe spends at most about 48 seconds on requests and waits. If it fails, stop the rollout and inspect the app unit and its journal locally. When it succeeds, confirm the dashboard loads and the API listener is loopback-only. For a fresh installation, confirm collection is off, then enable boot startup with `sudo systemctl enable whitewater-mountain.service` and confirm with `systemctl is-enabled whitewater-mountain.service`.

## 3. Add private access in stages

Use [whitewater-mountain-edge.service](whitewater-mountain-edge.service), [nginx.conf.example](nginx.conf.example) and [proxy.conf.example](proxy.conf.example) when ingress is needed. Place the rendered shared proxy snippet at the configured `proxy.conf` path, with the actual Python port. The `ingress/` directory should contain only approved rendered site files. Check all included paths. Nginx limits concurrent requests, disables access logs, and preserves Host and Origin; the Python service matches them against the explicit browser origin. The refresh POST requires that exact Origin, the custom header, an empty body and no transfer encoding. Scheduler cooldowns and source limits still apply. Same-origin checks protect browser requests from cross-site initiation. Network policy controls which clients can access the app. Local Pi processes can reach the loopback port.

**LAN.** Render [lan.conf.example](lan.conf.example) with the reserved IPv4 address, dedicated port and allowed CIDR. Use the host's verified firewall or the optional Mountain firewall below. Confirm the reserved address is assigned before starting the edge. The edge orders startup after `network-online.target`. At boot that target relies on the active network manager's wait-online configuration, so verify the address is ready on the intended interface during the reboot gate. Keep wildcard listeners, router forwards, UPnP mappings and guest access off.

Set `MOUNTAIN_EDGE_ARGS="--allow-origin http://192.0.2.10:8780"` using the actual canonical LAN URL. Traffic on this HTTP listener is unencrypted and authorized by trusted network membership. Use the same URL in Chromium. Aliases require a reviewed ingress and origin. Restart the app to load its environment and repeat the loopback health check. Verify the rendered edge unit and config before starting `whitewater-mountain-edge.service`. The unit runs `nginx -t` as its own dynamic user before startup. Leave the distro default Nginx service alone.

From an allowed LAN client, reuse the bounded check with the LAN URL plus `/healthz`. The Pi’s wall browser can use the direct loopback API URL. Complete the ingress and refresh gates below before enabling the edge with `sudo systemctl enable whitewater-mountain-edge.service`. Check `systemctl is-enabled whitewater-mountain-edge.service`.

### Optional Home Assistant iframe

The default is to deny framing. On a fresh v0.4.1 installation, use one approved `--allow-frame DASHBOARD_ORIGIN=HOME_ASSISTANT_ORIGIN` pair in `MOUNTAIN_EDGE_ARGS` for the restricted wall exception. Use the exact Mountain URL origin that the iframe loads and the verified origin of the Home Assistant page as seen in the wall browser. Include a non-default port and omit paths, fragments, trailing slashes and wildcards. The dashboard origin must be a local listener origin or an explicitly permitted edge origin. Here is a placeholder LAN configuration.

```ini
MOUNTAIN_EDGE_ARGS="--allow-origin http://192.0.2.10:8780 --allow-frame http://192.0.2.10:8780=http://home-assistant.example.invalid:8123"
```

The selected dashboard origin sends the configured Home Assistant source expression in the document's CSP `frame-ancestors` directive. It omits `X-Frame-Options: DENY` for that document so the browser can enforce the ancestor restriction. All other CSP directives, the default frame denial on other origins and routes, and the existing Host, Origin, network and refresh checks stay in force. Browser rules still apply to HTTP and HTTPS combinations, CSP source matching, and every ancestor of a nested iframe. Keep the parent origin and route private. Verify the allowed wall iframe, an unrelated parent that should be blocked, and the top-level dashboard. See the [Home Assistant wall guide](home-assistant.md) for navigation and dock setup.

During a routine upgrade, keep the installed local embedding policy and current `service.env` in place through the rollback window. An older release cannot parse the new flag. If adopting the built-in pairing afterward, review the current exception first, then back up the configuration. Verify that the new response retains every policy directive and that a proxy does not add a conflicting frame denial or replace the backend's CSP. Coordinate any change to the authorized local proxy or parent view separately and verify the result from the physical wall.

**Optional Mountain LAN firewall.** Use these templates when the host needs separate app-scoped nftables rules. They use the host's existing nftables support and a dedicated port. Coordinate with the host firewall owner and confirm a whole-ruleset reload will preserve the app table. The input chain uses priority `filter - 10`. It allows loopback traffic to the dedicated TCP port and allows LAN traffic matching the configured interface, source IPv4 subnet, destination IPv4 address and port. It silently drops all other input to that TCP port, including IPv6 arriving on a non-loopback interface. Reserve that port on all addresses and use distinct ports for the backend and the optional Tailscale loopback listener. Other traffic continues through the existing rules. An allow from Mountain's chain still needs to pass all other host firewall chains.

1. Keep the edge stopped while installing or changing the ingress rules. Render [firewall.nft.example](firewall.nft.example) to `/etc/whitewater-mountain/firewall.nft`, substituting all four values and matching the LAN site config. Confirm that any existing `inet whitewater_mountain` table belongs to this app. Check the transaction with `sudo /usr/sbin/nft -c -f /etc/whitewater-mountain/firewall.nft`.
2. Install [whitewater-mountain-firewall.service](whitewater-mountain-firewall.service) and the [edge drop-in](whitewater-mountain-edge.service.d/firewall.conf) under `/etc/systemd/system/`, with the drop-in at `whitewater-mountain-edge.service.d/firewall.conf`. Verify the units with `sudo systemd-analyze verify /etc/systemd/system/whitewater-mountain-firewall.service /etc/systemd/system/whitewater-mountain-edge.service` and run `sudo systemctl daemon-reload`.
3. Start the edge. Its `BindsTo=` and `After=` pull in the static firewall unit and order successful rule loading before Nginx starts. The firewall stays `active (exited)` and has no boot enablement of its own. Check `systemctl is-active whitewater-mountain-firewall.service` and `sudo /usr/sbin/nft list table inet whitewater_mountain`. Verify the LAN edge URL from the Pi and an allowed LAN client. From an unauthorized client, verify a bounded connection attempt gets no reply. The firewall leaves Nginx listener and access settings in force. The rules are replaced in one transaction and the stop action removes only the Mountain table. Leave global firewall configuration and unrelated tables in place.
4. To change or remove the Mountain rules, stop the edge first and stop the firewall unit before replacing files. Stopping the firewall through systemd also stops the bound edge, with reverse ordering. Start the edge again explicitly after updating the files, verifying the units and reloading systemd as needed. After any host firewall maintenance, verify the app table as well as unit status. systemd tracks the oneshot unit state and cannot detect rules removed by an external tool.

**Optional Tailscale.** Render [tailscale.conf.example](tailscale.conf.example) into `ingress/` only after the private access gate is approved. Use the actual tailnet HTTPS host and a different, unused loopback edge port. Append `--allow-origin https://<verified-tailnet-host>` inside the existing `MOUNTAIN_EDGE_ARGS` quotes and restart only the two app units. Use the origin alone, with no trailing slash and no default port. Confirm the installed Serve preserves the HTTPS request Host and Origin. Verify tailnet grants restrict the selected HTTPS endpoint to approved users or devices. With a free, approved default HTTPS endpoint and a compatible CLI, the example is `sudo tailscale serve --bg http://127.0.0.1:8781`. Check `tailscale serve --help`, `tailscale serve status` and `tailscale funnel status` against the private baseline before and after. Use Serve at the root so dashboard routes remain same-origin. Use an explicitly approved alternate HTTPS port if necessary and include it in the Host and origin. Never enable Funnel, reset shared Serve state, or change another route. Record the exact route-specific off command before enabling Serve. For the exact default-port example it is `sudo tailscale serve --https=443 off`, only when this app is the sole owner of that HTTPS listener. [Tailscale Serve CLI](https://tailscale.com/kb/1242/tailscale-serve)

## 4. Activate collection explicitly

On a fresh installation, after private ingress and recovery gates, add only approved keys in the service environment, as repeated `--collect SOURCE` arguments inside `MOUNTAIN_COLLECT_ARGS="..."`. Restart the Python service and verify provider states. For example, `MOUNTAIN_COLLECT_ARGS="--collect ifs --collect nelson_cs"` enables only the IFS forecast and Nelson observation. Other eligible keys are `hrdps`, `freezing_profile`, `drivebc_whitewater`, and, under the documented owner decision about factual measurements, `whitewater` and `whitewater_weather`. Review the latter two separately. Their terms applicability and timestamps have open questions. Southridge, regional snow, and avalanche feeds have no collection flags. Remove the relevant flags and restart to disable sources. Existing cache material expires under its retention rules. [Cadences and backoff](../../mountain_service/README.md)

### Whitewater camera stills

After approval, set `MOUNTAIN_WHITEWATER_WEBCAMS=1` in the existing private `service.env` and restart the Mountain service through the approved manual procedure. This setting enables browser requests on the authorized private installation. It is independent of `MOUNTAIN_COLLECT_ARGS` and safe for the v0.4.0 binary to ignore. The default is labeled synthetic samples.

The enabled dashboard document adds `https://webcams.skiwhitewater.com/webcams/` to `img-src` for native image display and to `connect-src` for conditional browser cache checks. The browser uses five fixed HTTPS URLs. The upstream application does not add these sources to API, asset, error or inactive dashboard responses.

If the installed Nginx policy overrides the app header for Home Assistant embedding, update that effective policy for the Mountain dashboard. Append the exact source above to the existing `img-src` and `connect-src` lists. Preserve the installed `frame-ancestors`, any existing X-Frame-Options handling, and all other directives verbatim. Multiple CSP headers apply together, so a stricter duplicate can still block the requests. Inspect the effective headers on the actual iframe response. Check the approved parent, an unrelated parent and the existing Host and Origin rules. Run the installed Nginx configuration check before its approved reload. [Device acceptance](../../review/v0.4.1/acceptance.md)

Before editing, verify the existing System snapshot and preserve the prior app environment and effective Nginx override in private recovery material. Confirm the override file is within the existing System backup coverage. Record that path privately if it lives outside the Mountain config hierarchy, since the automated verifier covers its declared Mountain paths. Browser HTTP cache data stays outside the service, SQLite and System backup. No new backup job is needed.

To disable imagery, remove the opt-in or set it to `0` and restore the previous CSP. For a v0.4.0 rollback, restore the known-good release pointer and the original app and Nginx configuration from before activation. Keep the original Home Assistant framing exception through the rollback window and verify backend, LAN and wall readiness. Use the manual procedure until System snapshot compatibility is verified on the Pi. [Rollback procedure](#roll-back-or-remove)

## Private Avalanche Canada display

v0.6.0 defaults to official links. The permanent utility at `1724982bb75d56945974917da0bad5a0eb4ce558` accepts the opt-ins through the existing `MOUNTAIN_COLLECT_ARGS` assignment and its [reviewed configuration plan](#reviewed-configuration-changes). To prepare an approved v0.6.0 activation, copy the exact installed `service.env` to the private plan payload, preserve the existing collector arguments and append `--avcan-bulletin` for the bulletin, `--avcan-sherpa` for the chart, or both. Keep one assignment. For example, if the current collectors are IFS and HRDPS, the approved payload for both opt-ins would contain:

```sh
MOUNTAIN_COLLECT_ARGS="--collect ifs --collect hrdps --avcan-bulletin --avcan-sherpa"
```

Use the existing private mode-0600 plan for the reviewed full SHA with just the `config/service.env` payload and its digest. Run the existing `upgrade --sha … --version 0.6.0 --config-plan … --preflight` with the usual LAN and System recovery settings. After owner approval, invoke the same plan through the established activation command without `--preflight`. The utility validates the exact prior System snapshot and applies the argument change in the release transaction. Choose the opt-ins for this reviewed release before activation. A later configuration plan needs a different reviewed release SHA because the utility rejects deploying an already-active revision.

Before physical acceptance, verify that the intended products and official fallback links are available in the private view. Confirm outbound HTTPS to the approved product hosts and the effective private ingress for `/v1/backcountry/bulletin`, `/v1/backcountry/sherpa` and the same-origin versioned PNG. Forward the guidance request header on the JSON routes, retain the existing Host and Origin checks, preserve `Cache-Control: no-store` and disable response buffering and proxy caching. The shipped ingress already does this. [Targeted ingress evidence](../../review/v0.6.0/upgrade-activation.md)

A failed activation rolls back through the same journal. To decline an active candidate during acceptance, use `run_mountain_upgrader reject` so the prior release and exact prior argument list return together. The v0.5.3 CLI requires the prior list. Finalize through the existing System backup and exact recovery verification only after physical acceptance. For rollback after finalization, use the approved previous release and verified configuration together through the established recovery procedure.

Provider content lives in process memory. Keep the v1 writer, database path, System backup lock and existing retention in service. [Candidate deployment and recovery notes](../../review/v0.6.0/README.md#private-activation-and-recovery-impact) · [Source policy](../../review/v0.6.0/source-qualification.md)

## 5. Monitor health, disk and diagnostics

- Check `systemctl is-active whitewater-mountain.service` and the bounded `/healthz` gate in section 2 with the actual port. Use the existing approved local monitor if available, for example every minute with an alert after three failures. Boot and crash recovery are owned by systemd. A persistent 503 warrants investigation. The health check does not establish weather freshness. The dashboard shows source availability, backoff and stale states separately.
- Check `systemctl show whitewater-mountain.service -p MemoryCurrent -p CPUUsageNSec -p TasksCurrent -p NRestarts`, and the same for the edge. Sample aggregate use including Chromium and compare the existing services under normal wall and family-device load. The app's proposed cgroup settings are 96 MiB memory pressure, 160 MiB hard cap, 32 tasks and 50% of one CPU. The edge's proposed settings are 24 MiB, 48 MiB, eight tasks and 25% of one CPU. These caps exclude Chromium. Tune only after Pi measurements.
- The app unit caps individual files at 32 MiB, including separate SQLite and WAL files. The edge runs in a private runtime directory with bounded requests and 1 MiB per-file limits. Neither per-file cap is a directory quota. Size the verified filesystem or an approved per-app quota for DB, WAL, SHM, releases, backup staging and restore headroom. Start with a 256 MiB app and local snapshot planning budget, retention of current and one known-good release, and at most two local snapshots within the approved time window. Monitor both bytes and inodes and alert before limits are reached. Unexpected WAL growth, file-limit errors or filesystem pressure are reasons to pause collection and investigate. Preserve the database and its sidecars together. The app prunes logical rows; allocated SQLite pages can remain for reuse.
- Review app-unit logs locally with `sudo journalctl -u whitewater-mountain.service -n 30 --no-pager`. Source errors use fixed codes, and request access logging is off. The unit limits log bursts, while the existing journal policy controls aggregate retention. Share only version, stage, HTTP status, source state/error codes and rounded resource totals. Keep raw logs, unit status output, client identities, URLs, paths, addresses, headers, weather records and screenshots private.

## 6. Backup and restore

### Existing encrypted System backup

Mountain's configuration, systemd units and `/etc/whitewater-mountain/release.txt` are part of the existing System category in the encrypted Restic repository backed by Rclone and Google Drive. Continue using the established Music, Home Assistant, Calendar and System jobs. Keep independently accessible recovery material and retain a verified System snapshot through the release rollback window.

| Include | What to record |
| --- | --- |
| Release identification | Existing `/etc/whitewater-mountain/release.txt` recovery record and the reviewed rollback target in the private operations handoff |
| Installed deployment configuration | `service.env` (including source opt-ins), the active Nginx config and its included proxy and site files, and the rendered `firewall.nft` if used |
| Installed systemd units | The app and optional edge/firewall units and all app-specific drop-ins. Record app and edge enablement, the service account and path ownership/modes, and how any approved app-specific ingress is restored. |

Mountain's backup exclusions cover reproducible application code and release trees, weather databases (including SQLite sidecars and snapshots), caches, images and logs. Other System content follows the existing household backup policy. Keep backup and restore details outside GitHub. Verify decryption, contents and permissions by restoring to a new private scratch directory before trusting the backup. Rebuild the release from its recorded SHA. Inspect and verify restored units and config, then start locally with collection off. If the state directory is lost, a new database starts without cache history, provider stops, cooldowns or the persisted daily budget. Check the private operating record for any provider blocks or retry windows and wait for the next UTC day before resuming collection after losing the budget.

### Selective System recovery for the upgrader

The tool checks up to the five newest snapshots with the existing System tag and selects the first that restores the exact installed Mountain files. It infers the config and unit prefixes from the full required filename sets and prefers a `release.txt` alongside the installed configuration. Missing layouts and content mismatches can advance discovery. Ambiguous paths stop it. Use `--restic-system-tag` for the existing case-sensitive tag, `--restic-snapshot` for an exact full snapshot ID, and `--restic-config-prefix`, `--restic-unit-prefix` or `--restic-release-path` for ambiguous staging paths. Prefixes and overrides are literal absolute paths inside the archive. Restic restores and verifies only the chosen files in private scratch. [Restic restore documentation](https://restic.readthedocs.io/en/stable/050_restore.html)

Use the installed Restic and Rclone executables. A mode-0600 Restic password file may belong to root or the verified unprivileged checkout owner. The Rclone config and an optional explicit repository locator file must remain root-owned and private. They may be under the trusted operator's private directory. File access uses verified descriptors and rejects symlinks, unsafe ancestors and unexpected file owners. The tool stages the vetted credential bytes in a short-lived root-only directory under the Pi's volatile `/run`. Rclone token rewrites during verification affect only that copy. The original files and permissions stay in place, and the existing service uses its normal credential context when it runs. A force-kill can leave private scratch under `/run` until reboot. After confirming no operation is running, remove any abandoned scratch privately.

The upgrader accepts the established `RESTIC_REPOSITORY` locator or `RESTIC_REPOSITORY_FILE`, `RESTIC_PASSWORD_FILE`, `RCLONE_CONFIG` and, for a preapproved root context, optional `RCLONE_CONFIG_PASS`. Keep all values local. Metadata and listing commands default to 120 seconds each, and verified restore defaults to 300 seconds. Adjust with `--metadata-timeout` or `--restore-timeout` as needed. Command timeouts and exit failures are reported separately. Restic subprocess output, locator details and credential values are suppressed.

Provide a root-owned mode-0600 recovery template outside installed Mountain paths. It must contain `{{commit}}` for the full reviewed Git SHA. It may contain `{{version}}` and `{{target}}`. Preserve the installed record's literal text, whitespace and line endings. For layouts without a version placeholder, pass `--active-version` during deployment. The installed and restored record must match byte for byte. Finalization updates the existing `release.txt` after acceptance.

The owner verified selective recovery against the existing encrypted System backup on the Pi. The previous utility failed before generating a valid receipt. This revision has development validation only. Keep the proven manual procedure available while reviewing the actual lock, oneshot service and non-disruptive Pi preflight. [Validation evidence](upgrade-validation.md)

### Optional SQLite recovery drill

This is a separate procedure for an approved local snapshot or database rollback. Keep its output outside the minimal configuration backup. Use the active release's CLI as the dedicated service account with an approved private destination accessible to it. Backup staging and target paths must have sufficient free space, be outside the release, and be fresh names in pre-created owner-only directories.

```sh
cd /opt/whitewater-mountain/current
sudo -u whitewater-mountain /usr/bin/python3 -EsB -m mountain_service backup "$LIVE_DB" "$NEW_SNAPSHOT"
sudo -u whitewater-mountain /usr/bin/python3 -EsB -m mountain_service restore "$NEW_SNAPSHOT" "$NEW_RESTORE_DB"
```

The online SQLite backup includes committed WAL pages, checks the application schema, integrity and foreign keys, and produces a standalone 0600 database. Use this command even when the service is stopped. Do not substitute a copy of the live main database file. Never delete active WAL, SHM or journal files. Restore refuses overwrite and orphaned destination sidecars. Test the restored database on an unused loopback port **without `--collect`**, as the service account, and with no ingress. Check the restore health, expected schema and provider/budget state privately. Stop the drill process before promoting its data. To cut over, stop the edge and app, keep the old DB in place, select the restored DB path in `service.env` under the approved writable state directory, clear collection flags, and start and verify locally before re-enabling access. Check restored backoff, provider stops and daily refresh budget against newer operational history before re-enabling collection. A stale snapshot can roll them back.

Follow the source windows for stored data and backups. The live cache keeps forecast/derived snapshots for up to seven days subject to the current-snapshot rule, recent Nelson readings for 48 hours, and only the latest snapshot per Whitewater product. DriveBC imagery is in memory. A full snapshot can contain records that age out of the running DB before the snapshot expires. Verify that the backup policy permits this extended exposure or keep this cache out of retained backups and recover from a fresh database. Confirm approved expiry for local snapshots and off-device copies separately. Clean up drill copies through the approved private process.

## 7. Update, roll back or remove

### Upgrade an existing installation

#### One-command activation for a reviewed release

Use [upgrade.py](upgrade.py) for an existing healthy installation with a reviewed backward-compatible SQLite release. The operator-owned Git checkout must contain both reviewed commits. The tool verifies the full approved SHA, archived runtime tree and CLI version, stages the immutable release, checks the running services, and verifies applicable System recovery before any service downtime.

Confirm privately that the named System backup is an existing repeatable systemd oneshot using the same existing, stable `flock` file. Give the canonical local path to that lock. Jobs that share it must keep its inode in place. The Mountain release lock serializes commands independently. The upgrader checks the separate backup lock during verification, activation, rejection and final verification. During finalization it gives the existing service the opportunity to acquire its own lock. Keep the approved schedule and retention policy in use.

The backup lock can be a root-owned, mode-0600 regular file in a root-owned sticky directory such as mode-1777 `/run/lock`. The exception applies only to opening the existing backup lock. Within that shared directory the tool requires a root-owned lock with private permissions and rejects symlinks. Give it the established path and let the existing service manage the lock's lifecycle.

Keep this wrapper in private operator configuration. Values below are shell variables filled locally. The optional snapshot and exact layout flags go before the subcommand if needed.

```sh
run_mountain_upgrader() {
    sudo /usr/bin/python3 -IB "$TRUSTED_UPGRADER" \
        --repo "$CHECKOUT" --backup-lock "$SYSTEM_BACKUP_LOCK" --backup-service "$SYSTEM_BACKUP_SERVICE" \
        --release-record-template "$RELEASE_RECORD_TEMPLATE" --restic-system-tag "$SYSTEM_TAG" \
        --restic-repository-file "$RESTIC_REPOSITORY_FILE" --restic-password-file "$RESTIC_PASSWORD_FILE" \
        --rclone-config "$RCLONE_CONFIG_FILE" "$@"
}
```

1. For the first approved use or an installation change, run the deployment command below with `--preflight` appended. It performs the recovery and staging checks without stopping services, changing the active pointer or writing a pending deployment. A persistent verification receipt is optional. Use `--receipt` with an approved private path if one is needed, or use the standalone `verify-backup` command.

2. Deploy the exact approved commit. Omit `--lan-origin` for an intentionally inactive edge. If the recovery template omits version, give the installed version with `--active-version`. The command verifies the prior release and applicable System snapshot as part of the same operation.

   ```sh
   run_mountain_upgrader upgrade --sha "$APPROVED_SHA" --version "$APPROVED_VERSION" \
       --lan-origin "$LAN_ORIGIN"
   ```

   The utility writes a root-private durable transaction before stopping services. It applies reviewed config changes only while the app and active edge are stopped, atomically switches `current`, and checks both readiness endpoints and the firewall state. On an activation error or ordinary interrupt, it attempts automatic rollback. On success, it leaves the previous release and `release.txt` in place and displays that physical acceptance is pending. A second deployment is blocked while that state exists.

3. At the physical wall, check that the intended Home Assistant view loads, navigation and touch work, and the active private iframe and data sources match the approved configuration. Check an allowed LAN client and the expected denial from an out-of-scope client. If the operator rejects the deployment, run `run_mountain_upgrader reject`. This restores the previous pointer, exact configuration and recovery record and rechecks readiness. If a reboot or uncatchable kill interrupts activation, use `run_mountain_upgrader status` and reject the incomplete activation. An already activated pending deployment can be accepted after rechecking physical operation. Leave the journal in place if recovery fails.

4. After physical acceptance, finalize once.

   ```sh
   run_mountain_upgrader finalize
   ```

   Finalization rechecks the active release and configuration, updates `release.txt` atomically, runs the existing System backup service, and restores the allowed Mountain paths from the new snapshot to verify the record and configuration. It clears the pending state only after that verification and records the private result in `.last-finalized.json` under the app root. The previous immutable release and earlier snapshot remain available under existing retention.

If finalization stops, the durable state retains both the previous and accepted records. The accepted record may already be installed. Retry the same command after the service is idle. It can verify a completed result without re-running the backup or redeploying. If several new matching-tag snapshots appeared, independently identify the intended result and use `finalize --result-snapshot FULL_ID`. If the backup produced an unusable snapshot, explicitly start a new attempt with `finalize --retry-backup` after diagnosis. The service wait defaults to 900 seconds with `--backup-timeout` available. A systemd job can outlive the command timeout. Check its state before recovery. Snapshots already created by existing jobs stay subject to existing retention. An interrupted approval never authorizes a new deployment.

##### Choose a consistent recovery snapshot

A scheduled System backup can run while physical acceptance is pending or after an interrupted activation releases its lock. Such a snapshot can contain the previous `release.txt` alongside candidate or partially applied configuration. A matching release record alone gives insufficient evidence that the configuration is consistent.

- For a rejected or interrupted activation, use `status` and `reject` while the local journal is intact. If recovery requires Restic, select the full pre-activation snapshot ID under `restic.snapshot_id` in the private pending journal or in the previously verified receipt. If neither is available, use the last independently verified snapshot for the intended known-good release.
- Restore the selected Mountain files into private scratch. Check that the record identifies the intended reviewed commit and that the complete configuration and unit set matches its known-good contents, ownership and modes. Recover the record and configuration from the same verified snapshot. If the recorded snapshot is unavailable, search the existing System history for another snapshot whose complete set passes those checks.
- For an accepted release, use the verified snapshot ID in the private `.last-finalized.json` when it identifies that release. For interrupted finalization, wait for the backup service to go idle and let the pending finalization verify a result. Select an exact result ID if there are multiple new snapshots. Preserve the existing backup schedule and retention.

##### Reviewed configuration changes

Use `upgrade --config-plan "$PRIVATE_PLAN"` when the reviewed release also changes the existing environment or ingress. The private root-owned mode-0600 JSON file names the approved full SHA and maps an existing target to a mode-0600 sibling payload and its SHA-256.

```json
{
  "commit": "<approved-full-sha>",
  "files": {
    "config/service.env": {"source": "reviewed.env", "sha256": "<full-payload-digest>"},
    "config/ingress/lan.conf": {"source": "reviewed-lan.conf", "sha256": "<full-payload-digest>"}
  }
}
```

Use the exact reviewed payloads. Supported existing targets are `service.env`, `nginx.conf`, `proxy.conf` and a named `ingress/*.conf` file. Environment changes are limited to Mountain edge arguments, collector arguments and webcam opt-in. The database path, backend port, unit files, firewall, new files and arbitrary paths are excluded. Review LAN binding, private access and CSP policy in the actual diff. The edge's existing startup validation checks the applied Nginx configuration during activation. Preflight validates the plan and active installation with the running files in place. Config payloads and the recovery journal contain private data and stay off GitHub.

Use the manual procedure for unsupported layouts or SQLite migration. Ask for separate approval before running either real activation or finalization.

#### Manual upgrade

1. Record the current release target, configured source keys and SQLite path, firewall policy, and the app and edge's running state and boot enablement in the private operations handoff. Verify the applicable System snapshot and use the established System procedure if a fresh backup is required. Use `systemctl is-enabled` for each installed app or edge unit to capture its existing boot setting.
2. Stage and copy the reviewed release using [Stage a reviewed release](#stage-a-reviewed-release) and [Copy the staged release](#copy-the-staged-release). Keep the installed `service.env` with its existing source flags, origins and database path. Leave the SQLite database and its sidecars in the existing state directory. Upgrading from v0.4.0 to v0.4.1 requires no schema migration. Keep the installed firewall rules and app-specific units and drop-ins in place. Use the optional firewall installation steps only for a separately approved firewall change.
3. Stop the edge if it is running, then stop the app. Keep the existing firewall in place while the edge is down. [Switch the active release](#switch-the-active-release). If the dedicated Nginx config still has the old zone size, change only `mountain_connections` to `1m` in the installed config and keep the existing listeners and access rules.
4. Start the app and [check HTTP readiness](#check-http-readiness). Verify the CLI version, configured source set and active SQLite path against the baseline. Start the edge if it was running before the upgrade and check the existing ingress paths. Leave boot enablement as recorded and check it again with `systemctl is-enabled`. Use `start` and `stop` for the rollout and leave the enablement links in place. Keep any intentionally stopped units in their prior runtime state. Run collector-disabled drills separately with a scratch database and configuration.
5. After successful checks, update the existing `release.txt` through the established private procedure. Verify the updated record and Mountain files in the next approved System backup, and keep the pre-upgrade recovery record and release available during the rollback window.

### Roll back or remove

To roll back, stop the edge and app and confirm both have stopped. Set `release` to the previous release target recorded before the upgrade and repeat the [atomic switch](#switch-the-active-release). Use `systemctl reset-failed` for the affected app or edge unit if start limits prevent the known-good release from starting. Restore any compatible configuration changed during the upgrade. Keep the state directory in place for a schema-compatible rollback. If a future schema is incompatible, use a fresh path from a checked pre-update snapshot and retain the newer database. Start the backend first and wait for loopback readiness, then start the edge if it was previously active and repeat the private ingress gates. Confirm the prior boot settings. After verified recovery, reconcile `/etc/whitewater-mountain/release.txt` with the verified rollback release and the pre-upgrade System snapshot. If rolling back an approved change to the optional firewall, stop its unit while its stop command is still configured. Remove the drop-in and Mountain firewall unit only after securing the port with the previous host rules or leaving LAN ingress disabled. If any units or drop-ins changed, verify them and reload systemd.

To back out an initial install, stop and disable the edge and app, stop the optional firewall unit and remove only this app’s optional Serve route. Restore the previous app-specific files and reload systemd. Preserve app data privately until its disposition is approved. Recheck Calendar, Home Assistant and Music Assistant.

## 8. Acceptance gates

Use the real origin only for a gate the operator has approved. For a fresh installation or an isolated drill with collection disabled, the following probes should give 409 (valid, with `no_enabled_sources`), 403 (foreign origin) and 400 (missing refresh header), respectively. On an existing installation with sources enabled, use `GET /v1/refresh` for the status and budget check. Run the valid POST only for an intended refresh. Repeat from the client allowed at each private ingress. An out-of-scope client should fail to connect or get an ingress denial without receiving data. A preflight `OPTIONS` request from a foreign origin must receive no CORS permission.

```sh
curl -i --max-time 5 -X POST -H "Origin: $ORIGIN" -H 'X-Mountain-Refresh: 1' "$ORIGIN/v1/refresh"
curl -i --max-time 5 -X POST -H 'Origin: https://outside.example' -H 'X-Mountain-Refresh: 1' "$ORIGIN/v1/refresh"
curl -i --max-time 5 -X POST -H "Origin: $ORIGIN" "$ORIGIN/v1/refresh"
```

| Stage | Development verification | Physical Pi acceptance after approval |
| --- | --- | --- |
| Release and local startup | Verify CLI version, unit syntax, disabled-source launch, loopback health, dashboard and graceful exit | Verify the ARM64 package and NVMe paths. Record `getconf PAGESIZE` and confirm the dedicated Nginx starts with the 1 MiB zone on the 16 KiB kernel. Confirm only loopback owns the Python port. For a fresh install, confirm collection is off. For an upgrade, compare the existing source flags, SQLite path, firewall policy and boot enablement with the baseline. |
| Boot and firewall lifecycle | Check the firewall rule order, unit wiring and Nginx template in development | Confirm an invalid firewall configuration fails with the edge down. With valid rules, confirm starting the edge brings up the static firewall and stopping the firewall stops the edge before the table is removed. Verify unrelated services and firewall rules remain intact. |
| Ingress and refresh | Exercise rendered Nginx over development loopback, including bad Host, cross-origin and malformed POST rejection | Household phone and wall can load dashboard and assets; guest and outside clients cannot. Confirm origin, empty-body and custom-header requirements and no CORS. Backend port is unreachable remotely. |
| Optional remote gate | Exercise the second edge listener with the expected HTTPS Host and Origin through a local proxy stand-in | Approved signed-in tailnet client works; an unapproved tailnet identity and a non-tailnet internet client fail. Inspect Serve and Funnel state for this app. Test refresh through HTTPS. |
| Recovery | Exercise online backup of committed WAL state and selective restore from a synthetic mixed System snapshot | Selectively restore the Mountain files from the existing System snapshot in private scratch space. Verify the release record and app-specific units and drill release pointer rollback. If separately approved, drill SQLite recovery with a fresh path. |
| Source opt-ins | Synthetic scheduler and browser suites exercise fresh, stale, missing, blocked, capped and disabled states | Enable one approved subset at a time. Confirm retrieval, provenance, correct time/freshness, disabled sources, refresh cooldown and no repeated provider errors. |
| Load and coexistence | Chromium checks wall and mobile layouts with synthetic weather | At 1920 × 1080 use physical touch to switch tabs, open webcam detail, and use Refresh Data. Check Overview fit, mobile touch, themes and keyboard focus. Compare RAM, CPU, disk and device responsiveness through a representative day of scheduled polling, after a reboot, and with family traffic. Recheck Calendar, Home Assistant and Music Assistant against the baseline after each stage. |
| Sign-off | Keep the simulation and Pages assets in the repository | Record private operation, recovery and coexistence evidence. Seek separate approval before retiring simulated Pages. |

**Reboot acceptance.** During the approved window, record the app and edge enablement and private access baseline before rebooting. After reboot, wait for the Pi to return without manually starting any app unit. Confirm the reserved LAN address, recorded boot enablement, expected app and edge unit state, and the Mountain table if the edge uses it. Run the bounded health checks for the listeners expected to come up. Repeat the denied-client and refresh checks on active approved paths and confirm any optional Serve mapping is still private. Verify the wall dashboard works and recheck unrelated services. Inspect the current boot's unit journal privately if any gate fails. Use the rollback procedure if service or isolation cannot be restored within the window.

See the release handoff for development results and limitations. [Latest handoff](../../handoffs/LATEST.md)
