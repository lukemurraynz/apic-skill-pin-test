#!/usr/bin/env python3
"""Register registry.json MCP servers in Azure API Center via ARM (dry-run unless --apply).
Usage: register_apic.py --sub <id> --rg <rg> --service <name> [--apply]
Verified on the pilot (api-version 2024-06-01-preview): API (kind mcp) + version + environment + deployment with versionId.
Skills and plugins use the dedicated ARM routes workspaces/default/skills/<n> and plugins/<n> (verified 2026-11-29);
APIs of kind skill/plugin created under /apis are accepted but never reach the data plane, and versions on them are rejected.
Plugin resourceIds use "/workspaces/default/skills/<name>"."""
import argparse, json, pathlib, subprocess, sys
a = argparse.ArgumentParser()
for k in ("sub", "rg", "service"): a.add_argument(f"--{k}", required=True)
a.add_argument("--apply", action="store_true")
a = a.parse_args()
reg = json.loads((pathlib.Path(__file__).resolve().parent.parent / "registry.json").read_text())
base = (f"https://management.azure.com/subscriptions/{a.sub}/resourceGroups/{a.rg}/providers/Microsoft.ApiCenter/"
        f"services/{a.service}/workspaces/default")
V = "api-version=2024-06-01-preview"
def put(path, body):
    print("PUT", path)
    if a.apply:
        subprocess.run(["az", "rest", "--method", "put", "--url", f"{base}/{path}?{V}", "--body", json.dumps(body)], check=True)
put("environments/mcp-prod", {"properties": {"title": "MCP Prod", "kind": "production"}})
for pl in reg["plugins"]:
    sc = pl["source"]
    put(f"skills/{pl['name']}", {"properties": {"title": pl["name"], "description": pl["description"], "source": {
        "type": "git", "identifier": f"{sc['url']}/tree/{sc['sha']}/{sc['path']}#{sc['path']}/skills/{pl['name']}/SKILL.md"}}})
    put(f"plugins/{pl['name']}", {"properties": {"title": pl["name"], "summary": pl["description"], "version": pl["version"],
        "resourceIds": [f"/workspaces/default/skills/{pl['name']}"]}})
for m in reg["mcpServers"]:
    n = m["name"]
    put(f"apis/{n}", {"properties": {"title": n, "kind": "mcp", "summary": f"Owners: {', '.join(m['owners'])}"}})
    put(f"apis/{n}/versions/v1", {"properties": {"title": "v1", "lifecycleStage": "production"}})
    put(f"apis/{n}/deployments/prod", {"properties": {"title": n, "environmentId": "/workspaces/default/environments/mcp-prod",
        "versionId": f"/workspaces/default/apis/{n}/versions/v1", "server": {"runtimeUri": [m["url"]]}}})
