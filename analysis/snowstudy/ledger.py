"""Observation editions and strict eligibility. No forecast inputs."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

UTC = timezone.utc
PACIFIC = ZoneInfo("America/Vancouver")
HOUR = timedelta(hours=1)
FACTORS = {"cm": Decimal(1), "mm": Decimal(".1"), "in": Decimal("2.54")}
FLAGS = {"settling", "melt", "wind", "stale", "clock", "shift", "gap", "disturbed"}
KINDS = {"clear", "approximate", "unknown", "depth", "zero", "trace", "missed", "obscured"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def stamp(value, zone=None):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(dt.utcoffset() is not None, "explicit offset required")
    instant = dt.astimezone(UTC)
    if zone:
        require(instant.astimezone(ZoneInfo(zone)).utcoffset() == dt.utcoffset(),
                "nonexistent time or offset inconsistent with declared zone")
    return instant


def number(value, signed=False):
    require(type(value) in (int, float, Decimal), "expected numeric value")
    n = Decimal(str(value))
    require(n.is_finite() and (signed or n >= 0), "invalid measurement")
    return n


def labels(row, keys):
    for k in keys.split():
        require(isinstance(row[k], str) and row[k].strip(), f"missing {k}")


def position(coords):
    require(len(coords) == 3, "latitude, longitude and elevation required")
    lat, lon, z = [number(v, signed=True) for v in coords]
    require(abs(lat) <= 90 and abs(lon) <= 180 and -500 <= z <= 9000, "invalid location")


def editions(book, as_of=None):
    require(book["format"] == "board-1" and book["scope"] in ("synthetic", "approved"),
            "ledger format or scope")
    for name, site in book["sites"].items():
        require(name.strip(), "site ID")
        position(site["point"])
        if book["scope"] == "approved":
            require(site["permission"] != "Synthetic only", "practice site in approved ledger")
        labels(site, "instrument method source permission")
    seen, active = set(), {}
    for r in book["events"]:
        labels(r, "id site at zone recorded instrument method source permission confidence")
        key = r["id"]
        require(key not in seen and r["site"] in book["sites"], "duplicate ID or unknown site")
        seen.add(key)
        require(r["kind"] in KINDS and r["unit"] in FACTORS and
                r["confidence"] in ("high", "limited", "unknown"), "bad category")
        require(type(r["continuous"]) is bool and isinstance(r["flags"], list)
                and set(r["flags"]) <= FLAGS, "bad qualification")
        when = stamp(r["at"], r["zone"])
        recorded = stamp(r["recorded"])
        require(recorded >= when, "observation recorded before it happened")
        if r["kind"] == "depth":
            require(number(r["low"]) <= number(r["high"]) and number(r["high"]) > 0,
                    "use explicit zero or a range with positive upper bound")
        elif r["kind"] == "trace":
            require(r.get("low") is None and number(r["high"]) > 0, "trace requires upper limit")
        else:
            require(r.get("low") is None and r.get("high") is None, "unexpected amount")
        if as_of is not None and recorded > as_of:
            continue
        if r.get("supersedes") is not None:
            prior = r["supersedes"]
            require(prior in active and active[prior]["site"] == r["site"]
                    and recorded >= stamp(active[prior]["recorded"]), "invalid correction chain")
            del active[prior]
        active[key] = r
    return sorted(active.values(), key=lambda r: (stamp(r["at"]), r["kind"] == "clear"))


def qualify(book, as_of=None):
    """One result per active entry. An intervening break invalidates the anchor."""
    active = editions(book, as_of)
    report = []
    for site, spec in book["sites"].items():
        rows = [r for r in active if r["site"] == site]
        counts = Counter(stamp(r["at"]) for r in rows)
        ordered = set()
        for before, after in zip(rows, rows[1:]):
            at = stamp(before["at"])
            if (counts[at] == 2 and stamp(after["at"]) == at and after["kind"] == "clear"
                    and before["kind"] in ("depth", "trace", "zero")
                    and after.get("after_read") == before["id"]):
                ordered.add(at)
        anchor = previous = None
        barrier = "no verified clear"
        for r in rows:
            at = stamp(r["at"])
            kind = r["kind"]
            out = dict(id=r["id"], site=site, end=at.isoformat(), kind=kind, usable=False)
            report.append(out)
            reasons = list(r["flags"])
            if any(r[k] != spec[k] for k in ("instrument", "method", "source", "permission")):
                reasons.append("instrument, method or permission mismatch")
            if spec.get("qualified") is not True:
                reasons.append("site or rights unqualified")
            if r["confidence"] != "high":
                reasons.append("uncertain reading")
            if counts[at] > 1 and at not in ordered:
                reasons.append("ambiguous event order")
            if kind in ("unknown", "approximate", "missed", "obscured"):
                reasons.append(kind + " — continuity broken")
            if reasons:
                anchor = previous = None
                barrier = out["reason"] = ", ".join(reasons)
                continue
            if kind == "clear":
                out["reason"] = "confirmed clean start" if anchor is None else "new clear replaces prior start"
                anchor, previous = at, None
                continue
            unit = FACTORS[r["unit"]]
            low = number(r["low"]) * unit if kind == "depth" else Decimal(0)
            high = Decimal(0) if kind == "zero" else number(r["high"]) * unit
            out.update(low=low, high=high)
            if previous and r["continuous"]:
                out["net_only_cm"] = [low-previous[1], high-previous[0]]
                if high < previous[0]:
                    barrier, anchor = "unexplained drop", None
            previous = low, high
            if not r["continuous"]:
                barrier, anchor = "unverified continuity", None
            if anchor is None:
                out["reason"] = "board state only — " + barrier
                continue
            out["start"] = anchor.isoformat()
            if any(t.minute or t.second or t.microsecond for t in (anchor, at)):
                out["reason"] = "partial hour"
                continue
            out.update(usable=True, reason="verified board interval" if low == high
                       else "thresholds only where unambiguous")
    if as_of is None:
        replaced = {r["supersedes"]: r["id"] for r in book["events"] if r.get("supersedes")}
        for r in book["events"]:
            if r["id"] in replaced:
                report.append(dict(site=r["site"], id=r["id"], kind=r["kind"], usable=False,
                                   reason="superseded by "+replaced[r["id"]]))
    return report
