"""Fetch only complete RDUMesh releases. The manifest is the atomic switch."""
import hashlib, json, re, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

site = Path(__file__).resolve().parent / "site"
base = "https://github.com/RDUMesh/flasher/releases/"
def get(url):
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


def install(tag, expected, filename):
    raw = get(base + "download/" + tag + "/manifest.json")
    manifest = json.loads(raw)
    version = manifest["version"]
    if version != expected:
        raise ValueError("Unexpected release version")
    boards = json.loads((site / "boards.json").read_text())
    family = "meshcore" if filename == "manifest.json" else Path(filename).stem
    if not manifest["files"] or set(manifest["files"]) != expected_files(boards, family):
        raise ValueError("Missing or unknown hardware target")
    manifest["folder"] = tag
    raw = json.dumps(manifest, indent=2).encode()
    current = site / filename
    if current.exists() and json.loads(current.read_bytes()) == manifest:
        return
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


def sync():
    releases = json.loads(get("https://api.github.com/repos/RDUMesh/flasher/releases?per_page=100"))
    errors = []
    for filename, prefix, pattern in [
        ("manifest.json", "rdu7-", r"companion-v(\d+\.\d+\.\d+)"),
        ("cascade.json", "rdu2-", r"cascade-v(\d+\.\d+\.\d+\.\d+)-halo-keymind-cascade-dev-[a-f0-9]{8,40}"),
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
    if errors:
        raise RuntimeError(errors)


if __name__ == "__main__":
    sync()
