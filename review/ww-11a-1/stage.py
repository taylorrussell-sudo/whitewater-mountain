"""Reuse the previous release's local archive and HTTP probes. No activation."""
import importlib.util
import json
from pathlib import Path

here = Path(__file__).resolve().parent
previous = here.parent / "v0.7.1"
spec = importlib.util.spec_from_file_location("stage_probe", previous / "stage_test.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

baseline = "a4e7125fdbb18bd7e35e119155c1ca6b7de66cdf"
probe.candidate = "756b747485c983d31bb8a3849478f7b6c98cc1e5"
prior = probe.manifest
probe.approved = {key: prior[key] for key in probe.approved}
probe.manifest = json.loads((here / "manifest.json").read_text())
for key in ("native_block", "fixture_block"):
    assert prior[key] == probe.manifest[key]
probe.git("diff", "--exit-code", probe.candidate, "--", *probe.RUNTIME_PATHS)
probe.git("diff", "--exit-code", baseline, "--", "deploy/pi/upgrade.py")
first = probe.check(baseline, "0.7.1")
second = probe.check(probe.candidate, "0.7.2")
assert probe.check(baseline, "0.7.1") == first
print(json.dumps(dict(baseline=first, candidate=second, stages=[baseline, probe.candidate, baseline]), indent=2))
