# One owner run on the existing Pi · proposed, pending approval

**Yes, provided a verified pair and independent recovery evidence are available.** Reuse a retained pair (A). If the normal job cleaned up its verification copy, prefer a separately approved selective recovery from one existing accepted System snapshot (B). There is no need for a backup run, installation, registration, migration or daemon. A fresh online archive snapshot (C) is technically useful but outside this approved input class. See [acquisition and evidence](acquisition.md) before selecting anything.

This is a **proposal** for an already authorized detached input. No owner or Pi execution occurred. The earlier [reviewed procedure](procedure.md) and its receipt requirement remain intact. The command below adds a UUID cross-check, a paired-history gate and readable output. It does not open a service, use Restic, locate candidates, test a live upgrade or perform acquisition. Physical kiosk acceptance does not authorize any of these actions.

## Before the command

1. Independently review and authorize one exact research commit and this procedure, the chosen pair and creation/removal of **code-only** scratch. Use a trusted local Git repository with that HEAD and full local history, a normal unprivileged login owning its canonical local home (UID ≥1000, no service identity, no writable group/other home), Bash, Git, system Python ≥3.10 with SQLite and UTC zone data. Use a private terminal without session recording. No backup environment, inherited privileged descriptors, sudo, active maintenance, external mounts, synced home or untrusted same-user writers. No need to change a production checkout. Use an already independent analysis checkout only.
2. Acquire **one** eligible pair through A or B privately. Require the verified full System ID, independent record, accepted configuration/runtime, recorded UID/GID and masks, expected archive UUID, watermarks and archive manifest SHA-256 as in [the original gate](procedure.md#input-gate). Confirm source and scope independently. Never select latest by name or count. Unknown, multiple, stale-for-purpose or conflicting candidates, active upgrade during acquisition, missing evidence or unknown state → stop. No snapshot ID or complete recovery record goes to the program.
3. Have the authorized owner-only analysis copy at `$HOME/ww05a-detached` (0700, outside Git and all production and backup paths). Exactly `forecast-archive.sqlite` and `forecast-archive.json`, both 0600 single-link regular files with this owner, no symlinks, replicas or sidecars. If already staged, leave in place. Otherwise use a fresh directory after separate staging approval. Never change ownership or mode of recovery originals. Do not run against an active writer.
4. Have three short entries ready. The public independently approved full research SHA, the independent SHA-256 of the exact **manifest file** including newline, and the expected canonical archive UUID from the private recovery record. The last two go into hidden prompts, never into a command, chat or repository. Do not substitute the DB hash in the JSON, a snapshot ID, or a checksum calculated from the proposed input. No JSON editing or table inspection.

## One Bash block from the independent checkout root

```bash
(
  set +x
  set +a
  unset manifest identity
  set -eu -o pipefail
  umask 077
  fail_pin() { printf '%s\n' 'WW05A tool_or_identity' >&2; exit 9; }
  [[ $EUID -ge 1000 && $EUID == "$UID" && $EUID != 65534 ]] || fail_pin
  read -r -p 'Approved full research commit > ' pin || fail_pin
  [[ $pin =~ ^[0-9a-f]{40}$ ]] || fail_pin
  clean=(/usr/bin/env -i "HOME=$HOME" PATH=/usr/bin:/bin LANG=C.UTF-8)
  localgit=("${clean[@]}" GIT_ALLOW_PROTOCOL= GIT_NO_LAZY_FETCH=1 GIT_CONFIG_NOSYSTEM=1
            GIT_CONFIG_GLOBAL=/dev/null /usr/bin/git --no-replace-objects)
  [[ $("${localgit[@]}" rev-parse HEAD 2>/dev/null) == "$pin" ]] || fail_pin
  launcher=$("${localgit[@]}" cat-file blob "$pin:research/ww-05a-forecast-verification-pilot/owner.py" 2>/dev/null) || fail_pin
  read -rs -p 'Trusted manifest SHA-256 > ' manifest || exit 2
  printf '\n' >&2
  read -rs -p 'Independent archive UUID > ' identity || exit 2
  printf '\n' >&2
  printf '%s\n%s\n' "$manifest" "$identity" | "${clean[@]}" /usr/bin/python3 -ISB -c "$launcher" "$pin"
)
```

The approved SHA is an external trust decision. Never get it by accepting whatever the checkout reports. The launcher is read from that exact local commit. The shell starts a clean interpreter with an empty credential environment. Git replacement objects and network protocols are disabled. The launcher checks the local HEAD and ancestry of the reviewed research, v0.6.0, writer and operator pins. That checks repository history only. It cannot attest to installed Pi bytes. Acquisition must verify those separately. No version discovery or production path lookup. It selects only the named Python modules from that commit, bypassing working copies and bytecode. Staging requires ≥257 MiB free to leave the existing floor plus small code headroom. Temporary code is mode-restricted in a unique directory and removed before success output. The clean unprivileged child gets no backup configuration, raw receipt or inherited extra descriptors. The account itself must lack privileged access. Environment filtering is not OS confinement.

No source data copy or cleanup in this command. Only the code directory created by the launcher is cleaned automatically after ordinary success or failure. No changes to original permissions, shell settings outside the subshell, services or repository. A hard kill or power loss can leave code scratch. Stop for private review instead of wildcard cleanup. Any removal of analysis copies or recovery scratch requires separate authority and exact creation records. Never clean originals.

## Output and stop rules

Exit 0 emits one bounded terminal summary followed by a single JSON line, at most 16 KiB combined. Inspect privately. Either portion can be shared if authorized. [Synthetic example](OWNER-EXAMPLE.md). Keep prompts, all private records, locations and provenance local. A graph of model agreement or a steady forecast cannot certify accuracy.

- 2 missing or malformed expected digest, 3 unsafe or incomplete pair, 4 wrong receipt/UUID or snapshot format/integrity, 5 invalid scientific history, 6 resource or scratch failure, 7 analysis failure, 8 insufficient paired history, 9 unsupported pin or identity. Any other nonzero exit, blank or truncated result is failure. No partial conclusions. Share only the fixed failure category. No retry against a different source.
- Both models require ≥2 sightings each and at least one common complete overnight and one common complete 24 h decision. This is a minimal diagnostic gate, never a skill threshold. A much older accepted pair can be structurally valid yet unsuitable for the latest assessment. Check the UTC span, terminal age and expected watermarks against the chosen evidence. The report stops at that snapshot. Never assume it includes 198 each. Zero eligible pairs at a particular lead are missing support.
- Resource and format limits from [the original diagnostic](procedure.md#safety-and-failures) apply. On any limit stop for review. Do not prune, checkpoint, change the clock, edit manifests or bypass authentication.

### Reading the additional fields

The single pass preserves the compact model and threshold keys and adds `through`, `lodge_whole_h`, `overlap_changed_common`, per-site `snow_nulls`, `to_start` and `at09_next3`. The earlier compact and detailed commands still work independently. No need to run them too.

- Identical retrievals are adjacent exact revisions. Reuse includes returns to an older digest. Numeric differences and jointly numeric bins count all three fields at both sites on common valid endpoints, not distinct storms. Adjacent categories can overlap. Cell changes flag spatial confounding. Suspect 3 h opportunities use 15 minutes of drift tolerance and are not proof of a missed job. See [gap and revision rules](archive.md).
- Snow null counts are leading/interior/trailing/all-empty slots/internal missing timestamps for each site. The last number is an axis gap, separate from nulls. Lodge whole hours count consecutive complete future snow bins beginning at or after ingestion rounded up to a whole hour, ending at the first hole. Negative lag is excluded. Compare this with the raw axis length.
- Joint yes and split are counts on paired decisions for occurrence and each nested threshold. Both no = paired − joint yes − split. Single-model coverage is separate. Planning starts 16 or 09 previous day and ends 09 Nelson. For each lead to **start**, `to_start` lists four-way paired count then IFS and HRDPS vectors [complete early and start decisions, identical totals, mean absolute change cm, earlier ≥5 cm, increased, decreased]. The last two are conditional on earlier ≥5 cm. Equal significant totals are the remainder. Model-specific revision counts may differ. These measure changes in available guidance, including unchanged selections, with no elapsed-bin substitution.
- HRDPS may not cover a whole window 36 h before start. For a second measure on identical support, `at09_next3` compares the single 08→09 snow bin at 6/12/24/36 h before **end** to the decision three hours later, for each model. Counts [different sightings, equal amounts, mean absolute change cm, same sighting reused]. The first three exclude same-sighting reuse. Dry hours and repeated underlying runs can inflate apparent stability. Do not compare those single-bin values to full-window changes. V1 has no run clock or GFS records.
- The Nelson candidate freezes the first 48 complete UTC hours beginning at the first whole hour at least 24 h after **both** histories started. The reported end is exclusive. Counts are matched Nelson CS temperature forecasts at 6/12/24 h cutoffs out of 48. No search for a particularly well-covered interval. If no eligible observations already exist for those hours, document any alternate preselected period based on authorized overlap before inspecting errors.
