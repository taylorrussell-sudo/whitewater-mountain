# Release readiness and Pi acceptance

The revised v0.4.1 candidate is for independent review. Current Whitewater imagery and touch-only top-level viewing remain separate from the Mountain layout work. The synthetic gallery, dock clearance, iframe return detection and internal scrolling can be reviewed independently of a provider agreement, kiosk launcher change or automated upgrade. The existing manual deployment and rollback procedure remains preferred while System snapshot compatibility awaits private verification. [Provider findings](whitewater-webcam-research.md) · [Kiosk proposal](../../deploy/pi/wall-external-viewing.md) · [Pi runbook](../../deploy/pi/README.md)

## Outstanding v0.4.0 checks

- Use an approved, existing System snapshot for the targeted recovery drill. In a private scratch directory, select and compare the Mountain configuration, installed units and drop-ins, and `/etc/whitewater-mountain/release.txt`. Check file modes, the known-good release identity and independent access to recovery material. Keep the active release, scheduled backups and installed framing exception in use.
- In the approved v0.4.0 reboot window, check that the Mountain app and expected edge and firewall units regain their recorded state. Verify backend and household LAN readiness, the restricted Home Assistant iframe and automatic wall startup. Check Calendar, Home Assistant and Music Assistant through their usual paths. Record results privately.

## Candidate checks on physical devices

| Acceptance item | Check after approval |
| --- | --- |
| Wall startup and dock | At 1920 × 1080, confirm the essential Overview remains visible at the actual Chromium scaling. Tap the Home Assistant dock from Overview, the end of Info and an enlarged still. Confirm the intended internal scroll, reachable final controls and a clean return without trapped focus or an outer scrollbar. |
| Image interactions | On the wall, check the 44 CSS pixel camera controls, readable sample labels, current official destinations and touch dismissal of enlarged samples. Verify the already licensed DriveBC still separately. Run the synthetic return and revalidation exercise only in an approved development preview. |
| External viewing | Review the launcher proposal separately. For a subsequently approved trial, tap a resort still, the official avalanche bulletin and another external source in turn. Use only touch to return after a redirect and an unavailable page. Check the return control stays reachable and that the Home Assistant view and its dock resume. Confirm the original kiosk startup can be restored. |
| Mobile Safari | On a household Apple device, test portrait and landscape in light and dark mode. Check touch targets, horizontal overflow, internal scrolling, enlarged viewing, dismissal and normal external-link return. A WebKit development engine or a simulated viewport does not reproduce iOS browser chrome or physical touch. |
| Restic System verification | In the established backup context, verify the two archived directory prefixes and any archived record override, the protected template for the existing record, and the exact System snapshot. Test selective recovery and the preflight against that contract before relying on automated activation. Confirm unrelated files remain outside scratch and check that the categories, existing schedule and exclusions still apply. |
| Ingress and rollback | Confirm the same approved parent can frame Mountain and unrelated origins remain denied. In a separately approved update window, keep the v0.4.0 release and compatible settings available. Verify readiness, installed identities and compatible SQLite state. Check the approved rollback procedure with the original framing policy and known-good release. |

Record private URLs, snapshot identifiers, launcher details and device evidence in the private operations handoff. The development previews and test results are synthetic. [Visual review](README.md) · [Development verification](qa.md)
