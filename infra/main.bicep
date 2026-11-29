// Skill platform: API Center (catalogue + MCP registry), monitoring, optional APIM MCP gateway.
// Scope: resource group. Preview features are marked [VERIFY] in README; check API versions before each rollout.
targetScope = 'resourceGroup'

@description('Short prefix for resource names, 3-12 lowercase letters/digits.')
@minLength(3)
@maxLength(12)
param prefix string

@description('Region for all resources. API Center must be in a supported region.')
param location string = resourceGroup().location

@description('Entra object ID of the reader group that may browse the catalogue. Empty skips the assignment.')
param readerGroupObjectId string = ''

@description('Deploy the optional APIM Basic v2 MCP gateway with audit logging.')
param deployGateway bool = false

@description('APIM publisher email (required when deployGateway is true).')
param publisherEmail string = ''

@description('Request headers recorded in gateway logs. Do not add Authorization.')
param loggedRequestHeaders array = [
  'User-Agent'
  'X-Skill-Plugin'
]

@description('Log retention in days.')
@minValue(30)
@maxValue(730)
param retentionInDays int = 365

param tags object = {
  workload: 'skill-platform'
}

var suffix = uniqueString(resourceGroup().id, prefix)
var apicName = '${prefix}-apic-${suffix}'
var lawName = '${prefix}-law-${suffix}'
var aiName = '${prefix}-ai-${suffix}'
var apimName = '${prefix}-apim-${suffix}'
// Azure API Center Data Reader
var dataReaderRoleId = 'c7244dfb-f447-457d-b2ba-3999044d1706'

resource law 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: lawName
  location: location
  tags: tags
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: retentionInDays
    features: { disableLocalAuth: false }
  }
}

resource ai 'Microsoft.Insights/components@2020-02-02' = {
  name: aiName
  location: location
  kind: 'web'
  tags: tags
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: law.id
  }
}

resource apic 'Microsoft.ApiCenter/services@2024-03-01' = {
  name: apicName
  location: location
  tags: tags
  sku: { name: 'Standard' }
  identity: { type: 'SystemAssigned' }
}

resource ws 'Microsoft.ApiCenter/services/workspaces@2024-03-01' existing = {
  parent: apic
  name: 'default'
}

resource mcpEnv 'Microsoft.ApiCenter/services/workspaces/environments@2024-03-01' = {
  parent: ws
  name: 'mcp-prod'
  properties: {
    title: 'MCP production'
    kind: 'production'
  }
}

resource readerAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(readerGroupObjectId)) {
  name: guid(apic.id, readerGroupObjectId, dataReaderRoleId)
  scope: apic
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', dataReaderRoleId)
    principalId: readerGroupObjectId
    principalType: 'Group'
  }
}

resource apim 'Microsoft.ApiManagement/service@2024-05-01' = if (deployGateway) {
  name: apimName
  location: location
  tags: tags
  sku: {
    name: 'BasicV2'
    capacity: 1
  }
  identity: { type: 'SystemAssigned' }
  properties: {
    publisherEmail: publisherEmail
    publisherName: prefix
  }
}

resource apimLogger 'Microsoft.ApiManagement/service/loggers@2024-05-01' = if (deployGateway) {
  parent: apim
  name: 'appi'
  properties: {
    loggerType: 'applicationInsights'
    resourceId: ai.id
    credentials: {
      instrumentationKey: ai.properties.InstrumentationKey
    }
  }
}

var diagnosticBody = {
  alwaysLog: 'allErrors'
  sampling: {
    samplingType: 'fixed'
    percentage: 100
  }
  logClientIp: true
  verbosity: 'information'
  frontend: {
    request: {
      headers: loggedRequestHeaders
    }
  }
}

resource apimDiagAppi 'Microsoft.ApiManagement/service/diagnostics@2024-05-01' = if (deployGateway) {
  parent: apim
  name: 'applicationinsights'
  properties: union(diagnosticBody, { loggerId: apimLogger.id })
}

resource apimDiagAzureMonitor 'Microsoft.ApiManagement/service/diagnostics@2024-05-01' = if (deployGateway) {
  parent: apim
  name: 'azuremonitor'
  properties: union(diagnosticBody, { loggerId: '${apim.id}/loggers/azuremonitor' })
}

resource apimLogs 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = if (deployGateway) {
  name: 'gwlogs'
  scope: apim
  properties: {
    workspaceId: law.id
    logAnalyticsDestinationType: 'Dedicated'
    logs: [
      {
        category: 'GatewayLogs'
        enabled: true
      }
    ]
  }
}

output apiCenterName string = apic.name
output apiCenterDataHost string = '${apic.name}.data.${location}.azure-apicenter.ms'
output logAnalyticsWorkspaceId string = law.id
output gatewayUrl string = deployGateway ? apim!.properties.gatewayUrl : ''
