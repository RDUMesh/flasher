#!/usr/bin/env bash
# Run from the production Compose directory. No GitHub or SSH credentials required.
set -euo pipefail
cd "$(dirname "$0")"
exec 9>.update.lock
flock -n 9 || exit 0
image=ghcr.io/rdumesh/flasher
current=$(docker inspect "$(docker compose ps -q flasher)" --format '{{.Image}}')
if [[ "${1:-}" != --check-local ]]; then
    docker pull -q "$image:latest" >/dev/null
fi
next=$(docker image inspect "$image:latest" --format '{{.Id}}')
if [[ "${1:-}" == --check-local ]]; then
    [[ "$current" == "$next" ]] || exit 1
elif [[ "$current" == "$next" && "${1:-}" != --verify ]]; then exit 0; fi

check() {
    python3 - "$1" <<'PY'
import hashlib, json, sys
from urllib.request import urlopen
def fetch(path):
    with urlopen(sys.argv[1]+'/'+path, timeout=10) as r:
        return r.read()
page = fetch('')
if b'rdumesh.org/' not in page or b'app.js' not in page:
    raise ValueError('Unexpected flasher page')
print('index', hashlib.sha256(page).hexdigest())
for name in ['style.css','app.js','boards.json','manifest.json','cascade.json','standalone.json','repeater.json']:
    data = fetch(name)
    if not data or (name.endswith('.json') and not json.loads(data)):
        raise ValueError(name)
    print(name, hashlib.sha256(data).hexdigest())
PY
}

run() { docker compose up -d --no-deps --pull never flasher; }
probe() {
    local result
    for delay in 1 2 3 5 8; do
        sleep "$delay"
        if result=$(check "$1" 2>/dev/null); then
            printf '%s\n' "$result"
            return 0
        fi
    done
    return 1
}
base=https://flasher.rdumesh.org
candidate=rdumesh-flasher-preflight
restore=1
finish() {
    rc=$?
    trap - EXIT
    if [[ -n "${probe_id:-}" ]]; then docker stop -t 3 "$probe_id" >/dev/null 2>&1 || true; fi
    if ((restore)); then
        echo "Rejected $next. Restoring $current" >&2
        docker image tag "$current" "$image:latest"
        if [[ $(docker compose ps -q flasher | xargs -r docker inspect --format '{{.Image}}') != "$current" ]]; then
            run
        fi
        probe "$base" >/dev/null || echo 'Rollback health check failed' >&2
        exit 1
    fi
    exit "$rc"
}
trap finish EXIT
probe_id=$(docker compose run --rm -d --no-deps --pull never --name "$candidate" -p 127.0.0.1::80 flasher)
port=$(docker port "$candidate" 80/tcp)
expected=$(probe "http://$port")
if [[ "$current" != "$next" ]]; then
    last=$(docker image inspect "$image:rollback" --format '{{.Id}}' 2>/dev/null || true)
    docker image tag "$current" "$image:rollback"
    run
fi
[[ "$(probe "$base")" == "$expected" ]]
[[ $(docker inspect "$(docker compose ps -q flasher)" --format '{{.Image}}') == "$next" ]]
restore=0
echo "Verified $next on $base"
if [[ -n "${last:-}" && "$last" != "$current" && "$last" != "$next" ]]; then
    docker image rm "$last" >/dev/null || true
fi
