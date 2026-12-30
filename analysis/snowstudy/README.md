# WW-08A.1 · Snow notebook and opening verification

**29 December 2026 · Offline prototype · Synthetic use only in this review**

[Example eligibility and accuracy report](example.md) · [Input contract and methods](contract.md) · [January priorities and recovery design](january.md)

The notebook records what was observed before seeing model amounts. The Python evaluator independently decides which records can verify which forecasts. Neither component connects to the mountain application. There is no local accuracy result or deployed correction.

## Practice a check

Open [board.html](board.html) locally with board.css and board.js alongside it. If the browser disallows local files, serve **only this directory of synthetic files** on loopback from the repository root using `python -m http.server 8071 --bind 127.0.0.1 --directory analysis/snowstudy` and open `http://127.0.0.1:8071/board.html` on the same machine. Stop with Ctrl+C. No service installation or hosted preview is needed. Use a narrow browser viewport for phone review. Never place private data in a served directory.

1. A fictitious Lodge clear on Dec 28 at 16:00 is preloaded. At Dec 29 09:00 select **Depth reading**, enter 12 and check continuity for this exercise. Add entry. For uncertain limits use e.g. 9 and 11. Select **No new snow** only for an actual observed zero. Nothing defaults to a snow amount.
2. Choose **Correct** on that read, enter 13 and append. The prior row remains visible. Try a different board without a confirmed clear. See advanced fields for original zone, offset, units, instrument, flags, permission ID and notes. Choose **Add a practice board** for additional synthetic sites.
3. Export synthetic JSON and use the ledger-only command below with that path. Reload resets to the preloaded example. The form has no persistence, automatic clock acquisition, file import or backend. Its simulated recording clock advances with the checks. It cannot certify custody, rights or historical availability.
4. To pair the form with the generated plan, use the original Lodge selection and sample times above. Only the final synthetic opening matches. HRDPS deliberately lacks the final hour for that date.

[Desktop screenshot](desktop.png) · [Phone screenshot](mobile.png)

![Synthetic entry form at desktop width](desktop.png)

## Replay from a checkout

From the repository root, use Python 3.11+ with updated IANA America/Vancouver rules including the 2026 change. Standard library only for replay. The following creates new disposable **synthetic** files in private temporary storage. No real data, provider credentials, archive connection, or network needed.

```sh
scratch=$(mktemp -d)
python -B -m analysis.snowstudy.demo --write "$scratch/input" > "$scratch/example.md"
diff -u analysis/snowstudy/example.md "$scratch/example.md"
python -B -m analysis.snowstudy.study "$scratch/input/ledger.json"
python -B -m analysis.snowstudy.study "$scratch/input/plan.json" "$scratch/input/ledger.json" > "$scratch/report.json"
python -B -m analysis.snowstudy.study "$scratch/input/runs.json" "$scratch/input/remainder.json" > "$scratch/retrospective.json"
```

[demo.py](demo.py) defines the deterministic datasets. The retrospective example uses fictitious Dec 2 06Z runs retrieved weeks later and a separately measured five-hour remainder. Its initialization-to-opening lead is ten hours, its decision horizon five. The prospective example covers ten planned openings including light, cold, near-freezing, mixed, major, dry, trace and censored events. The 32-event ledger includes separate Summit reset failures. Coordinates are illustrative, including an invented Summit position.

Check `eligibility`, then `groups[].cases[].audit`, `coverage`, `common`, `comparisons` and `regimes` before reading aggregate `scores`. Unknowns are null or absent. Decimal quantities are serialized as strings in reports to preserve threshold precision. Source inputs require numbers. One report is an analysis output, never an import edition.

**Synthetic caution.** A +3 cm shift fit on two hand-constructed storms reduces training MAE from 3 to 0 cm but increases the next four storms' MAE from 3 to 6 cm. The distinct rolling median challenger ties the paired mean across six eligible blocks, with a leave-one-block-out difference from −0.60 to +0.60 cm. No advantage survives this sensitivity check. No inference about real storms, model ranking, powder odds, travel or avalanche safety.

## Checks and provenance

```sh
python -B -m unittest analysis.snowstudy.test_study analysis/test_*.py
node --test tests/decision.test.cjs
# Optional with already installed Python Playwright and Chromium
python -B -m analysis.snowstudy.browser_check
```

The browser check rewrites the two synthetic screenshots. It intercepts the three local assets in memory with the page offline. Desktop 1360×980 and phone 390×844 are viewport sizes, captures include scrollable content. It tests adding and correcting an entry, exporting and requalifying it, adding a board, reload and horizontal overflow.

Built on main `f7430574225d2b85c38c44638415ca8de1294c35`. Reviewed [WW-08A at 30fec800](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/30fec8003189371b0face436b819e22eb5ec50df/research/ww-08a-season-calibration). Adapted the strict latest-sighting rule, interval bounds, thresholds and block median idea from shadow.py. Replaced simple hour indices and already-qualified triples with offset-aware events, explicit site and product checks, as-of label editions and storm grouping. Reuses [existing descriptive metrics](../verification_metrics.py). No research branch merge, sampler, provider call, archive reader, production asset or deployment change.

Prior evidence only: the owner reported 197 captures per model across Dec 4–28, with no detected cadence gaps. WW-08A recovered some historical cycles and observed a fixed 7:1 conversion, meaningful cell sensitivity and inter-model disagreement. None of those are verified snowfall errors. No private capture or fresh snow measurement was used in this implementation.

## WW-10A · descriptive archive replay

[Investigation and January experiments](investigation.md) · [Operator review and commands](operator.md) · [Synthetic example](replay-example.md). Separate from board scoring. No approved recovery or production changes.
