#!/usr/bin/env bash
# Fail unless every registry sha is a commit signed (GPG) by the trusted release key.
# Usage: verify_signed.sh <content-repo> <trusted-key-fingerprint>   (key must be in the caller's keyring)
set -euo pipefail
repo=$1; fp=$2; root=$(cd "$(dirname "$0")/.." && pwd); rc=0
for sha in $(python3 -c "import json;print(*{p['source']['sha'] for p in json.load(open('$root/registry.json'))['plugins']})"); do
  if git -C "$repo" verify-commit --raw "$sha" 2>&1 | grep -q "VALIDSIG $fp"; then echo "SIGNED   $sha"; else echo "UNSIGNED $sha"; rc=1; fi
done
exit $rc
