#!/usr/bin/env bash
# Freeze website/content/latest for a release tag.
# Usage: scripts/freeze-docs.sh vX.Y.Z
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [[ $# -ne 1 || ! "$1" =~ ^v[0-9]+(\.[0-9]+)*$ ]]; then
  echo "usage: $0 vX.Y.Z" >&2
  exit 2
fi
TAG="$1"
SRC="website/content/latest"
DST="website/content/$TAG"
VERSIONS="website/data/versions.json"

[[ -d "$SRC" ]] || { echo "missing $SRC" >&2; exit 1; }
[[ -f "$VERSIONS" ]] || { echo "missing $VERSIONS" >&2; exit 1; }
[[ ! -e "$DST" ]] || { echo "refusing to overwrite existing freeze: $DST" >&2; exit 1; }

# The registry is replaced only after the copy succeeded; a failure leaves
# neither a new entry nor a new snapshot.
# Staged next to the registry so the final rename is atomic. While the staged
# file exists the release is not published, whatever interrupted the script.
STAGED="$(mktemp "$VERSIONS.XXXXXX")"
PARTIAL="$DST.partial"
cleanup() {
  if [[ -e "$STAGED" ]]; then
    rm -rf "$STAGED" "$PARTIAL" "$DST"
  fi
}
trap cleanup EXIT
python3 - "$VERSIONS" "$TAG" "$(date -u +%F)" "$STAGED" <<'PY'
import json
import sys
from pathlib import Path

path, tag, today = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
data = json.loads(path.read_text(encoding="utf-8"))
versions = data["versions"]
if any(v["id"] == tag for v in versions):
    raise SystemExit(f"versions.json already has entry {tag}")


def key(semver):
    return tuple(int(part) for part in semver.split("."))


if any(v["channel"] == "release" and key(v["semver"]) > key(tag[1:]) for v in versions):
    raise SystemExit(f"{tag} is older than a frozen release")

for entry in versions:
    if entry["channel"] == "latest":
        entry["updated"] = today
    elif entry["status"] == "current":
        entry["status"] = "supported"

# The new release goes right after the latest tip.
versions.insert(
    1,
    {
        "id": tag,
        "label": tag,
        "semver": tag.removeprefix("v"),
        "channel": "release",
        "status": "current",
        "updated": today,
        "contentDir": f"content/{tag}",
    },
)
Path(sys.argv[4]).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
PY

rm -rf "$PARTIAL"
cp -a "$SRC" "$PARTIAL"
mv "$PARTIAL" "$DST"
chmod 644 "$STAGED"
mv "$STAGED" "$VERSIONS"
echo "froze docs for $TAG"
