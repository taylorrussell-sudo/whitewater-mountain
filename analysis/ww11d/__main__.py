"""Synthetic-only command. There is deliberately no database argument."""
import argparse
import resource
from time import monotonic
import sys

from .demo import fixture
from .history import study
from .report import render

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--technical", action="store_true")
    parser.add_argument("--measure", action="store_true", help="Linux elapsed seconds and max RSS to stderr")
    args = parser.parse_args()
    start = monotonic()
    print(render(study(*fixture()), args.technical))
    if args.measure:
        print(f"synthetic elapsed={monotonic()-start:.3f}s "
              f"maxrss={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss} KiB", file=sys.stderr)
