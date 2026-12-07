"""Shared descriptive metrics for offline, common-pair forecast studies."""

from math import sqrt
from statistics import mean

from .verify_nelson import ratio


def error_metrics(errors):
    return {"bias": mean(errors) if errors else None,
            "mae": mean(map(abs, errors)) if errors else None,
            "rmse": sqrt(mean(x * x for x in errors)) if errors else None}


def contingency(pairs):
    counts = {"hits": 0, "misses": 0, "false_alarms": 0, "correct_negatives": 0}
    labels = {(True, True): "hits", (True, False): "misses",
              (False, True): "false_alarms", (False, False): "correct_negatives"}
    for observed, forecast in pairs:
        counts[labels[observed, forecast]] += 1
    hit, miss, false, correct = counts.values()
    return {**counts, "sensitivity": ratio(hit, hit + miss), "specificity": ratio(correct, correct + false),
            "accuracy": ratio(hit + correct, hit + miss + false + correct)}
