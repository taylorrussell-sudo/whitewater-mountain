# WW-12A · Whitewater Mountain Overview

**The owner approved this visual design.** [WW-12A.1 automatic regional guidance](automatic/README.md) is the current proposal for review. One shared layout. No release, deployment or live data. [Current wall](screens/current-wall.jpg) · [Proposed wall](screens/light.jpg) · [Dark wall](screens/dark.jpg) · [Phone](screens/phone-dark.jpg) · [Original source review](GUIDANCE.md) · [Measured evidence](TESTS.md)

![Proposed wall with a synthetic Summit report, Lodge opening forecast and regional bulletin above seven dates, a mountain profile and the Lodge camera](screens/light.jpg)

## What to look for in five seconds

In this invented Saturday example the Summit plot reported **3 cm overnight and 6 cm in 24 hours**. Lodge models expect **2–3 cm by Sunday opening**. The regional bulletin describes a cloudy night with light snow. **Monday has the stronger paired signal at 8–10 cm**. Lodge is colder than Nelson. All sampled air is below freezing, while the lower valley is unresolved. The Lodge still shows the mountain, with capture time unknown.

The top row separates three different sources of evidence. The second row answers when to look again, how temperature changes with elevation and what the camera shows. Blue and violet retain the report and forecast identities. The teal heading identifies regional wording without implying a hazard level. The demo selector and theme toggle are review controls. Keep the existing five tabs and trusted theme behavior in the application.

| Card | Keep in sight | Move or simplify |
|---|---|---|
| Snow received | Two equally large report values, base depth, Summit snow plot, elevation, update time, age and 24 h tier. | Open Report for full fields, provenance and cutoff caveat. Date a previous report, remove its current tier and suppress unusable totals. |
| Snow forecast | Next Lodge opening, start, 09:00 assumption, agreement, fixed next 72 h with its own model label. Show both amounts on a split and flag marginal air. | Keep exact windows, model timing, coverage and rolling peaks in Forecast. Keep the resort cutoff independent. Agreement has no probability interpretation. |
| Avalanche Canada | Whole authorized weather field, provider, returned regional title, issue and expiry. Scroll longer wording within the wall card or open Discussion. | Retire the large opening promotion. Keep edition, complete official access, confidence, problems and danger in the existing dedicated views. Do not generate an extract. |
| Seven-day outlook | Keep one button per date, IFS then HRDPS, trace, zero, missing, IFS low/high and hours. The strongest opportunity gets a dated line and a highlighted column. | Keep full threshold and ranking explanations in Forecast. A solo peak says “IFS only · Possible”. Reserve the filled, dashed treatment for a full paired powder event. |
| Mountain conditions | Timed Nelson CS, Lodge and Summit Top readings above the separate GFS profile. A warm Lodge relative to Nelson flags a possible inversion. Show stale times on the affected stations. | Wind, exact coverage, clock caveats and inversion timing belong in Air and Forecast. Now, Next opening and all 49 hourly positions change the profile. Current readings remain above the controls. |
| Webcam | Large uncropped still, camera selector with previous/next, enlargement, Gallery, Refresh, Time-lapse and attribution. | Remove redundant browser times. Use capture or source update only when established. Show unknown capture time otherwise. Preserve errors, stale warnings, DriveBC attribution and licence. Leave routing and playback to WW-12B. |

Remove routine private weather status, duplicate freshness counts, repeated model names, sampling notes and long chart explanations from the scan path. Keep detailed provider credit, licences, checks and last successes in Sources. Move early-check balance and per-source outcomes into Refresh data. Keep busy, cooldown and failure feedback on the initiating control. A failed overall read needs a persistent header warning with last success and a Sources action. A failed individual source needs its own inline state even when the remaining cards work. Keep one short safety reminder, with specific caveats beside the affected value.

## Review the same design under stress

