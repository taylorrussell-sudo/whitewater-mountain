# Authenticated renderer contract · WW-06A

**Deployment blocker.** The reviewed v0.6.0 host fails closed on both candidate documents. A new infrastructure PR, independent review, approved installation, v0.6.0 acceptance and encrypted restoration must precede any Mountain upgrade. This review changes no infrastructure files.

## Source evidence

Infrastructure PR [#8](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/pull/8) was inspected at `26b28ce79e1b7cca13f111d70fb0087e71b11009`. The `wall/whitewater-access` tree matches the documented merge `43c3968936ccac07d2bf2dd115a072e774f52126`. See the [compiler](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/blob/26b28ce79e1b7cca13f111d70fb0087e71b11009/wall/whitewater-access/custom_components/russell_wall_whitewater/view.py), [bridge](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/blob/26b28ce79e1b7cca13f111d70fb0087e71b11009/wall/whitewater-access/custom_components/russell_wall_whitewater/bridge.js), [Core routes](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/blob/26b28ce79e1b7cca13f111d70fb0087e71b11009/wall/whitewater-access/custom_components/russell_wall_whitewater/__init__.py), [card](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/blob/26b28ce79e1b7cca13f111d70fb0087e71b11009/wall/whitewater-access/frontend/russell-wall-whitewater.js), [lab](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/blob/26b28ce79e1b7cca13f111d70fb0087e71b11009/wall/whitewater-access/tests/lab.py) and [browser tests](https://github.com/taylorrussell-sudo/russell-pi-infrastructure/blob/26b28ce79e1b7cca13f111d70fb0087e71b11009/wall/whitewater-access/tests/browser.py). Source inspection and a real card in a disposable browser fixture establish the integration surface. Installed HA configuration and real household sessions were outside scope.

[renderer.py](renderer.py) runs the actual Mountain handler against each camera flag and the script route. Compare the uncompressed response entity bytes, preserving UTF-8 and line endings, before adding a session or changing any code. The repository HTML alone lacks the live attributes and external script tag. Each baseline or candidate document must be paired with **only its matching script**.

|Release|Entity|SHA-256|
|---|---|---|
|0.6.0|HTML off|`b19f2820b8f4eebf7926983d8b07a3ff3fda5f3bfb4b1a8f46df89163e6c7890`|
|0.6.0|HTML on|`47357c82e7dd8e402dcd658a5fae4f6fa9837db85cd2de1aeca6586c16fbc6ec`|
|0.6.0|JavaScript|`b9c1c41ce7d7ae169ea2ec92dadd4a22e8fdf7eb7d369c72976d19b4481f8b3f`|
|0.7.0|HTML off|`526ddfeb248c7f76c11a653ddc91e5da52ff68b5ad4f036af73417f106bec44d`|
|0.7.0|HTML on|`ed58f79c99417e12fd886027ed34446fc344654f164dda8ad42dc24b0d35aad1`|
|0.7.0|JavaScript|`abfe5889a4bd15d01f1c296ad7a7812a56470539e47db58ffc1612a1cd2fecb6`|

[Machine-readable candidate manifest](manifest.json) · [Native code](../../mountain_service/dashboard.js) · [Exact adapter fixture](authenticated.js.txt) · [Offline dual compiler test](bridge_test.py)

## Required infrastructure change

1. Keep the existing immutable release tuple for `d114cfc567e660edf4edf35c2a7982280dad5a2c`. Add a separate tuple for `9d991908c9292e72c94ab619a7cc8f55209aff40`. Dispatch on the paired HTML and JavaScript digests and derived webcam flag. Keep existing origin, MIME, status, transport and byte ceilings (300,000 HTML, 120,000 script). Unknown, mixed or truncated responses fail closed before any script injection. A retry must retrieve a fresh pair. Retain the entire v0.6 compiler path unchanged.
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

## Implementation handoff for the infrastructure PR

Use the access subtree at `wall/whitewater-access`, Git object `cd697683c08ee53267ab598043a79cec13cf138a` at both reviewed revisions. Scope the host change to `custom_components/russell_wall_whitewater/view.py`, explicitly pinned constants, host tests, release packaging and recovery evidence. No new frontend operation or API route is required by this pair. Test the unmodified bridge, Core transport and frontend card against the new compiler. Re-review any change to those three files, package manifests or cached resources. Never switch based on a version string supplied by the client.

**Inputs.** [release.json](release.json) records the commits, CLI versions, utility, runtime objects, byte counts and independent loopback hashes. Candidate off/on HTML lengths are 131953/131977 bytes and JS is 63771 bytes. The HTML comes from GET `/` after the service inserts `data-live`, conditionally adds `data-whitewater-webcams` and includes the `/dashboard.js` script before the closing body. The script endpoint serves the JS file unchanged. Require 200 and the existing HTML and JavaScript media types. Hash before decoding. Reject any pair outside the two rows of releases above, including the superseded review build. Restrict the origin to the existing fixed listener. Preserve no redirects, no cookies, the 8 s upstream timeout and six slots.

**Output references.** [host-reference.json](host-reference.json) pins the host source digests, the four UTF-8 templates **before** session replacement and the ordered five SHA-256 script digests in each CSP. These are regression oracles for the exact compiler with the reviewed bridge. They never authorize unverified inputs. The two adapter digests were independently recomputed. They remain unchanged even though all three served bodies changed.

### Version-specific JavaScript

**0.6.0** keeps the original compiler intact. These five exact substitutions occur once each. In this table JSON string escapes denote actual newlines in the multi-line input.

|Original JS string|Replacement JS string|
|---|---|
|`"await fetch(path, {headers, cache: 'no-store', signal: AbortSignal.timeout(5000)})"`|`"await mountain.request(path)"`|
|`"await fetch('/v1/refresh', {\n        method: 'POST', headers: {'X-Mountain-Refresh': '1'}, signal: AbortSignal.timeout(5000),\n      })"`|`"await mountain.request('refresh-now')"`|
|`"sherpaImage.getAttribute('src')"`|`"mountain.imageKey(sherpaImage)"`|
|`"sherpaImage.removeAttribute('src');"`|`"mountain.clearImage(sherpaImage);"`|
|`"sherpaImage.src = graphic.image;"`|`"mountain.loadImage(sherpaImage, graphic.image);"`|

**0.7.0** uses exactly one replacement instead. Preserve two leading spaces, UTF-8 and internal LF. Exclude the LF after the last line of each fenced block. The complete input is

```js
  // Mountain transport v1 · begin
  const platform = {
    request(path, headers) {
      const refresh = path === 'refresh-now';
      return fetch(refresh ? '/v1/refresh' : path, {
        method: refresh ? 'POST' : 'GET',
        headers: refresh ? {'X-Mountain-Refresh': '1'} : headers,
        cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(5000),
      });
    },
    async graphic(path) {
      const response = await fetch(path, {cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(5000)});
      if (!response.ok) throw new Error('Graphic unavailable');
      return response.blob();
    },
  };
  // Mountain transport v1 · end
```

The complete replacement is

```js
  const platform = {
    request: path => mountain.request(path),
    async graphic(path) {
      if (!/^\/v1\/backcountry\/sherpa\/[0-9]{1,11}\.png$/.test(path)) throw new Error('Invalid path');
      const image = new Image();
      try {
        await mountain.loadImage(image, path);
        const src = image.getAttribute('src') || '';
        const prefix = 'data:image/png;base64,';
        if (!src.startsWith(prefix) || src.length > 3333360) throw new Error('Invalid PNG');
        return new Blob([Uint8Array.from(atob(src.slice(prefix.length)), c => c.charCodeAt(0))], {type:'image/png'});
      } finally {
        mountain.clearImage(image);
      }
    },
  };
```

The full file including the trailing LF hashes to `135038dda9bc710e50fd20c5d90a1f72c48e77d6787cdaf1646e150a4d39203a`. The replacement itself hashes to `989b7c6341ec3077fb2e94616bd28d25aee9e03290ccd99baa106fe7c4ced45d`. Check the substituted JS before the tab suffix against `b487f975af02fd2e712151d16121bde46f2acfe9b8e420c52f48f343081e72be`.

### Shared HTML and session assembly

After JS adaptation apply the following exact page substitutions once each, preserving the original order. The storage substitutions come before the tab hook. Check occurrence counts first.

|Input|Replacement|
|---|---|
|`const homeOrigin = 'http://127.0.0.1:8123';`|`const homeOrigin = mountain.parentOrigin;`|
|`new URLSearchParams(location.hash.slice(1)).get('dock-clearance')`|`'0'`|
|`if (image.hasAttribute('src')) image.removeAttribute('src');`|`mountain.clearImage(image);`|
|`path !== image.getAttribute('src')`|`path !== mountain.imageKey(image)`|
|`image.src = path;`|`mountain.loadImage(image, path);`|
|`sessionStorage.getItem(` and `sessionStorage.setItem(` once each|`mountain.get(` and `mountain.set(` respectively|
|`localStorage.getItem(` and `localStorage.setItem(` twice each|`mountain.get(` and `mountain.set(` respectively|
|`function show(tab) {`|Same literal followed by LF, two spaces and `mountain.set('tab', tab);`|

1. Append one LF to the adapted JS, then `if (document.querySelector('[data-tab="' + mountain.savedTab() + '"]')) show(mountain.savedTab());` with no additional LF. Inline this JS between bare script tags in place of exactly one `<script src="/dashboard.js"></script>`.
2. After the single `<head>` insert `<meta name="mountain-session" content="@@MOUNTAIN_SESSION@@">`. Prepend the entire pinned bridge in a new script immediately before the first bare script tag. Require five scripts. Hash exact script bodies in order with SHA-256 and Base64, including existing whitespace. Reject inventory drift.
3. Insert the reviewed CSP meta immediately after `<head>` before the session meta. Preserve default, base, forms and objects denied, scripts restricted to the five hashes, inline styles only, data images, and connect denied when webcams are off. Only the enabled pair adds `https://webcams.skiwhitewater.com/webcams/` to image and connect sources. Require the pre-session template and CSP to match the references.
4. Retain the authenticated card’s one URI-encoded JSON session replacement with a new random 128-bit nonce, exact parent origin and validated preferences. Opaque sandbox, exact frame source, null child origin, one transferred port and matching nonce are mandatory. Keep theme messages nonprivate. Discard stale ports, late results and retired frames. Preserve tab, theme, camera and cooldown preference allowlists only. Never include login tokens in the document.

### Operation boundaries

- Keep `russell_wall_whitewater/request` limited to `view`, `weather`, `refresh_status`, `refresh` and `image`. Only `image` takes a key. Weather and status return `{status,body}`. Map only explicit user refresh to the existing POST with the required header. Preserve cooldowns, server budgets and no automatic POST on resume.
- Image WebSocket keys remain the exact DriveBC path `/v1/cameras/drivebc_whitewater/[a-f0-9]{64}\.jpg` (JPEG ≤2,500,000 bytes) or existing six local WebP fixture names (≤512,000 bytes). Keep the current full-match rules. Do not accept arbitrary URLs, redirects, query strings, methods, headers, upstream hosts or path fragments.
- The bridge maps bulletin, Sherpa and the numeric Sherpa image to the card’s authenticated HTTP **only**. Use `fetchWithAuth` at `/api/russell_wall_whitewater/guidance/{product}` with cache disabled, redirects rejected and the existing 10 s timeout. Products are `bulletin`, `sherpa` or the full match `[0-9]{1,11}\.png`. Forward only the fixed backcountry routes and current guidance header on metadata. Keep JSON ≤2,000,000 bytes, PNG ≤2,500,000 bytes, strict MIME and the existing status/body or MIME/data envelopes. Preserve `private, no-store`, opt-ins, deadlines and in-memory decode. Erase temporary image and canvas state on expiry, revocation or loss of eligibility. No guidance in WebSocket responses, traces, persistent caches, analytics, backups or errors.
- Check active allowlisted user and matching refresh-token owner before and after I/O. Reject wrong origin, missing, unrelated or revoked sessions and over-limit inputs. Tear down on 401/403 and test disconnect during a read. Preserve redaction and failure isolation.

### External camera viewing

Only opted-in cameras expose the fixed external base `https://webcams.skiwhitewater.com/webcams/time-lapse/` plus Lodge `lodge.gif`, Summit `summit.gif`, Glory `glory.gif`, Snow Plot `weatherstick.gif` or Raven `raven.gif`. DriveBC has no time-lapse. Keep ordinary standalone external anchors isolated. In fullscreen and embedded views retain the address/copy dialog and manual selection fallback. Never automatically load a GIF, grant popups or top navigation, add authenticated proxying, record frames or widen the kiosk allowlist. Check real launcher, clipboard denial, Companion background/return, focus, selection, swipe and cooldown continuity on hardware.

### Test and release gates

|Input or fault|Reviewed host|Dual host requirement|
|---|---|---|
|0.6 off or on with 0.6 JS|Accept|Identical compiled output|
|0.7 off or on with 0.7 JS|Reject both|Accept only the new frozen pair for each flag|
|Either page with the other version’s JS|Reject|Reject both directions and both flags|
|Earlier PR renderer, byte change, truncation, missing or duplicate block, pre-adapted script|Reject unknown pair|Reject before frame creation|
|Literal or storage count change, extra script, stale template or mismatched flag|Keep current checks|Fail closed, never infer a flag or fall back to a looser compiler|
|Wrong frame, nonce, token or viewer, unexpected operation, excessive size, redirect, query or path|Preserve controls|Reject without data or logging, invalidate expired sessions|
|Offline, interrupted decode, close during request, late reply, same-cycle correction, resume|Qualify in lab|One coalesced current read on return, no stale graphic, no automatic refresh POST|

Run [bridge_test.py](bridge_test.py) and compare [the cross-check](release.json) before porting the fixture to the infrastructure lab. The fixture covers pair validation, template generation, mutations, fake session recreation, the dated report with an independent forecast, guidance delivery and HTTP denial. Real Core, physical and recovery checks remain outstanding.

1. Keep the original host and v0.6.0 active. Verify targeted encrypted recovery of the accepted release, selector, configuration, units, ingress and operator utility plus HA component, bridge, card resource registration, viewer policy and dashboard. Preserve owners, modes and protected credentials in private records.
2. Independently review and approve the separate dual host. Install it first only with authorization. Accept v0.6.0 on native and authenticated routes, test denials and privately reproduce recovery of the dual host paired with v0.6.0. Stop and restore the original host if this fails.
3. Only after separate release approval, qualify the exact frozen Mountain bytes with the dual host. Verify both routes, five camera returns, permissions, dock, physical touch, wake, provider budgets and memory-only guidance. Require targeted recovery of the accepted new pair. Keep archive v1 independent.
4. Roll Mountain back first to `d114cfc567e660edf4edf35c2a7982280dad5a2c` with the dual host retained. Verify both routes and archive health. Only then consider restoring the original host. Preserve the operator journal if recovery fails. See [recovery scope](RELEASE.md).
