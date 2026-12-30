import json
import re
from pathlib import Path

tags = {}
for item in json.loads(Path("releases.json").read_text()):
    tag = item["tag_name"]
    match = re.fullmatch(r"v(\d+\.\d+\.\d+\.\d+)-halo-keymind-cascade-dev-[a-f0-9]{8,40}", tag)
    if match and not item["draft"] and not item["prerelease"]:
        tags[tuple(map(int, match[1].split(".")))] = tag
if not tags:
    raise ValueError("No stable Cascade release found")
latest = tags[max(tags)]
if not any(r["tag_name"] == "rdu1-cascade-" + latest and not r["draft"]
           for r in json.loads(Path("ours.json").read_text())):
    print(latest)
