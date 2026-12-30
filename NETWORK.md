# Catalog boundaries

Regional maintainers own intended profiles and geography. The approved baseline at 85e52e1 has 16 county-seat pairs and boards.json SHA-256 64e22c08654d8fedd6b3aeb4ed55ade683ca3a6e904e398c914771b5e4dff04e. The digest records migration history, not a ban on new boards.

The flasher owns exact board IDs, hardware variants, finish profiles, role and release checks. Use test_picker.py and test_downgrade.py for independent fixtures. Firmware maintainers own device qualification. Current and previous assets must pass existing validation before appearing as choices. Never infer successful installation or radio settings from an available download.

Run `python3 sync_catalog.py --verify-source` before publishing. Run with --update for a manual refresh. Review the release projection, then run test_evidence before accepting any defaults. Assembly runs site_metadata.py to generate the network module before testing repeater behavior. The shared selector in site/catalog.js is used in the browser and by export_catalog.mjs. Only assets verified in the image are listed. Each hardware record is identified by role and exact target ID. Match release rows with those two fields, and match evidence by target and build folder. Marker checks cannot establish installed or saved state.
