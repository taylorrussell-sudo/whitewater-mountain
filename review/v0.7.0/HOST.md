# Authenticated renderer contract · WW-06A

**Deployment blocker.** The reviewed v0.6.0 host fails closed on both candidate documents. A new infrastructure PR, independent review, approved installation, v0.6.0 acceptance and encrypted restoration must precede any Mountain upgrade. This review changes no infrastructure files.

## Source evidence

Infrastructure PR [#8](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/pull/8) was inspected at `26b28ce79e1b7cca13f111d70fb0087e71b11009`. The `wall/whitewater-access` tree matches the documented merge `43c3968936ccac07d2bf2dd115a072e774f52126`. See the [compiler](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/blob/26b28ce79e1b7cca13f111d70fb0087e71b11009/wall/whitewater-access/custom_components/russell_wall_whitewater/view.py), [bridge](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/blob/26b28ce79e1b7cca13f111d70fb0087e71b11009/wall/whitewater-access/custom_components/russell_wall_whitewater/bridge.js), [Core routes](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/blob/26b28ce79e1b7cca13f111d70fb0087e71b11009/wall/whitewater-access/custom_components/russell_wall_whitewater/__init__.py), [card](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/blob/26b28ce79e1b7cca13f111d70fb0087e71b11009/wall/whitewater-access/frontend/russell-wall-whitewater.js), [lab](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/blob/26b28ce79e1b7cca13f111d70fb0087e71b11009/wall/whitewater-access/tests/lab.py) and [browser tests](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/blob/26b28ce79e1b7cca13f111d70fb0087e71b11009/wall/whitewater-access/tests/browser.py). Source inspection and a real card in a disposable browser fixture establish the integration surface. Installed HA configuration and real household sessions were outside scope.

[renderer.py](renderer.py) runs the actual Mountain handler against each camera flag and the script route. Compare the uncompressed response entity bytes, preserving UTF-8 and line endings, before adding a session or changing any code. The repository HTML alone lacks the live attributes and external script tag. In the two accepted releases either document in a row group must be paired with **only its matching script**.

|Release|Entity|SHA-256|
|---|---|---|
|0.6.0|HTML off|`b19f2820b8f4eebf7926983d8b07a3ff3fda5f3bfb4b1a8f46df89163e6c7890`|
|0.6.0|HTML on|`47357c82e7dd8e402dcd658a5fae4f6fa9837db85cd2de1aeca6586c16fbc6ec`|
|0.6.0|JavaScript|`b9c1c41ce7d7ae169ea2ec92dadd4a22e8fdf7eb7d369c72976d19b4481f8b3f`|
|0.7.0|HTML off|`8f0ee802d0eeadd0404a86a775dc7657621370f5810e553465fad5de172d300a`|
|0.7.0|HTML on|`6fc054443408ec40e89248e247c06ba118ff1555cccb4a608c04c8ea4deb410c`|
|0.7.0|JavaScript|`2e0b83d23e23c25ac721737d0a94791cdaaff26d7fdedd0af5f4edcdc45b0df1`|

[Machine-readable candidate manifest](manifest.json) · [Native code](../../mountain_service/dashboard.js) · [Exact adapter fixture](authenticated.js.txt) · [Offline dual compiler test](bridge_test.py)

## Required infrastructure change

1. Keep the existing immutable release tuple for `d114cfc567e660edf4edf35c2a7982280dad5a2c`. Add a separate tuple for `4b34f101f9145e280086e2529d0859b07ddcc6f1`. Dispatch on the paired HTML and JavaScript digests and derived webcam flag. Keep existing origin, MIME, status, transport and byte ceilings (300,000 HTML, 120,000 script). Unknown, mixed or truncated responses fail closed before any script injection. A retry must retrieve a fresh pair. Retain the entire v0.6 compiler path unchanged.
2. For the 0.7 tuple only, replace **once** the exact native text starting with the two spaces before `// Mountain transport v1 · begin` through the final `end` character of the matching end marker, excluding the subsequent LF. Pin those full bytes in host source from the reviewed commit. SHA-256 `f2aa0946c5d1241007d3008b4fd2d0edde361e3a03ec3f2ae3d173f6a16d6c9f`. Use [authenticated.js.txt](authenticated.js.txt) without its one trailing LF, SHA-256 `989b7c6341ec3077fb2e94616bd28d25aee9e03290ccd99baa106fe7c4ced45d`. Reject count mismatches or leftover dashboard fetches. Do not use marker-based wildcards in production. Versioning this small interface reduces substitution churn but every renderer still requires exact review.
3. Reuse the reviewed HTML compiler after that swap. Exactly once replace the home origin literal with `mountain.parentOrigin`, dock query with zero, road-image clear/key/load sites with bridge methods and tab entry with the saved-tab hook. Assert localStorage get/set counts 2/2 and sessionStorage counts 1/1 before mapping to scoped preferences. Append the validated tab restore, inline the authenticated dashboard once, add exactly one session placeholder and prepend the pinned bridge. Keep five script hashes in the generated CSP. Never load code from the research branch or execute a compiler extracted at runtime. The Python fixture borrows a pinned compiler suffix strictly for the offline experiment.
4. Preserve opaque `allow-scripts` isolation, exact parent and source checks, message nonce, port, session teardown, private household allowlist, viewer and refresh-token checks before and after I/O, concurrency bounds, error redaction and request validation. Preserve default-deny CSP, no forms/base/objects, hashed script inventory, data images only for existing bridge operations and the single permitted resort path only in the enabled variant. No new permissions, inline script exception, general proxy operation, URL input, native endpoint, token exposure or raw guidance in WebSocket logs.
5. Only if host code actually requires a different mapping, review a replacement adapter independently and repeat all hashes and tests. No bridge/card behavior change was needed in this fixture. Keep native Mountain usable directly with its own same-origin GETs, manually gated POST, CSP, no-store reads, fixed image paths and existing headers.

|Operation|Native|Authenticated|
|---|---|---|
|Weather and status|GET `/v1/weather` and `/v1/refresh`|Private port to the existing finite WebSocket operations|
|Explicit Refresh Data|POST `/v1/refresh` with `X-Mountain-Refresh: 1`|`refresh-now` maps to the exact refresh operation|
|Bulletin and Sherpa metadata|GET fixed backcountry JSON with `X-Mountain-Guidance: 1`|`mountain.request` through the existing authenticated HTTP guidance route returning status and body|
|Sherpa PNG|Same-cycle digits and PNG suffix only|`mountain.loadImage` on a temporary image. Numeric image key goes to authenticated HTTP, validate data prefix, bound bytes, convert to in-memory Blob, clear temporary source. Common decode, expiry and canvas rules follow|
|DriveBC and opted-in resort stills|Existing separate camera paths|Existing bridge road allowlist and direct HTTPS still policy. Time-lapse remains an external address|

## Acceptance owed by infrastructure

Run the real HA Core lab against both immutable Mountain releases, both flags, four valid pairs and all mixed or mutated pairs. Exercise absent and duplicate literals, extra scripts, arbitrary query/path and stale nonce rejection, wrong source/origin, unlisted or revoked users, timeout, disconnect and late responses, asset size limits, malformed PNG, no-store headers, cache expiry and same-cycle retry. Confirm no guidance traverses WebSocket/debug logging or storage. Recreate the card after backgrounding and confirm tab, camera, cooldowns, theme and exactly one current read. Confirm authorized manual refresh only. Exercise 401 and 403 before retrieval and after revocation during delivery. Verify the existing v0.6.0 route with the installed dual host before changing Mountain. See [release gates](RELEASE.md).
