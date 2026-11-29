#!/usr/bin/env python3
"""Generate deployable artefacts from registry.json. Use --check in CI to fail on drift."""
import json, re, sys, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
reg = json.loads((root / "registry.json").read_text())
errs = []
names = [p["name"] for p in reg["plugins"]]
if len(names) != len(set(names)): errs.append("duplicate plugin names")
for p in reg["plugins"]:
    s = p["source"]
    if not re.fullmatch(r"[0-9a-f]{40}", s.get("sha", "")): errs.append(f"{p['name']}: sha must be 40-hex")
    if not s.get("ref"): errs.append(f"{p['name']}: ref required")
    if not p.get("owners"): errs.append(f"{p['name']}: owners required")
for m in reg["mcpServers"]:
    if not m["url"].startswith("https://"): errs.append(f"{m['name']}: https required")
if errs: sys.exit("registry invalid:\n" + "\n".join(errs))

mk = {"name": reg["marketplace"]["name"], "owner": reg["marketplace"]["owner"], "plugins": [
  {"name": p["name"], "description": p["description"], "version": p["version"],
   "source": {"source": "git-subdir", **p["source"]}} for p in reg["plugins"]]}
mkdir = {"url": mk["plugins"][0]["source"]["url"]}
out = {
 ".claude-plugin/marketplace.json": mk,
 "dist/managed-settings.json": {
   "strictKnownMarketplaces": [{"source": "git", "url": "REPLACE_WITH_ORG_MARKETPLACE_REPO_URL"}],
   "extraKnownMarketplaces": {mk["name"]: {"source": {"source": "git", "url": "REPLACE_WITH_ORG_MARKETPLACE_REPO_URL"}}},
   "enabledPlugins": {f"{p['name']}@{mk['name']}": True for p in reg["plugins"]},
   "allowedMcpServers": [{"serverUrl": m["url"]} for m in reg["mcpServers"]],
   "allowManagedMcpServersOnly": True},
 "dist/mcp-registry-entries.json": [{"name": m["name"], "remotes": [{"type": m["transport"], "url": m["url"]}]} for m in reg["mcpServers"]],
}
bad = False
for rel, obj in out.items():
    f = root / rel; txt = json.dumps(obj, indent=2) + "\n"
    if "--check" in sys.argv:
        if not f.exists() or f.read_text() != txt: print("DRIFT:", rel); bad = True
    else:
        f.parent.mkdir(parents=True, exist_ok=True); f.write_text(txt); print("wrote", rel)
sys.exit(1 if bad else 0)
