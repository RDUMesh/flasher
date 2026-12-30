# Standalone delivery and recovery

The daily release workflows and manual dispatch use the same path on main. Discovery selects the next stable version per hardware target and pins its commit. M9 follows its upstream stable pointer. PR builds cannot publish. The compiler job has read access only. The independent publishing job checks the expected target, commit, package structure, source files and digests before creating each GitHub release. The release tag contains the recipe, target, upstream tag and SHA-256 of report.json. Expiring Actions artifacts do not affect distribution.

Saru runs python3 sync.py under .sync.lock at minutes 07, 22, 37 and 52 UTC. Use the existing directory ~/docker-compose/rdumesh-flasher. Install sync.py and scripts/{candidates,package,stage_standalone,standalone_sync,watch_candidates}.py together. Keep the site directory writable by the sync user. No GitHub credentials, SSH keys in Actions, physical tests or manual staging are required. The browser reads the catalog relative to its current origin.

Each sync verifies the report digest and board mapping, downloads only the expected files and repeats package validation. The manifest switches only after complete files exist in a versioned directory. Failed targets retain the previously served image. The next scheduled run retries them. Build failures retry because discovery advances on published releases. An unchanged release requires no firmware downloads.

## Verification

Run these from the checkout, using the current origin for SITE.

```sh
python3 -m unittest test_candidates test_releases test_sync_pairing
python3 test_picker.py
python3 test_site.py "$SITE" --standalone
python3 test_site.py "$SITE"
python3 test_site.py "$SITE" --cascade
python3 test_repeater.py "$SITE"
```

The browser tests simulate USB. For a delivery audit, compare each standalone.json release's publishedTag with the matching GitHub release, check report.json and compare every served file digest. The 15-minute sync interval starts after publication. Firmware CI does not deploy unrelated frontend changes.

## Recovery

On saru from the deployment directory, hold the same lock in an operator shell during recovery. Save standalone.json before replacing it. Retain the prior immutable folders. Choose a known good backup and verify its file hashes before restoring it.

```sh
exec 9>.sync.lock
flock 9
cp site/standalone.json "standalone-$(date -u +%Y%m%dT%H%M%SZ).json"
cp "$KNOWN_GOOD" site/standalone.next
mv site/standalone.next site/standalone.json
```

Keep the lock until the failed release is withdrawn or superseded and discovery can no longer select it. For a longer incident pause the sync cron entry and restore it after recovery. Release the lock with `flock -u 9`. Verify the restored picker and downloads. This does not change firmware already on radios.
