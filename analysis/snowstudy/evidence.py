"""Context labels alongside board-1. This module never manufactures an observation."""
from .ledger import qualify, require, stamp
from .study import truth


def classify(context, case, book, as_of):
    """Use case site edition and UTC bounds from snowstudy.reconstruct."""
    kind = context["kind"]
    flags = set()
    if kind == "official":
        known = context.get("start") and context.get("measured")
        flags.add("official_known" if known else "official_uncertain")
    if context.get("elevation") is not None and context["elevation"] != book["sites"][case["site"]]["point"][2]:
        flags.add("different_elevation")
    available = context.get("available")
    if not available or stamp(available) > stamp(as_of):
        return ["unsupported"]
    if context.get("reported"):
        require(stamp(context["reported"]) <= stamp(available), "publication clock")
    if context.get("measured"):
        require(stamp(context["measured"]) <= stamp(available), "measurement clock")
    if context.get("start") and context.get("measured"):
        require(stamp(context["start"]) < stamp(context["measured"]), "interval")
    if kind not in ("camera", "board", "official"):
        return ["unsupported"]
    if context.get("missed"):
        flags.add("missed_or_multiday")
    if context.get("disturbed"):
        flags.add("disturbed_or_obscured")
    report = qualify(book, stamp(as_of))
    match = truth(report, case)
    verified = (match and match["id"] == context.get("read") and context.get("site") == case["site"]
                and context.get("reset") and stamp(context["reset"]) == stamp(case["start"])
                and context.get("measured") and stamp(context["measured"]) == stamp(case["end"]))
    if kind == "camera":
        clean = verified and not flags.intersection({"disturbed_or_obscured", "missed_or_multiday"})
        flags.add("camera_confirmed" if clean else "camera_unknown_reset")
    if verified and not flags.intersection({"different_elevation", "disturbed_or_obscured", "missed_or_multiday",
                                            "official_uncertain"}) and (
            kind != "official" or stamp(context["start"]) == stamp(case["start"])):
        flags.add("qualified_exact")
    return sorted(flags or {"unsupported"})
