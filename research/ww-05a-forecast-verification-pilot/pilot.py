"""In-memory pilot functions for qualified inputs. No exchange writer or downloader."""
from collections import Counter
from statistics import median

from analysis.verification_metrics import contingency, error_metrics
from study import flags, LEVELS, MODELS, H


def scores(pairs):
    errors = [forecast-observed for observed,forecast in pairs]
    return dict(n=len(errors), **error_metrics(errors),
                median_abs=median(map(abs,errors)) if errors else None)


def thresholds(pairs):
    result = {}
    for j, level in enumerate(LEVELS):
        result[level] = contingency([(bool(flags(x)[j]), bool(flags(y)[j])) for x,y in pairs])
        c = result[level]
        h, m, f = c["hits"], c["misses"], c["false_alarms"]
        for name, a, b in (("pod", h, h+m), ("far", f, h+f), ("csi", h, h+m+f),
                           ("frequency_bias", h+f, h+m)):
            c[name] = a/b if b else None
    return result


def board(sample, site, start, end):
    """Additional gates after independent rights, edition, instrument and interval review."""
    if (sample["site"] != site or sample["clock"] != "confirmed"
            or sample["quantity"] != "board_cm" or sample["qc"] != "measured"
            or (sample["start"], sample["end"]) != (start, end)
            or start % H or end % H or end <= start):
        return None
    cm = sample["cm"]
    return cm if type(cm) in (float, int) and 0 <= cm <= 500 else None


def nelson(series, observations, start, end, *, age=6, strict=True):
    """Observations from analysis.verify_nelson.load_observations, one frozen edition."""
    if start % H or end % H or not 0 < end-start <= 14*24*H:
        raise ValueError("bounded UTC hours required")
    results = {}
    for h in (6, 12, 24):
        count = Counter()
        paired = {k:[] for k in (*MODELS, "equal")}
        for t in range(start, end, H):
            count["targets"] += 1
            obs = observations.get(t, {"status":"missing"})
            count[obs["status"]] += 1
            values = []
            for model in MODELS:
                c, status = series[model].select(t-h*H, age, strict)
                v = c.field("nelson", "temperature_2m").get(t) if c else None
                count[model+"."+("unavailable" if c and v is None else status)] += 1
                values.append(v)
            if None in values:
                continue
            count["forecast_pair"] += 1
            if obs["status"] == "eligible":
                for key, value in zip(paired, [*values, sum(values)/2]):
                    paired[key].append((obs["temperature_c"], value))
        results[h] = dict(coverage=count, paired={k:scores(v) for k,v in paired.items()},
                          ranking="withheld")
    return results


def independent_split(blocks, holdout):
    """Necessary sample gate only. Block IDs must be independently adjudicated in time order."""
    n = len(set(blocks))
    ordered = list(dict.fromkeys(blocks))
    if n < 30 or len(holdout) < 10 or n-len(holdout) < 20:
        return False
    return ordered[-len(holdout):] == list(holdout) and all(
        b in holdout for b in blocks[blocks.index(holdout[0]):])
