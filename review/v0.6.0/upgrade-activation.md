# Activation with the installed Mountain upgrader

## Review correction

The installed utility is pinned at `1724982bb75d56945974917da0bad5a0eb4ce558`. Its `check_environment_change()` allows changes to `MOUNTAIN_EDGE_ARGS`, `MOUNTAIN_COLLECT_ARGS` and `MOUNTAIN_WHITEWATER_WEBCAMS`. Changes to any other assignment, including the two `MOUNTAIN_AVCAN_*` assignments originally proposed in PR #40, fail configuration preflight. Earlier runtime staging exercised the release tree and version and did not exercise that configuration plan.

The corrected candidate uses the independently selectable app switches `--avcan-bulletin` and `--avcan-sherpa`. The pinned systemd unit already expands `$MOUNTAIN_COLLECT_ARGS` into arguments to `serve`. Use the existing digest-pinned configuration plan to append these switches to that one assignment. Preserve all existing collector flags and other environment entries. Omit either switch to keep that product off. The existing utility and unit files suffice. The switches configure the memory-only guidance adapters independently of `--collect`, the scheduled weather budgets and the v1 archive writer.

## Targeted verification

- Loaded the exact installed `upgrade.py` from its Git pin. Its plan validation rejected each proposed environment assignment before service changes. The corrected plan passed read-only preflight and activated under the utility's real staging, digest and journal code, with synthetic services and System recovery fixtures. The actual app parser accepted both switches independently and together, preserving the existing collector set. Explicit rejection and a simulated candidate edge health failure restored the exact prior environment, release pointer, recovery record and baseline. SQLite contents, the verified receipt and firewall/boot state were preserved.
- Ran Nginx 1.26.3 with the shipped dedicated and LAN proxy templates on temporary loopback listeners. The proxy forwarded both status endpoints and the versioned Sherpa PNG. Host and Origin checks rejected mismatches, the application rejected a missing `X-Mountain-Guidance` header, and the ingress denied an out-of-scope source. Both JSON responses and the PNG preserved `Cache-Control: no-store` and same-origin resource policy. With the synthetic clock advanced, the expired image returned a no-store 404 and the bulletin returned expired with no data. The effective template had `proxy_buffering off` and proxy caching off by default.
- The pinned utility also staged the real v0.5.3 and corrected v0.6.0 application trees. The older CLI rejected both new switches before starting and the corrected CLI advertised both.
- Both targeted tests passed. The isolated transaction simulated systemd and backup services. It used no production files, encrypted backup operation or provider request.

Reproduce the exact-pin transaction test from a checkout containing the installed pin.

```sh
python -B - <<'PY'
import subprocess
import sys
import types
import unittest
from deploy.pi.tests import test_upgrade

source = "1724982bb75d56945974917da0bad5a0eb4ce558:deploy/pi/upgrade.py"
pinned = types.ModuleType("pinned_mountain_upgrade")
sys.modules[pinned.__name__] = pinned
exec(compile(subprocess.check_output(["git", "show", source]), source, "exec"), pinned.__dict__)
test_upgrade.upgrade = pinned
test = test_upgrade.UpgradeTests("test_avalanche_opt_in_config_plan_activation_and_rollback")
result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([test]))
raise SystemExit(not result.wasSuccessful() or bool(result.skipped))
PY
NGINX_PATH=/usr/sbin/nginx python -B -m unittest \
  mountain_service.tests.test_private_edge.PrivateEdgeTest.test_backcountry_guidance_forwarding_and_cache_policy -v
```

## Production review still required

Confirm the effective installed ingress privately. The existing LAN allowlist and firewall gate all three routes. The proxy must preserve the approved Host and Origin and forward `X-Mountain-Guidance: 1` for the two JSON GETs. The PNG uses a same-origin browser image request. Carry the upstream no-store and same-origin headers and keep response buffering and proxy caching off for the prefix. The shipped templates meet these conditions. Inspect custom overrides before opting in. [Activation and rollback runbook](../../deploy/pi/README.md#private-avalanche-canada-display)
