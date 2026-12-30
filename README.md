# RDUMesh companion flasher

[flasher.brandyapple.com](https://flasher.brandyapple.com) distributes regional MeshCore and KeyMind Cascade companion firmware. Choose a device first. The recommended build is selected initially. A manual choice persists for that device in the tab. If it disappears, choose again. Each additional family appears only for boards with complete packages. The [inventory](inventory.md) covers 49 portable upstream entries plus the LowMesh Pocket-Ranger, with 55 distinct build choices. The catalog in `site/boards.json` drives both release matrices, packaging, download verification, hardware-specific erasure and the browser. Use only hardware supporting 910.525 MHz. The V4 Cascade target is V4.2/V4.3 with FEM. The Pico W and Pico 2 W use manual UF2 copies. Pairing instructions appear only after a successful browser firmware transfer.

## Adding a companion

Give each exact hardware combination its own key in site/boards.json. Include only qualified family mappings, one preferred family ID and a reason. Omit unsupported targets entirely. Add the family description and manifest metadata in site/app.js and extend scripts/audit_catalog.py when qualifying a new family. Run python3 test_picker.py for simulated package loss, fallback and keyboard tests. Release matrices and sync require complete packages only for the mapped targets in each family.

## Defaults and updates

At startup both builds apply 910.525 MHz, 62.5 kHz, SF7, CR 4/5, us-nc and two-byte path hashes. scripts/regional.py changes the upstream build flags and gives the existing path_hash_mode initializer a build-time value of 1. It stops if the expected upstream source changes. Revisit the patch when [MeshCore #4261](https://github.com/meshcore-dev/MeshCore/issues/4261) lands. The package has no shared identity, custom PIN, or phone configuration. Public, #test and #rdumesh are available on a fresh installation. Existing channels and unrelated preferences are left to each firmware’s storage loader. The regional fields are reapplied on each boot. Back up before changing families because cross-family storage compatibility is unverified. The Nordic path uses upstream erase utilities for optional clean starts. Run python3 fetch_erasers.py before deployment. The ESP32 path erases only when explicitly installing the merged image.

## Releases

GitHub Actions checks MeshCore at 09:17 UTC and KeyMind Cascade at 09:47 UTC. Each run builds the next outstanding stable release in numeric order. Drafts and prereleases are excluded. Cascade includes dev in the stable tag name. Use workflow dispatch to catch up sooner. Only main can publish. Failed validation leaves the previous release available. For a new regional rebuild of an existing tag, revise the corresponding namespace in scripts/next.py, its workflow and sync.py together, and update the release tests.

Every target runs in an isolated job pinned to the upstream commit. The verification job requires 108 files per family for this catalog. It checks chip headers, bootloader and partition offsets, UF2 family, application-only DFU and SoftDevice compatibility, scope and public channel data. The manifest records the upstream SHA and file digests. The publish job receives only the verified files. Checksums verify transfer integrity. They do not authenticate a publisher.

Cascade uses Full Companion where available and standard companion targets for the L1 EINK and Pico variants. scripts/cascade.py sets the radio parameters independently of Cascadia preset lookup, keeps continuous reception as the default and verifies the upstream CLI compression transforms before applying regional changes. Changes to those sources may require review.

The isolated LowMesh build applies patches/cascade-ranger.patch to the Cascade RAK4631 Full target. It uses Cascade’s companion button wake mechanism and the Ranger pin map and PRO detection. The separate RAK4631 job runs without that patch. Ranger hardware observations below apply to MeshCore only.

On saru deploy site/, compose.yaml and sync.py to ~/docker-compose/rdumesh-flasher. Run docker compose up -d. The host runs python3 sync.py under flock to collect published RDUMesh assets. It needs only public HTTPS access. The manifest switches after all downloads verify. Historical files remain in versioned folders. For rollback pause the sync job, verify the prior release files against their manifest and atomically replace site/manifest.json or site/cascade.json with its saved site manifest including the versioned folder. Frontend changes are deployed separately.

## Verification

Run python3 test_releases.py for offline discovery and integrity tests. Add --cascade to the browser command for the alternative family. Run python3 test_site.py https://flasher.brandyapple.com with Playwright Chromium. It checks downloads and parses real DFU ZIPs while replacing the serial picker and hardware write. For physical qualification use a spare device of each exact model. Back up first. Confirm boot, phone pairing, the four radio parameters, scope, and path hash after a fresh installation and again after an update with non-default preferences. Confirm a local #test exchange.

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

Each target builds its next eligible version from the pinned baseline forward. Successful jobs retain install images, a patched source archive, the regional diff, license notices and report.json with their digests for 90 days. A failed target retries on the next run. Other targets advance independently. Changing the build recipe or losing retained records can trigger a rebuild. PRs use the pinned baseline and do not advance main. Run python3 test_candidates.py to check discovery and python3 scripts/watch_candidates.py to print the offline matrix.

The test site consumes a separate standalone.json catalog. It does not change the production approval or sync paths. Download each verified workflow bundle to its own subdirectory, run python3 scripts/stage_standalone.py BUNDLES DESTINATION and deploy the resulting immutable firmware directories before atomically replacing standalone.json. Retain the prior catalog for rollback. Run python3 test_site.py https://flasher.brandyapple.com --standalone to verify every package with simulated USB. The Pager target retains its historical CI name pager_sx1262. Its shared image detects both SX1262 and LR1121 modules at startup. Use 915 MHz hardware. See inventory.md for scope and evidence gaps.
