# Whitewater Mountain Conditions

The private Python/SQLite service serves the existing dashboard with ECMWF IFS HRES, Canadian HRDPS, measured Nelson CS temperatures and derived NOAA GFS freezing levels. This independent household dashboard includes a static simulation for design review and regression testing.

## v0.8.0 · Overview candidate

The private Overview shows Summit snowfall, Lodge opening guidance and Avalanche Canada’s regional discussion above a one-row week, measured temperatures with a separate atmospheric profile, and the selected camera. Open **Discussion** for the complete wording. Automatic display requires both private bulletin access and a separate [default-off setting](mountain_service/README.md#automatic-bulletin-display). Forecast, Weather & Avalanche and official links remain available.

The owner reports v0.7.2 activated with HA Whitewater 0.3.1. Finalization evidence is pending. That integration rejects the new renderer. Keep the accepted installation in place pending separate review.

[Visual comparison, tests and limitations](review/ww-12a-2/README.md) · [Host fingerprints and recovery](review/ww-12a-2/HOST.md) · [Previous review](review/ww-11a-1/README.md)

## Offline forecast verification

Use a detached private forecast archive copy and ECCC Nelson CS hourly observations to evaluate IFS and HRDPS temperature at fixed as-of cutoffs. [Pi operator procedure](analysis/README.md)

Use licensed B.C. exports to analyze regional snowpack and saved point forecasts to compare snowfall amount and phase. [Offline research and source evidence](research/regional-snowpack-forecast-intelligence/README.md)

## Local review

Open `index.html` directly for the six simulated scenarios. To review the private integration, start the service from the repository root with an owner-only state directory outside the repository.

```sh
state_dir=$(mktemp -d)
python -B -m mountain_service serve --db "$state_dir/mountain.sqlite"
```

Open `http://127.0.0.1:8765` for the private dashboard. Collection defaults to disabled. Use repeated `--collect` flags for explicitly authorized sources. The development [service guide](mountain_service/README.md) lists source keys, refresh behavior and cache operations. Add `--collect drivebc_whitewater` to enable the attributed Highway 6 junction still in Overview and Webcams. For private operation, add `--collect whitewater --collect whitewater_weather` to enable the resort snow report and mountain observations. Refresh Data can advance up to six weather batches per UTC day and checks the DriveBC camera when eligible. The status line shows the remaining weather budget.

The private Webcams tab can display the official current stills for Lodge, Summit, Glory, Snow Plot and Raven directly in the browser. Enable this only on the authorized household installation with `MOUNTAIN_WHITEWATER_WEBCAMS=1`. With the setting off, the dashboard uses labeled synthetic samples. The licensed DriveBC junction still uses the existing private integration. [Setup](deploy/pi/README.md#whitewater-camera-stills) · [Webcam findings](review/v0.4.1/whitewater-webcam-research.md)

The loopback preview exercises selected still revalidation, return from another Home Assistant view, the separate Refresh Images control and enlarged viewing with labeled synthetic frames. The review includes 1920 × 1080 wall and phone screenshots. The current embedded link dialog keeps the dock accessible and offers copying. The proposed kiosk viewing flow needs independent review and a separate launcher decision. [Visual review and launch instructions](review/v0.4.1/README.md) · [Wall navigation proposal](deploy/pi/wall-external-viewing.md)

## Automated regression checks

Use Python 3.10+ and Chromium. The tests launch a loopback server on a free port and exercise the static simulation and the private dashboard with synthetic API-shaped weather. They cover all six scenarios and five tabs, snowfall and inversion calculations, keyboard camera selection, 44 px camera targets, severity styling, themes and reduced motion, and layouts from 320 CSS px up to the 1920×1080 wall view. The private tests also cover refresh progress, cooldown, partial failure, stale data and recovery, plus webcam selection, enlarged viewing and image updates.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r tests/requirements.txt
python -m playwright install chromium
python -B -m unittest discover -s tests -v
```

Set `CHROMIUM_PATH` to use an installed Chromium build. The regression record gives the browser, service, ingress, upgrade and proof-of-concept commands and results. The Pi runbook describes recovery evidence, preflight, activation and rollback. [Regression record](review/v0.4.1/qa.md) · [Pi runbook](deploy/pi/README.md#one-command-activation-for-a-reviewed-release) · [Device acceptance backlog](BACKLOG.md)

Home Assistant can synchronize the embedded dashboard to its effective theme. Standalone browsers save their own Light, Dark or Auto preference. Auto uses browser-local daylight hours from 07:00 to 19:00. [Wall theme integration](deploy/pi/home-assistant.md#wall-theme-synchronization) · [Latest verification](handoffs/LATEST.md)

## Deployment direction (approved 2026-11-26)

One application, one codebase, one private household deployment on the Raspberry Pi. The existing public GitHub Pages v0.2.1 simulation is temporary family design feedback, not a second live environment. Retire Pages with separate approval when private hosting is verified, before enabling any public live-data access. Continue GitHub and Codex development using synthetic fixtures and local test servers. Keep all live weather records, caches and private configuration outside the repository.

The intended architecture is a lightweight local service with independent server-side weather adapters, a validated cache, local history storage where permitted, and the existing responsive frontend. LAN access for the wall and family devices; optional authenticated private Tailscale access subject to verification and approval. No public Funnel or new paid service. The [local collection service](mountain_service/README.md) defines the loopback API, SQLite retention and backup, and per-source schedules. The [Pi runbook](deploy/pi/README.md) provides installation preflight, private ingress templates, encrypted configuration recovery, a staged upgrade utility and physical acceptance gates. Production installation and physical-device checks require separate approval.

## Accepted v0.6.0 baseline

This release added Weather & Avalanche guidance, matched-window Lodge snowfall and a shared Atmospheric detail dialog. The prior review documents the synthetic captures, request and cache policy and release notes. [Candidate evidence](review/v0.6.0/README.md) · [Source qualification](review/v0.6.0/source-qualification.md)

## Release review

The wall correction candidate fits all five tabs at 1920 × 1080 in the embedded fixture and keeps hourly guidance, source diagnostics and refresh outcomes in secondary dialogs. [Screenshots and viewport notes](review/wall-layout-profile/README.md)

v0.5.0 starts from the owner-accepted v0.4.2 installation. Overview gives priority to five snowfall and snowpack figures, then the seven-day outlook, station profile, inversion signals and camera preview. Forecast contains the detailed report, model guidance and analysis. [Synthetic visual review](review/v0.5.0/README.md) · [Latest handoff](handoffs/LATEST.md)

The owner reports that production v0.5.1 is finalized and physically accepted. The owner also reports the independently pinned IFS and HRDPS archive is installed, collecting and verified by populated encrypted recovery. [Archive and verification](review/forecast-intelligence-phase-2/README.md) · [Direct monthly commissioning](deploy/pi/forecast-archive-monthly.md)

v0.5.2 adds an estimate from cached air temperatures and clearer GFS coverage. The new surface estimate requires confirmation of Whitewater's station clock. [v0.5.2 review](review/v0.5.2/README.md)

The historical v0.5.3 review covered the following layout. Overview puts the resort report beside the next before-lifts forecast. Forecast compares IFS and HRDPS on matched full hours and plots available Nelson and Lodge temperature guidance. [Window definitions and synthetic visual evidence](review/v0.5.3/README.md)

## Logic
In the static dashboard’s six scenarios, simulated daily snow totals are distributed uniformly over hourly bins for illustrative rolling 24-hour forecast windows (starts 0–48 hours inclusive). Actual alerts use the last 24h; forecast alerts use the maximum 24h total ending within 72h. Values are illustrative, not a calibrated forecast. Real data needs hourly timing, model provenance and validation. Alert levels: 0–4, 5–9, 10–14, 15–24, 25–39, 40+ cm. A qualitative powder interpretation is scenario-defined rather than a numerical scientific score. No safety rating is computed from powder conditions.

### Temperature inversion

Choose **Valley temperature inversion** in Overview to compare simulated temperatures at Nelson valley (~535 m) and Whitewater Lodge (~1,630 m). The observed indicator compares the scenario-start pair. The forecast indicator uses the largest comparable lodge-minus-valley difference and shows its valid hour. Forecast onset and dissipation are bracketed by consecutive comparable samples three hours apart. A duration range is available when both transitions bound the same positive run.

Sources explains the provisional dashboard thresholds. Two station readings indicate a temperature contrast and cannot establish the vertical profile or any layer boundaries. The inversion indicators use their own station comparison, independent of the freezing level, powder alerts, and avalanche ratings.

The inversion ski-context panel adds conditional temperature implications, separates observations and forecast peaks, and displays a simulated valley-fog / clear-lodge contrast only with matching sky data. No sky, snow-quality, or safety inference is made from temperature difference alone. Dissipation brackets describe the end of the positive station difference, not a guarantee of cloud clearance.
