# Catalog boundaries

Regional maintainers own intended profiles and geography. The approved baseline at 85e52e1 has 16 county-seat pairs and boards.json SHA-256 64e22c08654d8fedd6b3aeb4ed55ade683ca3a6e904e398c914771b5e4dff04e. The digest records migration history, not a ban on new boards.

The flasher owns exact board IDs, hardware variants, finish profiles, role and release checks. Use test_picker.py and test_downgrade.py for independent fixtures. Firmware maintainers own device qualification. Current and previous assets must pass existing validation before appearing as choices. Never infer successful installation or radio settings from an available download.

Run `python3 sync_catalog.py --verify-source` before publishing. Run with --update for a manual refresh. Review the release projection, then run test_evidence before accepting any defaults. Assembly runs site_metadata.py to generate the network module before testing repeater behavior. The shared selector in site/catalog.js is used in the browser and by export_catalog.mjs. Only assets verified in the image are listed. Each hardware record is identified by role and exact target ID. Match release rows with those two fields, and match evidence by target and build folder. Marker checks cannot establish installed or saved state.

Set PUBLIC_WEBMCP to false in image.yml and republish to disable browser tools. Role-specific discovery runs after the picker is ready. The selection tool requires an exact target, family and build folder and checks the live site revision before calling the normal selection UI. It never changes roles, persists family preferences, approves a model, enters credentials, downloads firmware or performs device operations. Use Playwright 1.61.0 Chromium and python3 test_tools.py https://flasher.rdumesh.org --sample for live verification. The test stubs out all device APIs and fails on download or device access.
### Agent discovery

Edit the descriptors alongside the handlers. Describe each tool’s effect and provide an example. Keep the browser adapter and guide on the same input schema. The build writes agents/, llms.txt and an experimental RDUMesh alias at /.well-known/webmcp. Use PUBLIC_WEBMCP_ALIAS=false to retire only the alias. PUBLIC_WEBMCP=false removes active tools from discovery. Use the same environment for the complete build.

Run node test-discovery.mjs and use check_discovery.py against the candidate nginx URL with jsonschema installed. The native browser test compares name, description and full input schema per context. Review independent effect assertions when adding actions. Coordinate discovery.schema.json changes across both sites and the network-data monitor.

### WebMCP compatibility

Use the same browser adapter on both sites. Update and compare src/webmcp.js and site/webmcp.js together. Inspect document.documentElement.dataset for webmcpApi, webmcpState and webmcp (fulfilled count). The count is diagnostic. Verify the native inventory separately. Check node test-adapter.mjs and run the Playwright 149 and Chrome 159 lanes. Use CHROME159 pointing to Chrome 159.0.8154.113 with python3 -B test_chrome159.py and the public origin for read-only checks. Only loopback fixtures exercise selection. The browser trial flag does not imply default support or autonomous agent use.

## Community repeater setup

The network-data release pins profiles.repeater.forwarding and expected compact USB replies. Compare site/forwarding.js and catalog/network.json with the portal's src/forwarding.js and catalog/network.json. Run node test-forwarding.mjs on each side. The full Cascade repeater 86ece2b4 needs eight readable generalized slots. A previous build can retain local filters. Stock companion and room-server setup never apply these commands.

For replacement, save a full backup before flashing. The downloaded post-boot snapshot covers settings and rules only. Confirm the actual changes. Each numbered write persists before the next one. Read again after interruption and restore needed compact commands from the snapshot. The independent gate report and eight-slot check cannot demonstrate retransmission. See https://rdumesh.org/repeaters/#filters for MeshMapper observer checks.
