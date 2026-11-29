# Wall kiosk external viewing proposal

Reviewed November 28, 2026. This is a launcher and Home Assistant proposal for independent review. The v0.4.1 application keeps its existing external-link dialog until the launcher behavior is approved and verified.

The wall needs two independent destinations. Home Assistant hosts the Mountain iframe and its navigation dock. Whitewater's official stills and gallery, Avalanche Canada, and other external sources open in a top-level browser tab at their own origin. The return control must belong to Chromium or the operating system so it stays available if a provider redirects, shows an error, or controls the whole document.

## Recommended launcher mode

Use a normal maximized Chromium window with its native tab strip visible. Keep the Home Assistant wall route pinned as the first tab in the existing dedicated wall profile. Open approved external destinations in separate top-level tabs in that window. A person can tap the persistent Home Assistant tab to return to the Home Assistant wall route and Mountain view, or close the external tab. The provider's page has no access to the return tab. The browser toolbar uses some vertical space. Measure the resulting viewport at the actual wall scale. [Chromium tab controls](https://support.google.com/chrome/answer/2391819?hl=en)

- **Chromium startup**. Inventory the existing launcher, graphical session, active profile, flags, and restart policy privately. For a browser launched with `--kiosk`, `--app`, or `--start-fullscreen`, review a normal maximized startup for the existing Home Assistant URL instead, such as `--start-maximized` with the current wall profile and otherwise applicable flags. Preserve the home route and session across restarts. Pin Home Assistant once as part of the approved setup and verify the pin survives a launcher restart and a reboot. [Raspberry Pi kiosk guide](https://www.raspberrypi.com/tutorials/how-to-use-a-raspberry-pi-in-kiosk-mode/)
- **Home Assistant**. Keep the parent shell, iframe URL authority, existing ancestor allowlist, and normal card sandbox. For the reviewed frontend, its sandbox permits a user-activated auxiliary tab. Confirm the installed frontend matches before review. The external tab inherits the iframe sandbox. The local proof checks ordinary direct viewing for the expected resource types under that policy. Actual providers still need device acceptance. [Home Assistant Webpage card](https://www.home-assistant.io/dashboards/iframe/) · [Home Assistant sandbox flags](https://github.com/home-assistant/frontend/blob/12008d3a06e4197a6b5059ab11a451a035c34dfc/src/util/iframe.ts)
- **Mountain**. After launcher approval, scope any link change to an explicit wall configuration enabled only with the reviewed launcher. Use normal user-activated anchors with `target="_blank"` and `rel="noopener noreferrer"`. Route the gallery, all five official stills, Avalanche Canada, and other approved source links through the same behavior. Keep the current fallback in deployments where the browser's tab controls are unavailable. No app can reliably infer from iframe JavaScript that the host's browser toolbar will remain available. [Anchor security semantics](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a#security_and_privacy)
- **Provider**. The top-level URL makes an ordinary browser request to the original provider. Its terms, network restrictions, caching, redirects and provider chrome remain in effect. The browser receives the provider’s original response, and the application and its server stay outside this request. [Whitewater source assessment](../../review/v0.4.1/whitewater-webcam-research.md)

After approval, first confirm the wall's tab strip stays visible above provider pages, including any full-screen controls used in normal viewing. Verify the return tab with a redirect, an HTTP error and a connection failure. Test an official still, the official gallery and Avalanche Canada with ordinary user-initiated taps. Measure the reduced content viewport with browser chrome visible. Check the actual touch size and visibility of the persistent tab and close control at the wall’s display scale. Check the visible Home Assistant dock, Mountain selection, enlarged view, light and dark themes, scrolling and the bottom controls after return. Confirm Calendar, Music Assistant and other wall routes, reboot, restart recovery, and return to the approved launcher configuration. Check the exact keyboard-free sequence on the physical touchscreen.

## If browser-chrome-free fullscreen is mandatory

A page in a Chromium `--kiosk` tab occupies the visible browser surface. Opening an auxiliary provider tab can hide the Home Assistant tab and its in-page dock. Navigating the parent in place also hides the dock and relies on a route back through browser history. The plain web application cannot keep a touch control above a cross-origin top-level document.

Review the existing compositor or wall shell for a persistent local touch control. Two architectures are viable if the installed kiosk supports them.

| Architecture | Required integration |
| --- | --- |
| Existing wall panel stays above a managed provider surface | Reserve a screen strip for a compositor-owned **Return to Home Assistant** control. A reviewed launcher must switch to the original HA window or workspace. Verify that provider windows, fullscreen, error screens and focus changes cannot cover the return control. |
| Separate provider window with native touch-close controls | Keep the existing HA kiosk behind a managed, non-fullscreen provider window. The existing wall launcher or desktop integration must open that window on which the native close control is always visible. Close must reliably focus the original HA window. Verify how a user click reaches the launcher and keep its authority limited to the reviewed destinations. |

The existing Pi compositor, desktop panel, launcher entrypoint, and Chromium window behavior are unknown from repository evidence. Inventory those components before selecting either fullscreen design. A native wall shell can implement it centrally for the other wall apps too. [Raspberry Pi kiosk guide](https://www.raspberrypi.com/tutorials/how-to-use-a-raspberry-pi-in-kiosk-mode/) · [labwc compositor configuration](https://labwc.github.io/labwc-config.5.html)

## Loopback review

The disposable fixture serves a mock HA parent, a cross-origin sandboxed Mountain iframe, and a separate synthetic provider, all on loopback. The provider rejects framing. Fixtures include a JPEG, gallery, redirected bulletin, and a provider error. The automated check verifies provider-origin top-level navigation, no opener or referrer, and return to the original embedded view after closing a tab. A separate headed Chromium 156 check used pointer input at the native tab strip and returned to the first pinned tab while each provider tab remained open. In that isolated 1920 × 1080 virtual display, visible browser chrome consumed 87 vertical pixels. The fixtures run entirely on loopback. Physical touch and the actual Pi viewport remain device checks.

```sh
CHROMIUM_PATH=/usr/bin/chromium python3 -B review/v0.4.1/wall-external-viewing.py --check
python3 -B review/v0.4.1/wall-external-viewing.py
```

For a manual review, open the printed loopback URL in a normal Chromium window with tabs visible. Pin the first tab using its tab menu. Tap a link, tap the first tab to return, and repeat for the redirected bulletin and unavailable provider. Press **Ctrl+C** in the launcher terminal to stop the fixture. [Review fixture](../../review/v0.4.1/wall-external-viewing.py)
