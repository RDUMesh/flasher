"""Exercise release discovery and the atomic switch without flashing hardware."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import sync

TAG = "v1.19.0.2-halo-keymind-cascade-dev-86ece2b4"


def release(tag):
    return dict(tag_name=tag, draft=False, prerelease=False)


class Releases(unittest.TestCase):
    def test_latest_stable(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            releases = [release(TAG), release(TAG.replace(".2-", ".10-")),
                        dict(release(TAG.replace(".2-", ".11-")), prerelease=True),
                        release("companion-v1.19.0")]
            (root / "releases.json").write_text(json.dumps(releases))
            script = Path("scripts/cascade_next.py").resolve()
            for ours, expected in [([], releases[1]["tag_name"]),
                                   ([release("rdu1-cascade-" + releases[1]["tag_name"])], "")]:
                (root / "ours.json").write_text(json.dumps(ours))
                result = subprocess.check_output([sys.executable, script], cwd=root, text=True)
                self.assertEqual(result.strip(), expected)

    def test_failed_family_keeps_prior_manifest(self):
        def get(url):
            if "api.github.com" in url:
                return json.dumps([release("rdu6-companion-v1.19.0"), release("rdu1-cascade-" + TAG)])
            if url.endswith("manifest.json"):
                version = url.split("/")[-2].split("-", 1)[1]
                return json.dumps(dict(version=version, files=files)).encode()
            return b"corrupt" if "cascade" in url and url.endswith(".zip") else b"valid"

        files = {"pocket_ranger." + ext: hashlib.sha256(b"valid").hexdigest()
                 for ext in ("zip", "uf2")}
        with tempfile.TemporaryDirectory() as folder, patch.object(sync, "site", Path(folder)), patch.object(sync, "get", get):
            (sync.site / "boards.json").write_text('{"pocket_ranger":[]}')
            (sync.site / "cascade.json").write_text("previous")
            with self.assertRaisesRegex(RuntimeError, "verification"):
                sync.sync()
            self.assertEqual((sync.site / "cascade.json").read_text(), "previous")
            self.assertEqual(json.loads((sync.site / "manifest.json").read_text())["version"], "companion-v1.19.0")


if __name__ == "__main__":
    unittest.main()
