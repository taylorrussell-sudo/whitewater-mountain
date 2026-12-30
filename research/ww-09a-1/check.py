"""Offline cross-check of aggregate evidence. Does not touch operator metadata."""
import json
from pathlib import Path

DIR = Path(__file__).resolve().parent
DAYS = (30, 90, 120, 180)


def rows(file):
    return [json.loads(line) for line in (DIR/file).read_text().splitlines()]


def check():
    season = rows("season.jsonl")
    by_key = {(x["layout"], x["stress"], x["days"]): x for x in season}
    assert len(season) == len(by_key) == 24
    for high in (False, True):
        for layout in ("monthly", "single", "v1"):
            previous = 0
            for day in DAYS:
                sample = by_key[layout, high, day]
                assert sample["repo"] > previous
                previous = sample["repo"]
                assert sample["peak_db_wal"] < 511*2**20
                assert sample["growth"] == sample["db_bytes"] - sample["initial"]
                assert sample["bundle"] > sample["db_bytes"] and sample["max_stage"] >= sample["stage"]
                captures = (28 if high else 16) if layout == "v1" else (38 if high else 20)
                assert sample["writes"] == captures*day
                if layout != "v1":
                    assert sample["history"] == by_key["monthly", high, day]["history"]
        for day in DAYS:
            assert by_key["monthly", high, day]["repo"] < by_key["single", high, day]["repo"]
        migrations = [r for r in rows("history.jsonl") if r["stress"] == high]
        assert [r["captures_per_model"] for r in migrations] == [214] + [d*(14 if high else 8) for d in DAYS]
        assert all(r["stage"] > 2*r["source"] for r in migrations)
    transfers = rows("transfer.jsonl")
    assert {(x["stress"], x["day"]) for x in transfers if x["repository_snapshots"] == 180} == {
        (high, d) for high in (True, False) for d in DAYS}
    for item in transfers:
        assert item["bundle"] == by_key["monthly", item["stress"], item["day"]]["bundle"]
        assert item["response_bytes"] > 0
    proof = json.loads((DIR/"transition.json").read_text())
    assert [r["contracts"] for r in proof["jobs"][1:]] == [
        {"1": 430}, {"1": 432}, {"1": 434, "2": 1}, {"1": 434, "2": 4}]
    assert proof["post_rollback_id"] == 440 and len(proof["reopened"]) == 4
    queue = json.loads((DIR/"contention.json").read_text())
    assert queue["offered"] + queue["pre_kill_offered"] == (
        queue["committed"] + queue["pre_kill_admitted_lost"] + queue["refused_total"])
    print("PASS: 24 seasonal checkpoints, 10 migrations, all expanded histories, transfers and stage totals")


if __name__ == "__main__":
    assert __debug__
    check()
