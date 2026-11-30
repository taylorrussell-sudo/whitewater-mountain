# v0.4.1 visual review

Every screenshot uses invented weather and local synthetic images. The wall previews use a simulated Home Assistant shell with a separate origin, fullscreen-sized iframe and floating navigation dock. The phone previews use the standalone dashboard with touch emulation. The capture script exercises the opted-in gallery layout and substitutes labeled local stand-ins for all provider requests. [Provider findings](../../DATA_SOURCES.md#whitewater-webcam-integration-in-v041)

| Preview | What to look for |
| --- | --- |
| [Wall Overview](wall-overview.png) | Essential weather fits at 1920 × 1080 with room for the navigation dock. |
| [Wall Webcams](wall-webcams.png) | The private camera layout shows the selected still, attribution, browser timestamps, Refresh Images and fallback links. The synthetic stand-in and DriveBC fixture are labeled. |
| [Wall enlarged still](wall-enlarged.png) | The Lodge sample uses the available height above the dock and keeps Close within reach. |
| [Wall external link](wall-external-link.png) | The link opens a dismissible destination dialog inside Mountain, with the Home Assistant dock still available. |
| [Wall scroll end](wall-scroll-end.png) | The last content and footer scroll above the floating dock. |
| [Phone Webcams](phone-webcams.png) | At 430 × 932 in light theme, the selected Summit sample, camera controls and refresh state are accessible by touch. |
| [Phone enlarged still](phone-enlarged.png) | The selected synthetic frame opens in place and can be closed to return to the camera controls. |
| [Phone landscape](phone-landscape.png) | At 932 × 430 in dark theme, the image fits the shorter viewport and Close stays visible. |

## Run the preview

From the repository root, run Python 3.10 or later.

```sh
python3 -B review/v0.4.1/preview.py
```

Open `http://127.0.0.1:8767` on that computer for the mock wall, or `http://127.0.0.1:8766` for the standalone dashboard. For the wall, set the browser content area to 1920 × 1080. Choose **Home**, then **Mountain** to simulate leaving and returning. Add `?retain=1` to the wall URL to simulate a host that hides and restores the existing iframe. In **Webcams**, open the official gallery link to see the wall link dialog. In **Info**, scroll to the bottom and check that controls and the footer clear the dock.

Stop the launcher with **Ctrl+C**. Restart with the following command to exercise the local synthetic image flow.

```sh
python3 -B review/v0.4.1/preview.py --resort-stills-demo
```

Open **Webcams**, switch through the five positions, use **Refresh Images**, and enlarge and close the image. **Refresh Data** is a separate control. The `--scenario stale` option includes synthetic stale data and camera failure states. Both loopback services use temporary state and fixture-only data. Actual resort display requires separate private activation. [Pi setup](../../deploy/pi/README.md#whitewater-camera-stills)

To regenerate the PNGs using the browser test dependencies and a local Chromium binary, run the capture script. It sets a fixed browser clock, enables reduced motion, and keeps capture traffic on loopback.

```sh
CHROMIUM_PATH=/usr/bin/chromium python3 -B review/v0.4.1/capture.py
```

The synthetic shell approximates navigation and dock placement. Run the optional WebKit coverage with Playwright's WebKit browser installed on a supported development host. It exercises touch target sizes, portrait and landscape enlargement and dismissal, dock access, internal scrolling and cross-origin view return.

```sh
python3 -m playwright install webkit
WHITEWATER_TEST_WEBKIT=1 python3 -B -m unittest discover -s tests -p 'test_home_assistant_view.py' -v
```

Playwright WebKit approximates the browser engine. Physical touchscreen and iPhone Safari remain device acceptance checks. [Regression results](qa.md)
