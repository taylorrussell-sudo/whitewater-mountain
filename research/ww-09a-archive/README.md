# WW-09A · Preserve this winter’s forecast inputs

**29 December 2026 · Research branch · Go for design review only. Keep v1 collecting.**

[Source and study contract](fields.md) · [Experiments and budgets](evidence.md) · [Go/no-go, commissioning and recovery](gates.md) · [Synthetic results](results.json) · [Dated handoff](2026-12-29_1148_ww-09a-archive.md)

**Recommend qualifying the existing direct monthly v2 path.** The candidate can capture the crucial paired fields from the same response at both sites. Use its four recovery stages unchanged. Start with the existing three point fields, retain the original GFS column from the existing request, then enable the seven-field point shape. This gives the season study separately supplied solid and total water, wet bulb and rain alongside the existing snow depth increment, air and speed. Defer humidity and direction to a distinct review. Nothing here starts that collection.

**The main risk is continuity.** Preserve every committed row. The current transport cannot guarantee that every successful fetch will commit. Pausing for cutover and a lost datagram can leave gaps with no repair. If uninterrupted capture of *every response* is required, hold expansion until an independently reviewed durable delivery design proves that guarantee. Do not risk today's v1 history to speed up new collection.

## Evidence and scope

- Verified GitHub [main at PR #45](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/e553207b3b7eb48605aac194374d732154bb76dc). No remote drift at start. The supplied checkout was four commits behind at `f7430574225d2b85c38c44638415ca8de1294c35`. Used a separate worktree and branch `research/ww-09a-archive` based exactly on `e553207b3b7eb48605aac194374d732154bb76dc`. Reviewed [WW-08A](https://github.com/taylorrussell-sudo/whitewater-mountain/tree/30fec8003189371b0face436b819e22eb5ec50df/research/ww-08a-season-calibration) separately. No research merge.
- Owner status supersedes older release notes. Mountain 0.7.0 finalized, archive v1 active, 0.7.1 merged only. No installation inspected. Hold the existing dashboard, its rollback set and clock settings. Archive work needs no 0.7.1 activation.
- [Pin test](test_qualification.py) loaded local Git objects. The [0.7.0 merge](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/481401899a6d2604eb058b3e0f75baf20e6358a5) encoded core frames accepted by [v1](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/6f99edd726585a3a8de4254bbc2ab0b97497cb21). The [monthly reference](https://github.com/taylorrussell-sudo/whitewater-mountain/commit/82dcf89bac7e6c28c7849d3cb317243f9271de23) preserved that prefix and accepted the expanded frames and a legacy reversion. This verifies source interoperability. No changes between the reference monthly commit and the base in the archive modules, source definitions, store, migration and adapter scripts, writer unit or upgrade tool. The dashboard and collector did evolve, so verify the exact producer separately. Installed hashes, effective process settings, backend recovery and hardware remain open.

## Compare on the same requirements

| Criterion | A · Direct monthly v2 | B · Minimal compatible single-file v2 | C · Smaller point request |
|---|---|---|---|
| Winter utility | Both waters, T, speed, snow, wet bulb, rain and independent GFS T/Z | Same | Core plus both waters. Loses wet bulb and rain. Keep GFS if ever qualified |
| Compatibility and work | Existing [monthly procedure](../../deploy/pi/forecast-archive-monthly.md), copy-only migration, catalog and rollover rehearsal | Existing [historical procedure](../../deploy/pi/forecast-archive-v2.md), same dual reader and four gates, fewer files, later segmentation would need its own migration | Five-field message fails current strict validator. Needs a new negotiated record, sender, reader, verification and approval while retaining all current gates |
| Request load including GFS | 20 HTTP, 45.6 weighted units/day nominal | Same | Same estimated weight. Saves ~32 KiB/day nominal |
| Measured 31-day SQLite growth, normal / stress | 3.43 / 23.32 MiB, active cap resets with each newly opened segment | 3.41 / 23.29 MiB, cumulative cap | Size model only. No compatible writer or backup evidence |
| Encrypted storage and recovery | Prior 43-backup fixture 67.16 MiB. Full restore every success. More files and publication boundaries | Same fixture 431.73 MiB. Same complete recovery obligation. Rewrites older chunks | Unqualified. Would require the same complete exact recovery |
| Interruption and rollback | One authority. After publication keep monthly pin and history even when paused | One authority. After stamp publication keep compatible pin and later writes | No supported cutover or downshift today |
| Decision | **Qualify first** | Decline. Small setup saving, repeated storage cost and finite runway | Decline. No quota advantage, delays the useful fields |

B is the least structural change that can already preserve expanded data under the existing gates. It cannot be inserted as a temporary step into A's v1-only migration. The smallest operational option is continued v1 plus approved detached analysis. Our control added 2.27 / 7.38 MiB in 31 days with no migration or request change. It preserves the present service but cannot create new water sightings. Do not overload a v1 JSON record, split a response into multiple datagrams or bolt on a secondary store. The v1 reader can return unexpected content and the mixed audit can reject it. Independent stores can disagree on commit, cutoff, capacity, backup or rollback. See the [original trade-off](../forecast-archive-expansion/README.md).

## Fastest next approval

Approve review of A and an isolated, synthetic ARM64 rehearsal with the pinned runtime and finalized-release ABI. In a separate decision authorize narrowly scoped, redacted **read-only** preflight evidence from the operator. No deployment approval follows from this report. If both pass, the smallest implementation scope is commissioning the existing writer, recovery tools and opt-ins, plus any specifically reviewed qualification fixes. Leave the renderer, scheduler, ABI, archive selectors and retention alone. A later offline-only exporter can bridge verified detached data to [forecast-1](../../analysis/snowstudy/contract.md).

While waiting, prioritize the [January](../../analysis/snowstudy/january.md) observation permissions and exact board intervals through their own process. Each nominal day before stage 3 forgoes up to eight scheduled expanded responses per model. Prior v1 captures still support raw comparisons. No observation collection, provider requests, credentials, restricted data, live reads, service changes, pruning, merge or deployment here.
