"""Compare a Nelson and mountain winter report on their exact common UTC hours."""

import argparse
import csv
import json
from pathlib import Path

from .verification_metrics import contingency, error_metrics
from .verify_winter import GUIDANCE

# Room for uncertainty and sub-hour sampling differences at these independent sites.
CONTRAST_C = 1.0


def read_report(path):
    doc = json.loads((path / "summary.json").read_bytes())
    cases = {}
    with (path / "cases.csv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            if row["product"] != "previous" or row["lead_hours"] != "24":
                continue
            at = row["valid_utc"]
            if at in cases:
                raise ValueError("Duplicate Previous Runs valid hour")
            cases[at] = row
    return doc, cases


def compare(valley, mountain):
    low_doc, low = valley
    high_doc, high = mountain
    if (low_doc["dataset"] != "retrospective_nelson"
            or high_doc["dataset"] not in {"retrospective_redfish", "retrospective_southridge"}
            or low_doc["study_sha256"] != high_doc["study_sha256"] or low.keys() != high.keys()):
        raise ValueError("Use Nelson and a mountain report from the same study and target hours")
    pairs = [(low[t], high[t]) for t in sorted(low)
             if low[t]["common_pair"] == high[t]["common_pair"] == "True"]
    runs = {"all": pairs, **{r: [(a, b) for a, b in pairs if a["regime"] == r]
                            for r in sorted({row["regime"] for row in low.values()})}}
    groups = {}
    for name, group in runs.items():
        observed = [float(b["observed_c"]) - float(a["observed_c"]) for a, b in group]
        brackets = [(a, b) for a, b in group if float(a["observed_c"]) * float(b["observed_c"]) < 0]
        groups[name] = {"pairs": len(group),
                        "observed_mountain_warmer_hours": sum(x >= CONTRAST_C for x in observed),
                        "observed_opposite_sign_hours": len(brackets), "guidance": {}}
        for key in GUIDANCE:
            contrast = [float(b[key]) - float(a[key]) for a, b in group]
            groups[name]["guidance"][key] = {
                "valley_c": error_metrics([float(a[key]) - float(a["observed_c"]) for a, _ in group]),
                "mountain_c": error_metrics([float(b[key]) - float(b["observed_c"]) for _, b in group]),
                "contrast_c": error_metrics([f - o for f, o in zip(contrast, observed)]),
                "mountain_warmer": contingency((o >= CONTRAST_C, f >= CONTRAST_C)
                                                for o, f in zip(observed, contrast))}
    return {"study_sha256": low_doc["study_sha256"], "valley": low_doc["station"],
            "mountain": high_doc["station"], "threshold_c": CONTRAST_C,
            "valley_point": low_doc["requested_point"], "mountain_point": high_doc["requested_point"],
            "target_hours": len(low), "groups": groups}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--valley", required=True, type=Path)
    parser.add_argument("--mountain", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(compare(read_report(args.valley), read_report(args.mountain)), indent=2, allow_nan=False))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(2, f"Transect comparison stopped: {exc}\n")


if __name__ == "__main__":
    main()