| Question | Chromium captures |
|---|---|
| How does it compare on identical inputs? | Wall light [current](screens/current-wall.jpg) → [proposed](screens/light.jpg) · 390 dark [current](screens/current-phone.jpg) → [proposed](screens/phone-dark.jpg) |
| Is snow worth watching? | [Powder event](screens/powder.jpg) · [4 vs 21 cm](screens/split.jpg) · [Distant IFS-only peak](screens/extended.jpg) |
| How much time is left? | [Remaining whole hours](screens/remaining.jpg) · [Final hour and previous report](screens/final.jpg) · [Missing hours and air, stale report](screens/gap.jpg) |
| Is the valley colder? | [Near freezing with two levels](screens/thaw.jpg) · [Stale observations](screens/stale.jpg) · [Next opening](screens/opening.jpg) · [Next 48 h](screens/range.jpg) |
| Is regional guidance eligible? | [Cold cache](screens/empty.jpg) · [Expired](screens/expired.jpg) · [Missing field](screens/missing.jpg) · [Stopped access](screens/blocked.jpg) · [Partial](screens/partial.jpg) · [Long](screens/long.jpg) |
| How does it fit other displays? | [Desktop](screens/desktop.jpg) · [Tablet](screens/tablet.jpg) · [390 light](screens/phone-light.jpg) · [390 dark](screens/phone-dark.jpg) · [430 light](screens/phone-430.jpg) · [430 dark powder](screens/phone-powder.jpg) · [320 dark](screens/narrow.jpg) · [320 final hour](screens/narrow-final.jpg) |

**Actual visible area with dock** · [1440](screens/desktop-viewport.jpg) · [768](screens/tablet-viewport.jpg) · [430 light](screens/phone-430-viewport.jpg) · [430 dark](screens/phone-powder-viewport.jpg) · [390 light](screens/phone-light-viewport.jpg) · [390 dark](screens/phone-dark-viewport.jpg) · [320 dark](screens/narrow-viewport.jpg) · [320 light](screens/narrow-final-viewport.jpg). The longer sheets put the dock after all content for inspection.

## Try the prototype

From the checkout root run the following command using Python 3. Open [the local review](http://127.0.0.1:4183/) and use Demo to change fixtures. No installation, provider access, service database or credentials needed. The [static entry](index.html), styles, scripts and six existing synthetic camera assets travel together. The browser only loads local files. Stop with Ctrl+C.

```sh
python3 -B -m http.server 4183 --bind 127.0.0.1 --directory review/ww-12a
```

Day buttons, air controls, theme, camera selection, enlargement, gallery and discussion are interactive. The other tabs open abbreviated context for design review. Refresh, official links and time-lapse are inert demonstrations. The original cases are static. The [automatic fixtures](automatic/README.md#try-the-review) add local timers. Neither mode uses live data, provider access, storage or playback. See [reproduction and limits](TESTS.md).

## Decisions before implementation

1. The visual hierarchy, chart highlight, camera controls and placement of routine diagnostics are approved. Verify the five-second goal with household readers at wall distance. Test whether they distinguish the Summit report, Lodge total and regional weather without prompting.
2. Review [automatic demand through the existing bulletin operation](automatic/README.md). This supersedes the passive cache proposal. Production remains explicit until separately approved.
3. Complete the owner's pending 0.7.2 acceptance and finalization independently. The owner reports HA 0.3.1 installed and independent archive v1 active. No device was queried.

**Subsequent scope** — adapt the existing Overview in index.html and mountain_service/dashboard.js, reuse the current snow plan, station gates, forecast details, five tabs, camera loader and external controls. Keep the same application on Pi 5 with 4 GB. Preserve static blue and violet, reduced motion, standalone Auto and parent theme authority. Test long wording, failures, both camera flags, paired and solo coverage, focus, swipe, wake, cold start, memory and redraw cost. Keep transport and policy work separately reviewable. No archive, calculation, collector or persistence changes.

**Recovery** — this branch can be withdrawn without an operational change. A later renderer changes pinned bytes. Review both exact HTML/script pairs and compiled templates in the authenticated host lab, reject mixed inputs, retain the accepted pair and qualify the compatible host first. Require exact release preflight, physical checks and targeted encrypted System recovery of the accepted pairing before finalization. Reject a pending activation through the existing journal, restoring Mountain and prior settings first while retaining the compatible host. Verify both routes and independent v1 health before any host rollback. No new backup target or retained bulletin. [Host precedent](../v0.7.1/HOST.md) · [Release procedure](../../deploy/pi/README.md)
