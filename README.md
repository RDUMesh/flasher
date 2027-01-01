# RDUMesh flasher

[flasher.brandyapple.com](https://flasher.brandyapple.com) distributes regional MeshCore and KeyMind Cascade companion firmware and standalone builds for selected radios. Choose a device first. The recommended build is selected initially. A manual choice persists for that device in the tab. If it disappears, choose again. Each additional family appears only for boards with complete packages. The [inventory](inventory.md) covers 49 portable upstream entries plus the LowMesh Pocket-Ranger, with 55 distinct build choices. The catalog in `site/boards.json` drives both release matrices, packaging, download verification, hardware-specific erasure and the browser. Use only hardware supporting 910.525 MHz. The V4 Cascade target is V4.2/V4.3 with FEM. The Pico W and Pico 2 W use manual UF2 copies. Pairing instructions appear only after a successful browser firmware transfer.

## WebMCP setup tools

Use the active role’s device and release lists to obtain an exact id, family and folder. Pass those to get_configuration_defaults, validate_configuration or prepare_configuration. Optional scope and pathBytes strings check the fixed regional settings. A public name is required for fresh room setup and optional for repeaters. Companion builds have no editable setup fields. Validation covers public inputs only. Each scope and pathBytes result pairs the expected catalog value with assumed (omitted), validated (supplied and matched) or mismatch (supplied and different). An assumed default can pass validation. hardwareVerified is always false on this tool.

On explicit request prepare_configuration selects the build and fills the public name for review. The operator handles credentials, confirmation and hardware. get_provisioning_status takes no arguments and reports this tab’s progress and checks. Reloading clears that history. Use the ordinary picker when browser tools are unavailable.

## Companion installs

Choose **Update** to write firmware without erasing, or **Fresh install** to clear existing data. Back up first, especially when switching firmware families. Confirm the hardware, then choose **Flash my radio** or **Erase and flash my radio**. Connect one radio at a time.

Nordic targets use the usbProfile in site/boards.json. Accessory variants inherit their physical board’s profile. The mappings in site/nordic-usb.js come from [MeshCore board definitions](https://github.com/meshcore-dev/MeshCore/tree/main/boards), [variant build settings](https://github.com/meshcore-dev/MeshCore/tree/main/variants) and [bootloader definitions](https://github.com/meshtastic/nRF52_Bootloader/tree/master/src/boards). Multiple models share USB identifiers. Check the actual model before flashing. The browser can require a new permission when a port changes. If installed firmware does not support the USB reset, use the board’s bootloader instructions or the UF2 download.

The firmware and any separate erase utility are verified before transfer. Nordic companions wait briefly for a return in application mode without asking for extra permission just to check startup. ESP32 transfers finish after the reset command and transport disconnect. Without a confirmed return the summary asks you to wait for startup before unplugging. Included regional defaults describe the build, not a readback of saved settings. Standalone builds show the device’s own instructions.

## USB setup for repeaters and room servers

Choose settings before flashing. Back up your radio before choosing an erase option. For RAK4631 and Heltec Mesh Node T096 repeaters and room servers, connect one radio. The main action starts DFU over USB using a 1200-baud touch when needed. Both serial-only and USB drive bootloaders are supported. If the browser needs permission for a new mode or multiple ports match, select the intended port in the pending step. No drive or case access is required for normal setup.

On Nordic boards, **Erase before flashing** downloads and verifies both packages first. It waits for the bootloader to return before sending firmware. A RAK4631 or T096 can return as a newly authorized handle after the selected port disappears. If the bootloader does not return, enter DFU and flash without erasing again. **Erase only** stops after sending the erase utility.

After flashing, the page retries opening the same port and reading the initial firmware version for about 30 seconds. Outside the RAK4631 handoff, a different port requires manual selection. For a fresh configuration on a different port, check the radio name and public key before applying credentials. Automatic retries never replay configuration writes. Wait for the unplug message after verification and USB release.

## Room servers

Choose [Room Server](https://flasher.rdumesh.org/?role=room-server) and match the exact hardware. RAK4631 defaults to Standard. Choose Ethernet only with a RAK13800. Use a 910.525 MHz capable radio. The reviewed full builds in rooms.json cover Cascade’s ESP32 and Nordic hardware, excluding 400 MHz modules and generic ESP-NOW. Reduced and bootloader bundles are alternate builds for the same boards. The image workflow checks both releases using the same Cascade assets, digest checks, notices and USB formats as repeaters.

Fresh setup requires a public room name and a confirmed admin password. The editable guest password defaults to `hello`. Anyone who knows it can join and post. Setup applies the companion scope and two-byte paths, repeater advert intervals and saved-position policy where supported. Saved coordinates can appear on public maps. It verifies the radio and credentials over USB, leaves forwarding and flood rules untouched and reports the actual repeater state. Keep settings skips writes. Run `python3 test_rooms.py http://127.0.0.1:8080` against the assembled site with Playwright for simulated transfers.

## Adding a companion

Give each exact hardware combination its own key in site/boards.json. Include only qualified family mappings, one preferred family ID and a reason. Omit unsupported targets entirely. Add the family description and manifest metadata in site/app.js and extend scripts/audit_catalog.py when qualifying a new family. Run python3 test_picker.py for simulated package loss, fallback and keyboard tests. Release matrices and sync require complete packages only for the mapped targets in each family.

## Defaults and updates

Fresh Squatch Mesh installs on the LILYGO Pager and ThinkNode M9 default to Eastern time with automatic daylight saving changes. To change an existing installation, choose Clock → time zone → Eastern (New York, Toronto).

Bluetooth companions advertise as `RDUMesh-<node name>` by default. A saved custom Bluetooth name takes precedence on firmware that supports it. Restart the radio after renaming it to refresh the advertised name. Long names may appear shortened. This applies to MeshCore, KeyMind Cascade, MishMesh, Solo, Wadamesh and Squatch Pager and M9 when Bluetooth is enabled.

At startup both builds apply 910.525 MHz, 62.5 kHz, SF7, CR 4/5, us-nc and two-byte path hashes. scripts/regional.py changes the upstream build flags and gives the existing path_hash_mode initializer a build-time value of 1. It stops if the expected upstream source changes. Revisit the patch when [MeshCore #4261](https://github.com/meshcore-dev/MeshCore/issues/4261) lands. The package has no shared identity, custom PIN, or phone configuration. Public, #test and #rdumesh are available on a fresh installation. Existing channels and unrelated preferences are left to each firmware’s storage loader. The regional fields are reapplied on each boot. Back up before changing families because cross-family storage compatibility is unverified. The Nordic path uses upstream erase utilities for optional clean starts. Run python3 fetch_erasers.py before deployment. The ESP32 path erases only when explicitly installing the merged image.

## Releases

GitHub Actions checks MeshCore at 09:17 UTC and KeyMind Cascade at 09:47 UTC. Each run builds the newest missing member of the two most recent eligible upstream releases. Drafts and prereleases are excluded. Cascade includes dev in the stable tag name. Use workflow dispatch to catch up sooner. Only main can publish. Failed validation leaves the previous release available. For a new regional rebuild of an existing tag, revise the corresponding namespace in scripts/next.py, its workflow and sync.py together, and update the release tests.

Every target runs in an isolated job pinned to the upstream commit. The verification job checks every file for the target list supported by that upstream version (108 for the full catalog). It checks chip headers, bootloader and partition offsets, UF2 family, application-only DFU and SoftDevice compatibility, scope and public channel data. The manifest records the upstream SHA and file digests. The publish job receives only the verified files. Checksums verify transfer integrity. They do not authenticate a publisher.

Cascade uses Full Companion where available and standard companion targets for the L1 EINK and Pico variants. scripts/cascade.py sets the radio parameters independently of Cascadia preset lookup, keeps continuous reception as the default and verifies the upstream CLI compression transforms before applying regional changes. Changes to those sources may require review.

The isolated LowMesh build applies patches/cascade-ranger.patch to the Cascade RAK4631 Full target. It uses Cascade’s companion button wake mechanism and the Ranger pin map and PRO detection. The separate RAK4631 job runs without that patch. Ranger hardware observations below apply to MeshCore only.

## Container deployment

The Flasher image workflow packages the frontend, erase utilities, verified firmware and source bundles into ghcr.io/rdumesh/flasher:latest. It runs on site and image workflow updates on main, daily at 13:45 UTC and on manual dispatch. The site uses the existing Traefik network and hostname. No writable web root or host sync jobs are needed.

The picker defaults to the newest eligible upstream version. Previous is the preceding distinct upstream release, never another regional build of the current tag. For example, MeshCore 1.19.0 and 1.18.0 occupy the two slots until a newer upstream release moves the window. The regional revision and build date do not determine release order.

The image build checks the upstream release lists against the verified GitHub packages for each family and device. Repeaters use the corresponding Cascade releases. Only firmware with matching hardware and complete packages appears. MeshCore 1.18 lacks the Pico 2 W target. The Pocket-Ranger patches require newer source layouts. MishMesh 1.7 lacks the L2 Pro. Both Pager releases check for SX1262 and LR1121. M9 uses the last two distinct stable pointer values.

Missing packages block image publication. After both the Docker archive and GHCR image publish, a separate cleanup job rechecks the release inventory and removes superseded BIN, UF2 and DFU ZIP assets within recognized families. It preserves sources, reports, notices, metadata, unrelated releases and newer uploads. If the inventory changes, retry the image workflow. Temporary firmware job artifacts expire after two days and the downloadable Docker archive after seven.

### Run your own copy

The Linux amd64 image is public. Run the following command and open http://localhost:8080. For remote browser flashing, serve it over HTTPS.

```sh
docker run --rm -p 127.0.0.1:8080:80 ghcr.io/rdumesh/flasher:latest
```

### Production updates

[flasher.rdumesh.org](https://flasher.rdumesh.org) runs on Yonderway. Its host-specific Compose project has separate flasher and Traefik services. The repository root Compose file is for the saru preview.

Install deploy/update-flasher.sh beside the production compose.yaml. Cron runs it every five minutes as the deployment user. It pulls anonymously and compares the image ID with the running container. A changed image must serve the page and catalogs on a loopback port before Compose replaces just the flasher. The script compares production HTTPS responses against the candidate and restores the previous image on failure. Traefik stays up. The local rollback tag keeps one prior deployment.

Run `./update-flasher.sh --verify` to check the registry and exercise preflight even when unchanged. Check logs with `journalctl -t rdumesh-flasher-update`. Pause the cron entry before manual rollback. Tag ghcr.io/rdumesh/flasher:rollback as ghcr.io/rdumesh/flasher:latest and run `docker compose up -d --no-deps --pull never flasher`. Resume polling after publishing a corrected image.

## Verification

Run python3 test_releases.py for offline discovery and integrity tests. Add --cascade to the browser command for the alternative family. Run python3 test_site.py https://flasher.brandyapple.com with Playwright Chromium. It checks downloads and parses real DFU ZIPs while replacing the serial picker and hardware write. Automated checks are the release gate. The browser suites use simulated serial devices. They cannot establish on-air behavior.

## LowMesh Pocket-Ranger (experimental)

The Ranger job applies patches/pocket-ranger.patch in its own checkout before the regional defaults. The standard model has no GPS. Internal MCU temperature is separate from the PRO environmental sensor. Only a successful SHT4x serial read enables the LC76G path. Both sensor readings use MeshCore's existing environment telemetry. The serial DFU package must target S140 v6, as in the vendor's v1.19.0-r2 build.

The single and double taps send a nearby or scoped flood advert under the saved location policy. Holding for three seconds toggles buzzer mute. Triple tap toggles GPS only on PRO. A standard Pocket-Ranger owner confirmed the nearby advert, flood advert and buzzer toggle on the btn1 diagnostic build. The regular build uses the same button handling without the startup LED pulse. PRO controls remain untested. No claim of battery life parity, LowMesh BLE tuning or RX duty cycling. Restore vendor firmware via https://lowmesh.com/flasher if needed.

Hardware references include [LowMesh pin definitions](https://github.com/lowmesh-dev/lowmesh-meshtastic/blob/7c7a38762b0e7f3123c44430d8cc05d887c4045f/variants/nrf52840/lowmesh_pocket/variant.h), [board detection](https://github.com/lowmesh-dev/lowmesh-meshtastic/blob/7c7a38762b0e7f3123c44430d8cc05d887c4045f/src/lowmesh/LowMeshDevice.cpp) and [button documentation](https://shop.lowmesh.com/products/pocket-ranger).

## Sources

Board drawings, ESP flashing, serial DFU and bundled ZIP support come from [the upstream flasher](https://github.com/meshcore-dev/flasher.meshcore.io/tree/fdb52197c36391f3ee2f85d06bf75a17d2b67751). See site/lib/LICENSE, site/lib/esp32-LICENSE, site/lib/zip-LICENSE and site/lib/MeshCore-LICENSE. The state mark is from RDUMesh.

Before a non-erasing ESP32 write the flasher compares the installed partition table with the selected merged image. If they differ, back up and use a fresh install. The flasher never changes an update to an erase automatically.

Step 03 depends on the exact board and family. Set finish for each mapping to phone for a pairing companion, manual for a UF2-only target, radio for on-device messaging or radio-phone for verified optional pairing. Supply radioHelp for both radio profiles with tested control and reply instructions. A download cannot confirm installation. Erase, cancellation and failed transfers never advance the step. Repeater verification remains separate.

## Standalone release watch

Each standalone family has a daily UTC release workflow and manual dispatch. MishMesh runs at 10:17, Wadamesh at 10:47, Squatch Mesh at 11:17 and MeshCore Solo at 11:47. The four workflows share candidate checks. PR verification is separate. The watcher queries published GitHub releases, not raw Git tags. It ignores drafts and prereleases except for Squatch M9, where the upstream tools/m9_stable.txt pointer selects the designated release. Wadamesh uses stable releases named beta_N. MishMesh, Solo and Squatch Pager each have their own version patterns.

Each target advances independently. Scheduled and manually dispatched main runs automatically publish complete, verified firmware, patched source, notices and digests. The watcher tracks GitHub releases rather than temporary build artifacts. A failure retries on the next run. PRs use the pinned baseline and never publish.

The image workflow verifies each standalone package before publishing the container. See [standalone delivery and recovery](standalone-release.md). The Pager target retains its historical CI name pager_sx1262. The current image detects SX1262 and LR1121 at startup. Use 915 MHz hardware.

## Link preview

The [SenseCAP MeshTracker X1 product photo](https://files.seeedstudio.com/wiki/SenseCAP/MeshTrackerX1/EasyTakingBazzar.jpg) in the link preview is from [Seeed Studio](https://wiki.seeedstudio.com/meshtracker_x1_intro/).

CI runs `python3 sitemap.py` after metadata assembly. Only canonical pages belong in the sitemap. Device and role query strings share the homepage.

## Bluetooth recovery for repeaters and room servers

Back up identity, contacts, channels and settings. With Cascade 1.19.0.2, **Erase before flashing** on Standard RAK4631 (Unified repeater or standard room server) verifies three packages before erasing. The Flasher sends the v6 erase utility, the [OTAFIX 2.4.25 RAK4631 Auto bootloader-only ZIP](https://github.com/mikecarper/Adafruit_nRF52_Bootloader_OTAFIX/releases/tag/v0.11.0-OTAFIX2.4.25), then the ordinary Full application. Keep the matching S140 6.1.1 installed. The Flasher checks the reported bootloader version before configuring the radio. This path writes the pinned version even if already installed. Use it only on compatible radios. Every RAK4631 repeater flash, including legacy variants and the previous Cascade release, installs the pinned Auto bootloader before Cascade and verifies OTAFIX 2.4.25 before applying rules. Non-erasing updates skip the erase utility. With Keep settings, checking rule replacement applies the eight rules and wildcard permission automatically after flashing. The original settings are available as a download. Credentials, name and other settings stay unchanged. Old bootloaders can stage the ZIP in application flash. Keep power connected until Cascade is reinstalled. For rule changes without a firmware update, use the [RDUMesh portal](https://rdumesh.org/repeaters/#filters). Standalone erase and non-erasing room server updates skip the bootloader ZIP.

The USB chain passed on a Unified repeater already running OTAFIX 2.4.25 with a local serial adapter. The browser tests simulate USB. The factory 0.4.3 transition in this order and physical room server installations remain unverified.

Other reviewed nRF52 targets use Cascade’s paired Full application installer where it fits protected storage. Keep power connected for at least 70 seconds after startup and through any restart. Cascade may skip unknown or incompatible loaders. Verify with `get bootloader.ver` before mounting. See [Cascade’s installer guide](https://mikecarper.github.io/MeshCore/nrf52_embedded_bootloader/).

### Heltec Mesh Node T096 USB recovery

Use Flash and configure. If the radio is already waiting for firmware after an erase, leave Erase before flashing unchecked. The flasher skips the reset when the radio is already in update mode. If the browser loses access, choose Reconnect and select the same radio.

On one physical T096, the site’s DFU and USB transition modules ran through a local serial adapter with Cascade 1.19.0.2 repeater. The 1200-baud reset changed 239a:8029 to 239a:0071. The v6 eraser returned as a new USB session at 239a:0071. The application transfer returned to 239a:8029. A non-erasing update also completed. Native browser permissions and the room-server build were not tested on that device.
