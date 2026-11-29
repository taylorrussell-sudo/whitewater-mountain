# Whitewater current stills

Reviewed November 28, 2026, against the deployed v0.4.0 baseline. The candidate keeps official viewing links for all five cameras and an attributed unavailable state in the private gallery. The loopback preview exercises selected-image loading, revalidation, freshness and enlargement with labeled synthetic fixtures. [Previous research](../v0.4.0/whitewater-webcam-research.md) · [Local preview](README.md)

## Published viewing routes

The resort gallery still lists a **Current Image** link for every camera. One HTTPS HEAD per published still at 20:57 Pacific Time (UTC−07:00) returned HTTP 200, `image/jpeg`, `Cache-Control: public, max-age=600`, `ETag` and `Last-Modified`. The reported file modifications were within five minutes of the check. The sampled responses advertised no CORS allowance. [Official webcam gallery](https://whitewatermountainresort.com/webcams/)

| Dashboard camera | Official current still |
| --- | --- |
| Lodge | [Lodge Camera](https://webcams.skiwhitewater.com/webcams/lodge/current.jpg) |
| Summit | [Summit Camera](https://webcams.skiwhitewater.com/webcams/summit/current.jpg) |
| Glory | [Glory Camera](https://webcams.skiwhitewater.com/webcams/glory/current.jpg) |
| Snow Plot | [Summit Weather Station](https://webcams.skiwhitewater.com/webcams/weatherstick/current.jpg) |
| Raven | [Raven Camera](https://webcams.skiwhitewater.com/webcams/raven/current.jpg) |

`Last-Modified` describes the served file. A browser check time describes when retrieval or revalidation ran. Camera capture time, publication frequency and seasonal uptime remain unconfirmed. A ten-minute cache lifetime permits reuse of the same file and says nothing about when the next still will be published. [Historical observations and local Chromium cache checks](../v0.4.0/whitewater-webcam-research.md)

## Access and display

Following a published link allows ordinary household viewing on the provider's own origin. Direct embedding would display the resort's image on the dashboard while leaving delivery to the browser and the resort. Section 2 includes photographs among the site's proprietary material, restricts display, and requires express written permission for listed uses of downloaded material, including copying and redistribution. It gives no express household display exception and does not define its reach across the gallery and camera hosts. No separate camera-host permission surfaced. The owner's household decision for individual weather measurements does not cover imagery. [Resort terms, section 2](https://whitewatermountainresort.com/terms-of-use/) · [Household decision](../../REQUIREMENTS.md#whitewater-private-use-decision)

The JPEG responses establish technical public access. A normal cross-origin image element can display an eligible public JPEG without CORS, but the app cannot read its validators or require a conditional reload through that element. Browser fetch with readable response metadata needs compatible CORS. The gallery's previously verified `X-Frame-Options: SAMEORIGIN` prevents framing its page. A server-side collector would introduce copying, storage and retransmission, with additional provider traffic and maintenance. Public republication introduces another audience and is outside the private dashboard's scope. The candidate uses the official viewing routes and keeps the public site simulation-only. [Technical verification](../v0.4.0/whitewater-webcam-research.md#direct-image-display-in-a-private-dashboard)

## Alternatives checked

| Route | Finding |
| --- | --- |
| OnTheSnow | Its public resort gallery displays all five, while its general terms describe strictly personal service use. Mountain News separately authorizes embedding its free Snow Report Widget and advertises an optional webcam. In the current Whitewater configuration screen, the Single resort settings offered language and width only. The corresponding Whitewater widget returned a snow report with no camera markup for the sampled closed status. The embed offer applies to the widget. A five-image integration or permission to use the gallery's image URLs separately could not be established. [Gallery](https://www.onthesnow.com/british-columbia/whitewater/webcams) · [Terms](https://www.onthesnow.com/news/onthesnow-terms-conditions/) · [Widget documentation](https://www.mountainnews.com/widget/) · [Whitewater widget](https://www.onthesnow.com/widget/snow?resort=499) |
| Snow-Online | The free configurable embed includes a webcam option, but the provider's Whitewater listing shows only Lodge. The widget cannot supply the requested five positions. [Widget configuration](https://www.snow-online.com/widget-configure/) · [Whitewater cameras](https://www.snow-online.com/webcams/ski-resort/whitewater-ski-resort.html) |
| Windy | The standalone widget terms exclude weather apps. Windy separately permits webcam use inside user applications through its keyed API, with visible attribution, API-provided images and free-tier size and 15-minute URL limits. Public listings surfaced two resort-area cameras and another nearby view, with no confirmed five-position match. An API integration would need an account key kept out of public browser code and the repository. [Widget terms](https://account.windy.com/agreements/windy-general-terms-of-use) · [Webcams API terms](https://account.windy.com/agreements/windy-api-webcams-terms-of-use) · [Free tier](https://api.windy.com/webcams/pricing) · [Public listing](https://www.outdooractive.com/en/webcam/area-e-whitewater-ski-resort/803713904/) |
| Hummingbird Lodge, Nelson Pilots and PeakCam | The resort's Hummingbird site links three cameras at the same resort host. Nelson Pilots and PeakCam also reference images at that host. Public display by another site does not establish what reuse it may authorize, and these listings do not cover all five. [Hummingbird](https://www.hummingbirdlodge.ca/winter/explore/webcams/) · [Nelson Pilots](https://www.nelsonpilots.ca/webcams/) · [PeakCam](https://www.peakcam.io/resorts/whitewater/webcams) |
| DriveBC | The existing licensed Highway 6 junction image remains available for the highway approach. Its location is separate from the five resort views. [DriveBC source and licence](../../DATA_SOURCES.md#webcam-validation-in-v0321) |

If a suitable route becomes available, verify its exact camera mapping, permission, provider limits, response validators and date semantics before enabling it. The interaction to validate is one selected still on entry, return, camera change or manual refresh, with normal browser caching and the previously displayed frame available on a temporary failure.
