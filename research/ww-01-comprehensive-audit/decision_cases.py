"""Research specification examples only. Never imported by the dashboard."""
from decimal import Decimal as D
from statistics import mean, median
from math import sqrt
from analysis.verification_metrics import contingency, error_metrics


def assess(a, b, *, fresh=(True, True), hours=24, timing=None, phase=False):
    """Compare synthetic totals already matched for site, time and units."""
    a, b = [D(str(v)) if v is not None and ok else None for v, ok in zip((a, b), fresh)]
    if a is None or b is None:
        return ("insufficient" if a is b else "IFS only" if b is None else "HRDPS only",)
    low, high = sorted((a, b))
    spread = high-low
    flags = []
    if hours == 24:
        flags.extend(f"split {x}" for x in (15, 10, 5, 25, 40) if low < x <= high)
        if low >= 15:
            flags.append("joint powder")
    if high == 0:
        flags.append("both dry")
    elif low == 0:
        flags.append("dry vs snow")
    if spread >= 5:
        flags.append("amount gap")
    if high >= 5 and spread >= high/2:
        flags.append("relative gap")
    if timing is not None and low >= 5 and abs(timing) >= 3:
        flags.append("timing")
    if phase:
        flags.append("phase sensitive")
    return tuple(flags)


cases = [
    (0, 5, ("split 5","dry vs snow","amount gap","relative gap")),
    (2, 7, ("split 5","amount gap","relative gap")),
    (9, 13, ("split 10",)),
    (14, 16, ("split 15",)),
    (15, 20, ("joint powder","amount gap")),
    (25, 30, ("joint powder","amount gap")),
    (35, 40, ("split 40","joint powder","amount gap")),
    (10, 30, ("split 15","split 25","amount gap","relative gap")),
]
for a,b,expected in cases:
    assert assess(a,b)==assess(b,a)==expected
    print(a,b,*expected)
assert assess(0,0)==("both dry",)
assert assess(15,15,fresh=(False,True))==("HRDPS only",)
assert assess(20,None)==("IFS only",)
assert assess(None,20,fresh=(True,False))==("insufficient",)
assert assess(16,16,timing=-6,phase=True)==("joint powder","timing","phase sensitive")
assert assess(16,16,hours=17)==()
assert assess(14.99,15)==("split 15",)
assert assess(sum([D("14")]+[D(".1")]*10),15)==("joint powder",)

# Illustrative losses only. Never score a missing forecast as zero.
observed = [20,18,16,15,10,0]+[0]*14
issued = [18,20,16,13,15,16]+[0]*14
errors = [f-o for f,o in zip(issued,observed)]
stats = error_metrics(errors)
assert stats["bias"]==.95 and stats["mae"]==1.35 and stats["rmse"]==sqrt(293/20)
assert median(map(abs,errors))==0
counts = contingency((o>=15,f>=15) for o,f in zip(observed,issued))
h,m,f,c = [counts[k] for k in ("hits","misses","false_alarms","correct_negatives")]
assert (h,m,f,c)==(3,1,2,14)
assert (h/(h+m), f/(h+f), h/(h+m+f))==(.75,.4,.5)
# Separate synthetic probabilistic instrument, never derived from two totals.
assert mean((p-y)**2 for p,y in [(.25,0),(.75,1)])==.0625
print("PASS proposed examples and metric checks")
