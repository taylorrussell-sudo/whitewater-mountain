# WW-11A.1 · Expert mountain weather

**Proposed v0.7.2** · Base `a4e7125fdbb18bd7e35e119155c1ca6b7de66cdf` · Runtime `756b747485c983d31bb8a3849478f7b6c98cc1e5`

[Sources, rights and timing](SOURCES.md) · [Validation](TESTS.md) · [Renderer digests](manifest.json) · [Staging evidence](release.json)

## Reading the forecast

1. On **Overview**, tap **Expert weather** beside the model agreement. The rest of the forecast card still opens the snow comparison. From a selected day, **Check coverage** carries that opening into the discussion. A separate tap avoids retrieving a bulletin on page load.
2. On **Forecast**, expand **Expert weather** to read Avalanche Canada's discussion alongside the Lodge table. In **Weather & Avalanche**, it appears automatically above Sherpa, separate from ratings and problems. Long wall discussions scroll inside the panel or open at full size. The full text preserves changes across periods, phase, timing, geography and uncertainty where supplied. No sentence ranking or keyword labels.
3. **Full discussion & model hours** shows the bulletin title, issue, expiry, edition version and original weather wording as normalized text. The separate model section shows the chosen interval, both available amounts and when each model accumulates half its snow. The full final hour in progress stays labelled. If the discussion expires or the service fails, the model section remains usable.
4. Use **Open Mountain Weather Forecast** for MSC's separate product. Check whether the night is included and whether any enhancement or phase change applies to the southern Selkirks at Lodge elevation. The app cannot determine that from bulletin validity alone. A forecast of heavy snow elsewhere does not change the Whitewater outlook. No evidence establishes superior local accuracy.

## Rendered examples

All data and images below are synthetic. Wall screenshots include a 96 px mock dock. Phone Overview, Forecast and Weather captures include vertical content beyond the 844 px viewport. Detail and scrolled sources show the actual viewport.

| Surface | Wall · 1920 × 1080 dark | Phone · 390 light | Narrow · 320 dark |
|---|---|---|---|
| Overview | [Snow card](screens/1920-overview.jpg) | [Week](screens/390-overview.jpg) | [Week](screens/320-overview.jpg) |
| Forecast | [Expanded](screens/1920-forecast.jpg) | [Expanded](screens/390-forecast.jpg) | [Expanded](screens/320-forecast.jpg) |
| Weather & Avalanche | [Both panels](screens/1920-weather.jpg) | [Stacked](screens/390-weather.jpg) | [Stacked](screens/320-weather.jpg) |
| Expert detail | [Full dialog](screens/1920-detail.jpg) | [Discussion](screens/390-detail.jpg) · [Sources](screens/390-sources.jpg) | [Discussion](screens/320-detail.jpg) · [Sources](screens/320-sources.jpg) |
| Expired | [Fallback](screens/1920-expired.jpg) | [Fallback](screens/390-expired.jpg) | [Fallback](screens/320-expired.jpg) |

![Synthetic regional discussion and independent model timing](screens/1920-detail.jpg)

## Release and acceptance

**Keep the owner-reported finalized Mountain 0.7.1 and Whitewater HA 0.3.0 in service.** No deployment or host approval is implied. The [existing runbook](../../deploy/pi/README.md#one-command-activation-for-a-reviewed-release) still applies.

* No new production dependency, secret, switch, provider, transport operation, account, persistent configuration, schema, archive input, backup path or recovery step. Keep both Avalanche Canada opt-ins unchanged. Verify continued authorized bulletin access before release. Disabled or stopped access retains contextual official navigation. No chart fetch before enlargement.
* New HTML and JavaScript bytes require a separate authenticated renderer review. Check both webcam pairs against the [manifest](manifest.json), recalculate complete host template hashes and reject mixed pairs. Verify the actual host compiler, transport, sandbox, revocation and return in its own lab. Retain support for the accepted pair and authorize a compatible host first. No changes to Home Assistant here.
* The existing external control handles `https://avalanche.ca/weather/forecast`, validated Avalanche Canada forecast paths and fallback `https://avalanche.ca/en/map`. Verify these with the wall owner separately if direct opening is desired. No new destination or viewer bypass. Confirm embedded address/copy, focus return and dock continuity. Mobile time-lapse works per owner. The existing wall exception remains.
* With separate approval, verify the installed selectors and targeted encrypted System recovery for the current configuration, units, release record and compatible host. Preflight the exact reviewed SHA and CLI version before any switch. Confirm ingress, headers, no-store, provider limits, restart behaviour and independent v1 archive health. Test expiry, long text, disabled access and corrections using fixtures before device checks.
* On the physical wall verify text at viewing distance, all tabs, touch, dock, wake and light/dark themes. In Safari and Companion verify narrow layouts, seven days, nested dialogs, direct links where permitted, one-finger scrolling, dismissal and return. Check the published location and period manually against the approved display. Verify an unchanged model split with and without the discussion.
* Reject a pending candidate through the existing journal to restore Mountain and its exact prior settings first. After finalization use the approved prior selector and matching verified configuration. Retain the compatible host through rollback. Finalize only after owner acceptance and verified targeted encrypted recovery of the accepted pair. No expert content belongs in a recovery set.

## Deferred

Machine access to MSC regional prose, automatic period matching, directional comparisons, local skill scoring and history remain outside this release. They need supported usage, comparable time and elevation metadata and independent evidence. No change to WW-11B.1, snow conversion, archive v1 or recovery tooling.
