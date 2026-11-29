# Platform infrastructure (Bicep)

`main.bicep` deploys, at resource-group scope:

| Resource | Notes |
|---|---|
| API Center (Standard, system identity) + `default` workspace + `mcp-prod` environment | Catalogue and MCP registry. Skills, plugins and MCP servers are registered by `scripts/register_apic.py`, not by Bicep (preview routes, see `references/front-door-and-pinning.md`). |
| Log Analytics workspace (retention parameter, 30-730 days) + Application Insights | Audit sink. |
| Reader role assignment (Azure API Center Data Reader) | Only when `readerGroupObjectId` is set. |
| Optional APIM Basic v2 gateway (`deployGateway=true`) | Application Insights logger, `applicationinsights` and `azuremonitor` diagnostics with request-header logging (`User-Agent`, `X-Skill-Plugin`), and a resource-specific `GatewayLogs` diagnostic setting. |

Not in the template: the MCP passthrough API and its `validate-jwt` policy (the MCP API type is created over the preview REST API; see the gateway notes), private networking, and any production SLA decisions.

```
az deployment group what-if -g <rg> --template-file infra/main.bicep --parameters prefix=<p> deployGateway=true publisherEmail=<mail>
az deployment group create  -g <rg> --template-file infra/main.bicep --parameters prefix=<p> deployGateway=true publisherEmail=<mail>
```

Known warning: Bicep type data reports BCP187 for `sku` on `Microsoft.ApiCenter/services@2024-03-01`; the property deployed successfully (see test results).
