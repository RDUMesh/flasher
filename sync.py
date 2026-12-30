"""Fetch only complete RDUMesh releases. The manifest is the atomic switch."""
import hashlib, json, re, subprocess, tempfile
from pathlib import Path

site = Path(__file__).resolve().parent / "site"
base = "https://github.com/RDUMesh/flasher/releases/"
def get(url):
    return subprocess.check_output(["curl", "-fsSL", "--max-time", "60", "--retry", "2", url])


def install(tag, expected, filename):
    raw = get(base + "download/" + tag + "/manifest.json")
    manifest = json.loads(raw)
    version = manifest["version"]
    if version != expected:
        raise ValueError("Unexpected release version")
    # rdu5 shipped the same upstream version. Never overwrite its files.
    manifest["folder"] = tag
    raw = json.dumps(manifest, indent=2).encode()
    current = site / filename
    if current.exists():
        prior = json.loads(current.read_bytes())
        if prior == manifest:
            return
        # Do not displace a qualified test build with the same upstream release.
        if prior.get("folder", "").startswith("rdu6-") and prior["version"] == version:
            return
    boards = json.loads((site / "boards.json").read_text())
    if set(manifest["files"]) != {b + ext for b in boards for ext in ((".bin", "-merged.bin") if b=="heltec_v4" else (".zip", ".uf2"))}:
        raise ValueError("Missing or unknown hardware target")
    folder = site / "firmware" / tag
    folder.mkdir(parents=True, exist_ok=True)
    for name, digest in manifest["files"].items():
        data = get(base + "download/" + tag + "/" + name)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Download failed verification: " + name)
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as temp:
            temp.write(data)
        path = Path(temp.name)
        path.chmod(0o644)
        path.replace(folder / name)
    stage = current.with_suffix(".next")
    stage.write_bytes(raw)
    stage.replace(current)
    print("Published", version)


def sync():
    releases = json.loads(get("https://api.github.com/repos/RDUMesh/flasher/releases?per_page=100"))
    errors = []
    for filename, prefix, pattern in [
        ("manifest.json", "rdu5-", r"companion-v(\d+\.\d+\.\d+)"),
        ("cascade.json", "rdu1-", r"cascade-v(\d+\.\d+\.\d+\.\d+)-halo-keymind-cascade-dev-[a-f0-9]{8,40}"),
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
