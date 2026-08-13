# 🚀 Optional Challenge: From Playground to a Production App

## 📖 Challenge Overview

Your Foundry agent works in the playground. Now design how real users would access
it through Microsoft Teams, Microsoft 365 Copilot, or a custom web application.

This is an **optional architecture challenge**. There is no supplied solution and no
single correct design. Your goal is to make defensible production choices, document
the identity that reaches Fabric, and explain how you would operate the application.

### ⏱️ Estimated Time

30-45 minutes

---

## 🏆 Learning Objectives

- ✅ Separate the user channel from the application hosting platform
- ✅ Compare direct Foundry publishing with a custom Microsoft 365 application
- ✅ Choose between Azure Container Apps and Azure App Service for custom code
- ✅ Design an explicit identity flow from the signed-in user to Fabric
- ✅ Define production requirements for security, observability, deployment, and approval

---

## 🛠️ Prerequisites

- ✅ **A01** — Foundry agent answering questions through the Fabric MCP endpoint
- The agent name and version created in A01
- Access to the Microsoft and Azure documentation in **Read More**
- A diagramming tool or Markdown editor that supports Mermaid

You do not need to deploy Azure resources to complete this challenge. A reviewed
architecture, request flow, and deployment plan are sufficient.

---

## 📐 Starting Architecture

The playground is a test surface, not the final user experience. A production design
usually makes two independent decisions:

1. **Channel:** where users interact with the agent, such as Teams, Microsoft 365
   Copilot, or a custom web application.
2. **Host:** where custom code such as a channel adapter, API, token broker, or MCP
   gateway runs.

The Foundry Agent Service continues to host the prompt agent and model orchestration.
Your application host contains only the surrounding code your design requires.

```mermaid
flowchart LR
    U[User] --> C[Teams, Microsoft 365 Copilot, or web app]
    C --> H[Channel adapter or application API]
    H --> F[Microsoft Foundry agent]
    F --> M[Fabric data agent MCP endpoint]
    M --> D[Governed Fabric data]
```

---

## 🚀 Challenge Steps

### 1. Choose the User Channel

Choose one primary experience:

- Microsoft Teams
- Microsoft 365 Copilot
- A custom web application

Describe the intended users, their main task, and why this channel fits their daily
workflow. Include any tenant, device, accessibility, or governance constraints that
influence the choice.

### 2. Choose the Microsoft 365 Integration Path

If your channel is Teams or Microsoft 365 Copilot, evaluate both approaches:

| Path | Investigate |
| --- | --- |
| **Publish from Foundry** | Direct publishing, active agent versions, tenant visibility, admin approval, and the generated Teams app package |
| **Microsoft 365 Agents Toolkit application** | Custom SSO, Adaptive Cards, conversation logic, local debugging, CI/CD, and separate development/test/production environments |

Select one path and record the capability or constraint that decided it. For new
pro-code implementations, investigate the **Microsoft 365 Agents SDK** or **Teams
SDK** rather than beginning new work with the deprecated TeamsFx SDK.

If you selected a custom web application, define the equivalent client-to-backend
contract, including authentication, session handling, streaming, and error display.

### 3. Choose the Application Host

Custom application code can run on either platform below. Research both before
selecting one:

| Azure host | Consider it for |
| --- | --- |
| **Azure Container Apps** | Containerized APIs, independently scalable MCP gateways, event-driven workers, revision-based releases, uneven traffic, or scale-to-zero requirements |
| **Azure App Service** | Conventional web applications or REST APIs that benefit from managed language runtimes, deployment slots, and familiar web-app operations |

Document why the selected host fits the workload. Address scaling, release strategy,
networking, observability, team skills, expected traffic, and cost behavior. Remember
that selecting a host does not determine which identity reaches Fabric.

### 4. Design the Identity Flow

> 🔐 **Channel identity is not Fabric identity.** Signing a user into Teams or a web
> application does not automatically replace the static bearer token stored in
> `fabric-agent-mcp-client` with that user's token.

Choose one identity model and justify it:

