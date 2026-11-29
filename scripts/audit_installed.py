#!/usr/bin/env python3
"""Compare a host's installed Claude Code plugins with registry.json.
Usage: audit_installed.py <installed_plugins.json> [--content-repo <git repo with approved content>]
Statuses: OK, STALE (sha differs from registry), UNAPPROVED (not in registry or other marketplace),
TAMPERED (installed files differ from approved content at the registered sha; needs --content-repo).
Exit 1 if anything other than OK is found. Emits one JSON line per plugin for log shipping."""
import argparse, hashlib, json, pathlib, subprocess, sys, tempfile, tarfile, io
root = pathlib.Path(__file__).resolve().parent.parent
reg = json.loads((root / "registry.json").read_text())
mk = reg["marketplace"]["name"]
approved = {p["name"]: p for p in reg["plugins"]}
ap = argparse.ArgumentParser(); ap.add_argument("installed"); ap.add_argument("--content-repo"); a = ap.parse_args()

def tree_hash(files):  # files: {relpath: bytes}
    h = hashlib.sha256()
    for k in sorted(files): h.update(k.encode() + b"\0" + hashlib.sha256(files[k]).digest())
    return h.hexdigest()
def local_files(p):
    p = pathlib.Path(p); return {str(f.relative_to(p)): f.read_bytes() for f in p.rglob("*") if f.is_file()}
def approved_files(src):
    out = subprocess.run(["git", "-C", a.content_repo, "archive", src["sha"], src["path"]], capture_output=True, check=True).stdout
    files = {}
    with tarfile.open(fileobj=io.BytesIO(out)) as t:
        for m in t.getmembers():
            if m.isfile(): files[str(pathlib.Path(m.name).relative_to(src["path"]))] = t.extractfile(m).read()
    return files

bad = False
for key, entries in json.loads(pathlib.Path(a.installed).read_text())["plugins"].items():
    name, _, market = key.partition("@")
    for e in entries:
        rec = {"plugin": name, "marketplace": market, "version": e.get("version"), "sha": e.get("gitCommitSha"), "scope": e.get("scope")}
        p = approved.get(name)
        if market != mk or not p: rec["status"] = "UNAPPROVED"
        elif e.get("gitCommitSha") != p["source"]["sha"]: rec["status"] = "STALE"; rec["approvedSha"] = p["source"]["sha"]
        elif a.content_repo and tree_hash(local_files(e["installPath"])) != tree_hash(approved_files(p["source"])): rec["status"] = "TAMPERED"
        else: rec["status"] = "OK"
        bad |= rec["status"] != "OK"; print(json.dumps(rec))
sys.exit(1 if bad else 0)
