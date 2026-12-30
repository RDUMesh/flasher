"""Build from a clean checkout. Carry forward one production revision per target."""
import hashlib
import json
from pathlib import Path
import shutil

import sync
import sync_repeaters
from standalone_sync import TARGETS

site = sync.site
seed = site.parent / "seed"


def read(path):
    return json.loads(path.read_bytes())


def catalog(root):
    for name in ("manifest", "cascade", "repeater"):
        if (root / (name + ".json")).exists():
            yield name, read(root / (name + ".json"))
    for board, entry in read(root / "standalone.json").items():
        yield board, entry["release"]


def prior(current, old):
    if not old:
        return None
    if old["folder"] == current["folder"]:
        if old["files"] != current["files"]:
            raise ValueError("Release changed in place")
        return old.get("previous")
    return {k: v for k, v in old.items() if k != "previous"}


def build():
    if not seed.is_dir():
        raise RuntimeError("Restore the last published container before building")
    sync.sync()
    sync_repeaters.sync()
    if len(read(site / "standalone.json")) != len(TARGETS):
        raise ValueError("Incomplete standalone catalog")
    previous = dict(catalog(seed))
    standalone = read(site / "standalone.json")
    keep = set()
    for key, current in catalog(site):
        older = prior(current, previous.get(key))
        keep.add(current["folder"])
        if older:
            folder = older["folder"]
            if Path(folder).name != folder or folder in ("", ".", "..") or folder in keep:
                raise ValueError(folder)
            keep.add(folder)
            dest = site / "firmware" / folder
            shutil.copytree(seed / "firmware" / folder, dest)
            for file, digest in older["files"].items():
                if hashlib.sha256((dest / file).read_bytes()).hexdigest() != digest:
                    raise ValueError(file)
            current["previous"] = older
        if key in standalone:
            standalone[key]["release"] = current
        else:
            (site / (key + ".json")).write_text(json.dumps(current))
    (site / "standalone.json").write_text(json.dumps(standalone))
    if not {"manifest", "cascade", "repeater"} <= dict(catalog(site)).keys():
        raise ValueError("Missing release")
    if keep != {p.name for p in (site / "firmware").iterdir()}:
        raise ValueError("Unexpected firmware directories")


if __name__ == "__main__":
    build()
