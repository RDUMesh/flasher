# Standalone delivery and recovery

The daily release workflows and manual dispatch use the same path on main. Discovery selects the newest missing version in the upstream pair per hardware target and pins its commit. M9 follows its upstream stable pointer. PR builds cannot publish. The compiler job has read access only. The independent publishing job checks the expected target, commit, package structure, source files and digests before creating each GitHub release. The release tag contains the recipe, target, upstream tag and SHA-256 of report.json. Expiring Actions artifacts do not affect distribution.

The container workflow validates each package and its report before publishing. A failed build leaves the existing deployment intact. See [container deployment](README.md#container-deployment).

## Verification

Run these from the checkout, using the current origin for SITE.

```sh
python3 -m unittest test_candidates test_releases test_sync_pairing
python3 test_picker.py
python3 test_downgrade.py "$SITE"
python3 test_site.py "$SITE" --standalone --previous
python3 test_site.py "$SITE" --standalone
python3 test_site.py "$SITE"
python3 test_site.py "$SITE" --cascade
python3 test_repeater.py "$SITE"
```

The browser tests simulate USB. For a delivery audit, compare each standalone.json release's publishedTag with the matching GitHub release, check report.json and compare every served file digest.
