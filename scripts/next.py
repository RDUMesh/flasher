"""Process outstanding stable Companion releases in order, starting with our baseline."""
import json, re

def versions(path, prefix):
    for item in json.load(open(path)):
        match = re.fullmatch(prefix + r"companion-v(\d+)\.(\d+)\.(\d+)", item["tag_name"])
        if match and not item["draft"] and not item["prerelease"]:
            yield tuple(map(int, match.groups()))

done = max(versions("ours.json", "rdu7-"), default=(1, 18, 99999))
pending = sorted(v for v in versions("releases.json", "") if v > done)
if pending:
    print("companion-v" + ".".join(map(str, pending[0])))
