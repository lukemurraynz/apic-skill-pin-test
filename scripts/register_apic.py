#!/usr/bin/env python3
"""Register registry.json MCP servers in Azure API Center via ARM (dry-run unless --apply).
Usage: register_apic.py --sub <id> --rg <rg> --service <name> [--apply] [--prune]
--prune also deletes skills and plugins that this registry owns but no longer lists. A skill is owned when its git source
starts with a url used in registry.json; a plugin is owned when every skill it references is owned. Nothing else is touched.
Verified on the pilot (api-version 2024-06-01-preview): API (kind mcp) + version + environment + deployment with versionId.
Skills and plugins use the dedicated ARM routes workspaces/default/skills/<n> and plugins/<n> (verified 2026-11-29);
APIs of kind skill/plugin created under /apis are accepted but never reach the data plane, and versions on them are rejected.
Native skill versions (skills/<n>/versions/<v>) are accepted but keep only title, lifecycleStage and isDefault; they drop `source`,
so each pinned version is registered as its own plugin name (see docs).
Plugin resourceIds use "/workspaces/default/skills/<name>". Plugins are registered as <name>-bundle: a plugin sharing its skill's name merges into one record."""
import argparse, json, pathlib, subprocess, sys
a = argparse.ArgumentParser()
for k in ("sub", "rg", "service"): a.add_argument(f"--{k}", required=True)
a.add_argument("--apply", action="store_true")
a.add_argument("--prune", action="store_true")
a = a.parse_args()
reg = json.loads((pathlib.Path(__file__).resolve().parent.parent / "registry.json").read_text())
base = (f"https://management.azure.com/subscriptions/{a.sub}/resourceGroups/{a.rg}/providers/Microsoft.ApiCenter/"
        f"services/{a.service}/workspaces/default")
V = "api-version=2024-06-01-preview"
def put(path, body):
    print("PUT", path)
    if a.apply:
        subprocess.run(["az", "rest", "--method", "put", "--url", f"{base}/{path}?{V}", "--body", json.dumps(body)], check=True)
def listing(kind):
    items, url = [], f"{base}/{kind}?{V}"
    while url:
        out = subprocess.run(["az", "rest", "--method", "get", "--url", url], capture_output=True, text=True, check=True).stdout
        page = json.loads(out); items += page.get("value", []); url = page.get("nextLink")
    return items
def delete(path):
    print("DELETE", path)
    if a.apply:
        subprocess.run(["az", "rest", "--method", "delete", "--url", f"{base}/{path}?{V}"], check=True)
def bundle(n): return f"{n}-bundle"
if a.prune and not a.apply:
    print("prune: skipped in dry-run (listing needs an Azure sign-in)")
elif a.prune:
    urls = {pl["source"]["url"].rstrip("/") + "/" for pl in reg["plugins"]}
    keep_skills = {pl["name"] for pl in reg["plugins"]}
    keep_plugins = {bundle(pl["name"]) for pl in reg["plugins"]}
    skills = listing("skills")
    owned = {k["name"] for k in skills if any(((k.get("properties", {}).get("source") or {}).get("identifier") or "").startswith(u) for u in urls)}
    stale_skills = sorted(owned - keep_skills)
    for pg in listing("plugins"):
        refs = [r.rsplit("/", 1)[-1] for r in pg.get("properties", {}).get("resourceIds", [])]
        if pg["name"] not in keep_plugins and refs and all(r in owned for r in refs): delete(f"plugins/{pg['name']}")
    for n in stale_skills: delete(f"skills/{n}")

put("environments/mcp-prod", {"properties": {"title": "MCP Prod", "kind": "production"}})
for pl in reg["plugins"]:
    sc = pl["source"]
    put(f"skills/{pl['name']}", {"properties": {"title": pl["name"], "description": pl["description"], "source": {
        "type": "git", "identifier": f"{sc['url']}/tree/{sc['sha']}/{sc['path']}#{sc['path']}/skills/{pl['name']}/SKILL.md"}}})
    put(f"plugins/{bundle(pl['name'])}", {"properties": {"title": bundle(pl["name"]), "summary": pl["description"], "version": pl["version"],
        "resourceIds": [f"/workspaces/default/skills/{pl['name']}"]}})
for m in reg["mcpServers"]:
    n = m["name"]
    put(f"apis/{n}", {"properties": {"title": n, "kind": "mcp", "summary": f"Owners: {', '.join(m['owners'])}"}})
    put(f"apis/{n}/versions/v1", {"properties": {"title": "v1", "lifecycleStage": "production"}})
    put(f"apis/{n}/deployments/prod", {"properties": {"title": n, "environmentId": "/workspaces/default/environments/mcp-prod",
        "versionId": f"/workspaces/default/apis/{n}/versions/v1", "server": {"runtimeUri": [m["url"]]}}})
