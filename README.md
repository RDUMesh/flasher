# RDUMesh companion flasher

[flasher.brandyapple.com](https://flasher.brandyapple.com) distributes unofficial MeshCore Bluetooth companion firmware. USB is the installation transport. The six exact PlatformIO targets are defined in site/boards.json. There are no repeater, room server or USB companion builds.

## Defaults and updates

Fresh installations use 910.525 MHz, 62.5 kHz, SF7, CR 4/5, us-nc and two-byte path hashes. scripts/regional.py changes the upstream build flags and gives the existing path_hash_mode initializer a build-time value of 1. It stops if the expected upstream source changes. Revisit the patch when [MeshCore #4261](https://github.com/meshcore-dev/MeshCore/issues/4261) lands. The package has no shared identity, custom PIN, or phone configuration. Public, #test and #rdumesh are available on a fresh installation. Existing saved preferences take precedence. The Nordic path uses upstream erase utilities for optional clean starts. Run python3 fetch_erasers.py before deployment. The ESP32-S3 path erases only when explicitly installing the merged image.

## Releases

GitHub Actions checks published stable companion-vX.Y.Z releases daily at 09:17 UTC from v1.19.0 onward. Run Companion releases manually to check sooner. It builds the next unprocessed release by upstream commit using six isolated jobs. Publication requires all five Nordic application ZIPs and UF2s, plus the ESP32-S3 application and merged images. The release manifest records the upstream SHA and file digests. Checksums protect against download corruption, not a compromised publisher.

On saru deploy site/, compose.yaml and sync.py to ~/docker-compose/rdumesh-flasher. Run docker compose up -d. The host runs python3 sync.py under flock to collect published RDUMesh assets. It needs only public HTTPS access. The manifest switches after all downloads verify. Historical files remain in versioned folders. For rollback pause the sync job, verify the prior release files against their manifest and atomically replace site/manifest.json with that manifest. Frontend changes are deployed separately.

## Verification

Run python3 test_site.py https://flasher.brandyapple.com with Playwright Chromium. It checks downloads and parses real DFU ZIPs while replacing the serial picker and hardware write. For physical qualification use a spare device of each exact model. Back up first. Confirm boot, phone pairing, the four radio parameters, scope, and path hash after a fresh installation and again after an update with non-default preferences. Confirm a local #test exchange.

## Sources

Board drawings, ESP flashing, serial DFU and bundled ZIP support come from [the upstream flasher](https://github.com/meshcore-dev/flasher.meshcore.io/tree/fdb52197c36391f3ee2f85d06bf75a17d2b67751). See site/lib/LICENSE, site/lib/esp32-LICENSE, site/lib/zip-LICENSE and site/lib/MeshCore-LICENSE. The state mark is from RDUMesh.
