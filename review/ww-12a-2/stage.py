"""Reuse the previous release's local archive and HTTP probes. No activation."""
import importlib.util
import json
from pathlib import Path

here = Path(__file__).resolve().parent
previous = here.parent / "v0.7.1"
spec = importlib.util.spec_from_file_location("stage_probe", previous / "stage_test.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

baseline = "8372fae4fe0b5f3dc18926e482027d709ab70fa0"
probe.candidate = "1c05fc972e10593661a5167105098a121fd4880f"
prior = json.loads((here.parent / "ww-11a-1" / "manifest.json").read_text())
probe.approved = {key: prior[key] for key in probe.approved}
probe.manifest = json.loads((here / "manifest.json").read_text())
for key in ("native_block", "fixture_block"):
    assert prior[key] == probe.manifest[key]
probe.git("diff", "--exit-code", probe.candidate, "--", *probe.RUNTIME_PATHS)
probe.git("diff", "--exit-code", baseline, "--", "deploy/pi/upgrade.py")
first = probe.check(baseline, "0.7.2")
second = probe.check(probe.candidate, "0.8.0")
assert probe.check(baseline, "0.7.2") == first
print(json.dumps(dict(baseline=first, candidate=second, stages=[baseline, probe.candidate, baseline]), indent=2))
