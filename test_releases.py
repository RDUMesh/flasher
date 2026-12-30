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
from scripts.audit_catalog import preferences


class Catalog(unittest.TestCase):
    def test_preferences(self):
        boards = json.loads(Path('site/boards.json').read_text())
        self.assertEqual(preferences(boards), [])
        for invalid in [None, 'unknown', 'cascade']:
            self.assertTrue(preferences({'id': {'preferred':invalid, 'reason':'test'}}))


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
            script = Path("scripts/next.py").resolve()
            for ours, expected in [([], releases[1]["tag_name"]), ([release("rdu3-cascade-" + TAG)], releases[1]["tag_name"]),
                                   ([release("rdu3-cascade-" + releases[1]["tag_name"])], TAG), ([release("rdu3-cascade-" + x["tag_name"]) for x in releases[:2]], "")]:
                (root / "ours.json").write_text(json.dumps(ours))
                result = subprocess.check_output([sys.executable, script, 'cascade'], cwd=root, text=True)
                self.assertEqual(result.strip(), expected)

    def test_portable_files(self):
        boards = {"pico":{"chip":"uf2"}, "techo":{"chip":"nrf52"}, "v2":{"chip":"ESP32"}}
        self.assertEqual(sync.expected_files(boards),
                         {"pico.uf2","techo.zip","techo.uf2","v2.bin","v2-merged.bin"})

    def test_inventory(self):
        boards = json.loads(Path("site/boards.json").read_text())
        erasers = json.loads(Path("site/erasers.json").read_text())
        for key, board in boards.items():
            with self.subTest(key=key):
                self.assertRegex(key, r"^[a-z0-9_]+$")
                self.assertTrue((Path("site/img") / board["image"]).is_file())
                self.assertIn("companion", board["meshcore"])
                self.assertIn("companion", board["cascade"])
                if board["chip"] == "nrf52":
                    self.assertIn(board["erase"], erasers)

    def test_sparse_targets(self):
        boards = {"a":{"chip":"nrf52","mishmesh":"l1"}, "b":{"chip":"uf2","meshcore":"pico"}}
        self.assertEqual(sync.expected_files(boards, "mishmesh"), {"a.zip", "a.uf2"})
        self.assertEqual(sync.expected_files(boards, "meshcore"), {"b.uf2"})
        current = json.loads(Path("site/boards.json").read_text())
        for family in ("meshcore","cascade"):
            self.assertEqual(len(sync.expected_files(current, family)), 108)

    def test_failed_family_keeps_prior_manifest(self):
        def get(url):
            if "api.github.com" in url:
                return json.dumps([release("rdu8-companion-v1.19.0"), release("rdu3-cascade-" + TAG)])
            if url.endswith("manifest.json"):
                version = url.split("/")[-2].split("-", 1)[1]
                return json.dumps(dict(version=version, files=files)).encode()
            return b"corrupt" if "cascade" in url and url.endswith(".zip") else b"valid"

        files = {"pocket_ranger." + ext: hashlib.sha256(b"valid").hexdigest()
                 for ext in ("zip", "uf2")}
        with tempfile.TemporaryDirectory() as folder, patch.object(sync, "site", Path(folder)), patch.object(sync, "get", get):
            (sync.site / "boards.json").write_text('{"pocket_ranger":{"chip":"nrf52","meshcore":"a","cascade":"b"}}')
            (sync.site / "cascade.json").write_text("{}")
            with self.assertRaisesRegex(RuntimeError, "verification"):
                sync.sync()
            self.assertEqual((sync.site / "cascade.json").read_text(), "{}")
            self.assertEqual(json.loads((sync.site / "manifest.json").read_text())["version"], "companion-v1.19.0")


if __name__ == "__main__":
    unittest.main()
