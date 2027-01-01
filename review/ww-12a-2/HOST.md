# WW-12A.2 · Host handoff for Mountain v0.8.0

**Authenticated activation requires a separate HA update.** The [reviewed HA Whitewater 0.3.1 source](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/tree/8ba00192ac3db9c3ddec22dbff9f02de81b9094f/wall/whitewater-access) rejects both new variants. This review used read-only compiler, bridge and frontend files from that revision. No installed files were inspected. The native kiosk remains on its existing path.

## Exact compiler inputs and outputs

Keep every existing `RENDERERS` entry. Add just the two 0.8.0 rows in the separate host review. Use the pair of raw uncompressed HTTP body SHA-256 values as key, before decoding. Each value is `(adapt_07, webcams_enabled, template_sha256)`. The template digest includes the pinned bridge and precedes session substitution. Do not accept any cross-version combinations.

|Version and body|Bytes|SHA-256|
|---|---:|---|
|0.8.0 GET / off|157127|`8c4b4f86801b8c3239f4b1e01c5391e04e7be637af2f1edec695e28ff8a851ac`|
|0.8.0 GET / on|157151|`212aac02bfa09424fb2e3c15de7e485e895a17abc76ee2804e1899e5f622f875`|
|0.8.0 GET /dashboard.js for either|87448|`d60749ebab0872292db2911ab48fea29c8c9af60db73f40fa75d4805d7cf671f`|
|0.7.2 GET / off|140912|`0db4724e65eb2c085fd12085232cb8adc2d9e72f76b7516a07c1dde7d7abb7fd`|
|0.7.2 GET / on|140936|`9b52bd49168b04335280f887c85593dd8e7ecd3b3ee40a57dd58a0506ba45072`|
|0.7.2 GET /dashboard.js for either|71476|`edbd827902f886bcf9725f3144ac3978ee05d558c9e391cbdf94992fc7af00fb`|

|Version|Webcams flag|Pre-session template SHA-256|
|---|---|---|
|0.8.0|False|`484817a7af8fdf58d88b14a1f53b501d4ce888fc067d76e9b06c5455aa9cb106`|
|0.8.0|True|`aa7336a42a9f181d517ff4ec85a7f7580425f7a3ea8aac681c0087a0604c6c55`|
|0.7.2|False|`edf4cac63f2b99cce4acf499791f99f7031bb2089afd908206c8288ea1957309`|
|0.7.2|True|`6c1c03599ce94a8928c9b97c9491654a081fbc672ed5dafa9684d769e3af1e55`|

|Unchanged dependency at review|SHA-256|
|---|---|
|Native v1 block|`f2aa0946c5d1241007d3008b4fd2d0edde361e3a03ec3f2ae3d173f6a16d6c9f`|
|Authenticated v1 substitution|`989b7c6341ec3077fb2e94616bd28d25aee9e03290ccd99baa106fe7c4ced45d`|
|Input view.py before adding entries|`994bda539970c8aff5923b9fc74b04653e7a52d88d366bfa3085e319a54ab6d4`|
|bridge.js|`375891be96d57e726c0c273e4c98c7dd27169915d42bed26b104c579687645e4`|
|frontend/russell-wall-whitewater.js|`54662b7d35a2e18126e2a3cafe29842f175707f3739ed3b2487170ac8da7f8d8`|

[HTTP pins](manifest.json) · [Template pins](templates.json) · [Staged Git objects and lengths](release.json) · [Offline tests](host_test.py)

Preserve 300000/120000-byte ceilings, exact MIME and transport substitutions, script and storage checks, five CSP hashes, one session marker, sandbox, nonce, port and entitlement checks. Recompute and independently review templates if the compiler or bridge changes. The lab used an isolated map with exact candidate pins. It accepted old and new pairs, rejected altered entities, mixed pairs and bridge drift, and exercised the real card with a synthetic host including denial and recreation. The installed version and HA Core were outside the lab.

The weather JSON adds one boolean. The existing no-store guidance GET adds scheduling fields. Keep the existing authenticated `bulletin` operation over `/api/russell_wall_whitewater/guidance/bulletin`, fixed paths without queries, header insertion, 2 MB ceiling, no redirects and entitlement before and after I/O. Guidance stays out of WebSocket weather data. No extra privileges, viewer messages, GIF transport or browser provider polling. Keep the existing selectors, fixed destinations and address fallback for WW-12B.

## Release and recovery sequence

1. Finish v0.7.2 acceptance and verify its actual selector, settings and recovery evidence. The owner reports activation, HA 0.3.1 and independent archive v1. The Git baseline alone cannot establish installed identity.
2. Under separate approval, test all supported pairs and both camera states in the host lab, including denial, revocation, mixed input, wake and recovery. Install the dual-version host first with v0.7.2 still active. Verify native and authenticated paths and targeted encrypted restore.
3. Only after release approval, use the [existing journal and reviewed configuration procedure](../../deploy/pi/README.md) with the verified candidate. The staged runtime is `1c05fc972e10593661a5167105098a121fd4880f`. Requalify another selector against [release.json](release.json). The default needs no new setting. For authorized recurring use only, preserve the existing `MOUNTAIN_COLLECT_ARGS` and add `--automatic-bulletin` alongside `--avcan-bulletin`. Leave Sherpa, camera opt-in and archive settings independent. Verify physical dock, desktop and iOS Companion, visible demand, access control, v1 writer health and encrypted restoration of the pair before finalization.
4. On failure reject the pending release through the journal. Restore Mountain v0.7.2 **and its prior arguments together**. The old CLI cannot parse the new switch. Retain the dual-version host until both paths and independent archive health pass. Only then consider returning HA to 0.3.1. Preserve the journal if recovery fails. No schema migration, archive rollback, cache backup, unit, utility or backup target change. Source-only withdrawal before deployment is closing the PR or reverting its merge.
