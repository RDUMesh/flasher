"""Build from a clean checkout. Carry forward one production revision per target."""
import hashlib
import json
from pathlib import Path
import shutil

import sync
import sync_repeaters
from standalone_sync import collect, parse, TARGETS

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


def bootstrap():
    # Last regional revisions before the first container deployment.
    seed.mkdir()
    shutil.copy(site / "boards.json", seed)
    sync.site = seed
    try:
        for name, tag in [("manifest", "rdu7-companion-v1.19.0"),
                          ("cascade", "rdu2-cascade-v1.19.0.2-halo-keymind-cascade-dev-86ece2b4")]:
            sync.install(tag, tag.split("-", 1)[1], name + ".json")
        releases = read(site / "standalone.json")
        previous = []
        batch = json.loads(sync.get("https://api.github.com/repos/RDUMesh/flasher/releases?per_page=100"))
        for entry in releases.values():
            tag = entry["release"]["publishedTag"]
            key = parse(tag)[0]
            # Prior production generation is identified by its build recipe.
            for item in batch:
                if item["tag_name"].startswith("rdu-auto-checked-f2a53f2fcbac6d8d-" + key + "-"):
                    previous.append(item)
        errors = collect(seed, previous, sync.get, sync.base)
        if errors or len(read(seed / "standalone.json")) != len(releases):
            raise RuntimeError(errors or "Missing previous standalone releases")
    finally:
        sync.site = site


def prior(current, old):
    if not old:
        return None
    if old["folder"] == current["folder"]:
        if old["files"] != current["files"]:
            raise ValueError("Release changed in place")
        return old.get("previous")
    return {k: v for k, v in old.items() if k != "previous"}


def build():
    sync.sync()
    sync_repeaters.sync()
    if len(read(site / "standalone.json")) != len(TARGETS):
        raise ValueError("Incomplete standalone catalog")
    if not seed.exists():
        bootstrap()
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
