"""Fetch only complete RDUMesh releases. The manifest is the atomic switch."""
import hashlib, json, os, re, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent/'scripts'))
from standalone_sync import collect
from targets import targets

site = Path(__file__).resolve().parent / "site"
base = "https://github.com/RDUMesh/flasher/releases/"
def get(url):
    if os.environ.get("GH_TOKEN") and url.startswith("https://api.github.com/repos/"):
        return subprocess.check_output(["gh", "api", url])
    return subprocess.check_output(["curl", "-fsSL", "--max-time", "60", "--retry", "2", url])


def expected_files(boards, family=None):
    files = set()
    for key, board in boards.items():
        if family and not board.get(family):
            continue
        chip = board["chip"]
        if chip.startswith("ESP32"):
            suffixes = (".bin", "-merged.bin")
        elif chip == "nrf52":
            suffixes = (".uf2", ".zip")
        elif chip == "uf2":
            suffixes = (".uf2",)
        else:
            raise ValueError("Unknown board type: " + chip)
        files.update(key + suffix for suffix in suffixes)
    return files


SPECIALTY = ("mishmesh", "wadamesh", "solo", "squatch")


def install(tag, expected, filename, *, pairing=None):
    raw = get(base + "download/" + tag + "/manifest.json")
    if pairing:
        key, family, approved = pairing
        if hashlib.sha256(raw).hexdigest() != approved:
            raise ValueError("Unapproved release manifest")
    manifest = json.loads(raw)
    version = manifest["version"]
    if version != expected:
        raise ValueError("Unexpected release version")
    boards = json.loads((site / "boards.json").read_text())
    if pairing:
        boards = {key: boards[key]}
        if (manifest.get("board") != key or manifest.get("family") != family
                or manifest.get("target") != boards[key].get(family)
                or manifest.get("qualified") is not True):
            raise ValueError("Wrong hardware or unqualified image")
    else:
        boards = targets(boards, version)
        family = "meshcore" if filename == "manifest.json" else Path(filename).stem
    if not manifest["files"] or set(manifest["files"]) != expected_files(boards, family):
        raise ValueError("Missing or unknown hardware target")
    manifest["folder"] = tag
    raw = json.dumps(manifest, indent=2).encode()
    current = site / filename
    if current.exists():
        prior = json.loads(current.read_bytes())
        if prior == manifest:
            return
        if pairing and prior.get("folder") == tag:
            raise ValueError("A changed build needs a new release tag")
    folder = site / "firmware" / tag
    folder.mkdir(parents=True, exist_ok=True)

    def download(entry):
        name, digest = entry
        dest = folder / name
        if dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest() == digest:
            return
        data = get(base + "download/" + tag + "/" + name)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Download failed verification: " + name)
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as temp:
            temp.write(data)
        path = Path(temp.name)
        path.chmod(0o644)
        path.replace(folder / name)

    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(download, manifest["files"].items()))
    stage = current.with_suffix(".next")
    stage.write_bytes(raw)
    stage.replace(current)
    print("Published", version)


def sync_pairing(key, family, approval, available):
    # The reviewed catalog pins an immutable release and its exact manifest.
    tag = approval["tag"]
    if not re.fullmatch(r"[a-z0-9_]+", key) or family not in SPECIALTY:
        raise ValueError("Invalid specialty mapping")
    if not re.fullmatch(r"rdu[0-9]+-" + family + r"-v[0-9]+(?:[.][0-9]+)*-" + key, tag):
        raise ValueError("Invalid specialty release tag")
    if tag not in available:
        raise ValueError("Approved release not available: " + tag)
    install(tag, tag.split("-", 1)[1], family + "-" + key + ".json",
            pairing=(key, family, approval["sha256"]))


def releases_list():
    url = "https://api.github.com/repos/RDUMesh/flasher/releases?per_page=100"
    releases = []
    page = 1
    while True:
        batch = json.loads(get(url + "&page=" + str(page)))
        releases.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return releases


def sync(releases=None):
    if releases is None:
        releases = releases_list()
    errors = collect(site, releases, get, base)
    for filename, prefix, pattern in [
        ("manifest.json", "rdu8-", r"companion-v(\d+\.\d+\.\d+)"),
        ("cascade.json", "rdu3-", r"cascade-v(\d+\.\d+\.\d+\.\d+)-halo-keymind-cascade-dev-[a-f0-9]{8,40}"),
    ]:
        candidates = {}
        for item in releases:
            tag = item["tag_name"]
            match = re.fullmatch(prefix + pattern, tag)
            if match and not item["draft"] and not item["prerelease"]:
                candidates[tuple(map(int, match[1].split(".")))] = tag
        if candidates:
            tag = candidates[max(candidates)]
            try:
                install(tag, tag[len(prefix):], filename)
            except Exception as error:
                errors.append(str(error))
    available = {r["tag_name"] for r in releases if not r["draft"] and not r["prerelease"]}
    for key, board in json.loads((site / "boards.json").read_text()).items():
        for family, approval in board.get("approved", {}).items():
            try:
                sync_pairing(key, family, approval, available)
            except Exception as error:
                errors.append(f"{key}/{family}: {error}")
    if errors:
        raise RuntimeError(errors)


if __name__ == "__main__":
    sync()