| Requirement | Identity model | Fabric authorization result |
| --- | --- | --- |
| All users intentionally share one approved data view | Managed workload identity | Fabric authorizes one application principal; per-user RLS/OLS does not apply |
| Each user must retain their own Fabric permissions | Delegated identity using supported passthrough or OAuth OBO | Fabric authorizes each signed-in user and applies that user's RLS/OLS |

Extend the starting diagram to show:

- Where the user signs in
- Which component validates the incoming token
- Where managed identity or OBO is used
- Which token audience is required at each hop
- Which principal Fabric authorizes
- Where tokens are cached and refreshed
- What the application returns for `401` and `403`

Do not store a user token in a shared Foundry connection, and do not retry a denied
user as the application's workload identity.

### 5. Define the Production Request Flow

Write the expected sequence for one user question, from channel authentication to the
grounded response. Your flow must identify:

- Application authentication and authorization
- Tenant restrictions and rate limiting
- Invocation of a versioned Foundry agent
- The identity supplied at the Fabric MCP boundary
- Fabric workspace, data-agent, data-source, and RLS/OLS enforcement
- Response streaming or delivery
- Correlation, latency, tool status, and identity-type telemetry

Your telemetry design must not log access tokens, complete authorization headers, or
sensitive prompt and response content.

### 6. Plan Deployment and Operations

Create a short production-readiness plan covering:

- Separate development, test, and production resources and configuration
- Managed identity, workload federation, and Key Vault references
- Infrastructure as code and CI/CD
- Staged Container Apps revisions or App Service deployment slots
- HTTPS, callback URLs, allowed origins, private networking, and outbound controls
- Application Insights/OpenTelemetry and centralized logs
- End-to-end load testing across the channel, Foundry, MCP, and Fabric
- Tool approval outside the playground, especially for tools with side effects
- Alerting and recovery for token failure, unavailable Fabric capacity, and latency

---

## 🏁 Final Deliverable

Submit a concise production architecture proposal containing:

1. A diagram showing the channel, application host, Foundry agent, Fabric MCP
   endpoint, data source, trust boundaries, and identity transitions.
2. A decision record for the channel, Microsoft 365 integration path, Azure host, and
   Fabric identity model.
3. The numbered request flow for one user question.
4. A production-readiness checklist covering security, deployment, observability,
   approval, testing, and failure handling.

You may optionally build and deploy a proof of concept, but deployment is not required
to complete this challenge.

---

## 🏁 Final Challenge Checkpoints

- [ ] I separated the channel decision from the hosting decision
- [ ] I compared direct Foundry publishing with a custom Microsoft 365 application
- [ ] I justified Container Apps or App Service using workload requirements
- [ ] My diagram names the principal that Fabric authorizes
- [ ] My design preserves per-user RLS/OLS when the scenario requires it
- [ ] I documented token validation, acquisition, refresh, and failure behavior
- [ ] My telemetry correlates the complete request without recording secrets
- [ ] I defined environment separation, IaC, CI/CD, networking, and staged releases
- [ ] I decided how MCP tool approval works outside the playground
- [ ] I can explain the main security and operational tradeoffs in my design

---

## 📚 Read More

- [Custom engine agents for Microsoft 365](https://learn.microsoft.com/microsoft-365-copilot/extensibility/overview-custom-engine-agent)
- [Publish a Foundry agent to Microsoft 365 Copilot and Teams](https://learn.microsoft.com/azure/foundry/agents/how-to/publish-copilot)
- [Microsoft 365 Agents Toolkit overview](https://learn.microsoft.com/microsoftteams/platform/toolkit/agents-toolkit-fundamentals)
- [Microsoft 365 Agents SDK](https://learn.microsoft.com/microsoft-365/agents-sdk/)
- [Azure Container Apps overview](https://learn.microsoft.com/azure/container-apps/overview)
- [Azure App Service overview](https://learn.microsoft.com/azure/app-service/overview)
- [Choose an Azure compute service](https://learn.microsoft.com/azure/architecture/guide/technology-choices/compute-decision-tree)

---

## 🎯 Continue to A02 - Governance & Security

When your production design is complete, continue to the required governance and
security challenge:

👉 **[Continue to A02 - Governance and Security](../A02%20-%20Governance%20and%20Security/02-challenge.md)**
