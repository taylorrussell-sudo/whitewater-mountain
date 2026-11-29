# v0.4.1 visual review

Every screenshot uses invented weather and local synthetic images. The wall previews use a simulated Home Assistant shell with a separate origin, fullscreen-sized iframe and floating navigation dock. The phone previews use the standalone dashboard with touch emulation. For the live resort sources, the candidate presents official links and an unavailable in-dashboard state. [Provider findings](../../DATA_SOURCES.md#whitewater-webcam-integration-in-v041)

| Preview | What to look for |
| --- | --- |
| [Wall Overview](wall-overview.png) | Essential weather fits at 1920 × 1080 with room for the navigation dock. |
| [Wall Webcams](wall-webcams.png) | The five resort positions show official links. Refresh Images is disabled because resort stills are unavailable in the private dashboard. The separate DriveBC card uses its local review fixture. |
| [Wall external link](wall-external-link.png) | The link opens a dismissible destination dialog inside Mountain, with the Home Assistant dock still available. |
| [Wall scroll end](wall-scroll-end.png) | The last content and footer scroll above the floating dock. |
| [Phone Webcams](phone-webcams.png) | At 430 × 932 in light theme, the selected Summit sample, camera controls and refresh state are accessible by touch. |
| [Phone enlarged still](phone-enlarged.png) | The selected synthetic frame opens in place and can be closed to return to the camera controls. |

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

Open **Webcams**, switch through the five positions, use **Refresh Images**, and enlarge and close the image. **Refresh Data** is a separate control. The `--scenario stale` option includes synthetic stale data and camera failure states. Both loopback services use temporary state and fixture-only data. Ordinary provider links are the only path to current resort images.

To regenerate the PNGs using the browser test dependencies and a local Chromium binary, run the capture script. It sets a fixed browser clock, enables reduced motion, and keeps capture traffic on loopback.

```sh
CHROMIUM_PATH=/usr/bin/chromium python3 -B review/v0.4.1/capture.py
```

The synthetic shell approximates navigation and dock placement. Physical touchscreen and mobile Safari testing remain part of device acceptance. [Regression results](qa.md)
