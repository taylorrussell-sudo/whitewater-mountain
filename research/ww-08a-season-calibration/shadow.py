"""Pure offline research primitives. Hour indices are absolute UTC hours.
Inputs require prior site, unit, licence, clock and instrument qualification.
No archive reader, image processing, training on operational data or persistence.
"""
from decimal import Decimal
from statistics import median

from analysis.verification_metrics import contingency, error_metrics

LEVELS = (5, 10, 15, 25, 40)


def cm(value):
    if type(value) not in (Decimal, float, int):
        raise ValueError('numeric cm required')
    n = Decimal(str(value))
    if not n.is_finite() or n < 0:
        raise ValueError('invalid depth')
    return n


def support(opening, lead, duration):
    """Return decision, first boundary and end. Duration = 17 or 24 civil hours
    on ordinary days. Reject the zero-hour remainder."""
    if not all(type(v) is int for v in (opening, lead, duration)) or lead <= 0 or duration not in (17, 24):
        raise ValueError('whole hours and valid window required')
    cutoff = opening - lead
    return cutoff, max(cutoff, opening-duration), opening


def latest(rows, cutoff, start, end, max_age=6):
    """One site/model. Synthetic retrieval/ingestion times in hours, possibly fractional.
    Each row is (retrieved, sighting_id, ingested, mapping of hour end -> cm).
    """
    if not cutoff <= start < end:
        raise ValueError('future intervals only')
    row = max((r for r in rows if r[0] <= cutoff), key=lambda r: r[:2], default=None)
    if row is None:
        return None, 'absent'
    at, _, ingested, bins = row
    if not at <= ingested <= cutoff:
        return None, 'clock'
    if cutoff-at > max_age:
        return None, 'age'
    hours = [bins.get(i) for i in range(start+1, end+1)]
    if None in hours:
        return None, 'incomplete'
    return sum(map(cm, hours)), 'ok'


def board(before, after, *, verified, continuous, witnessed_clear, stable):
    """Readings are closed cm intervals. An independently verified clear at
    the initial boundary must have an exact zero baseline. Never infer a clear.
    """
    if not verified or not stable:
        return 'reject', None
    if not continuous:
        return 'interrupted', None
    lo, hi = map(cm, before)
    a, b = map(cm, after)
    if hi < lo or b < a:
        raise ValueError('reversed interval')
    if b < lo:
        return 'investigate drop', None
    if witnessed_clear and hi == 0:
        return 'board candidate', (a, b)
    return 'net only', (a-hi, b-lo)


def event(interval, threshold):
    if interval is None:
        return None
    lo, hi = map(cm, interval)
    if lo > hi:
        raise ValueError('reversed interval')
    return True if lo >= threshold else False if hi < threshold else None


def score(pairs):
    """One prequalified stratum, complete cases only, observed then forecast."""
    data = [(cm(y), cm(f)) for y, f in pairs]
    errors = [float(f-y) for y, f in data]
    return dict(n=len(data), **error_metrics(errors),
                median_ae=median(map(abs, errors)) if errors else None,
                tables={k: contingency((y >= k, f >= k) for y, f in data)
                        for k in LEVELS})


def forward(blocks):
    """Ordered non-overlapping blocks of complete (observed, IFS, HRDPS)
    triples. Only use blocks finalized before all decisions in the next one.
    Illustrative wet-forecast median residual, one vote per past block.
    """
    past = []
    for block in blocks:
        shift = median(past) if past else Decimal(0)
        errors = []
        result = []
        for y, a, b in block:
            y, a, b = map(cm, (y, a, b))
            mean = (a+b)/2
            if mean:
                errors.append(y-mean)
            result.append((y, a, b, mean, max(0, mean+shift) if mean else mean))
        yield shift, result
        if errors:
            past.append(median(errors))
