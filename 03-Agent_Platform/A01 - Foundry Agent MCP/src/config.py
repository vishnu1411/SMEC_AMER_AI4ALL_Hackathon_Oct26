"""
config.py — one place for every knob, so nothing is hard-coded in the demo.

Copy .env.example to .env and fill it in. Nothing here has a secret default.
"""

from __future__ import annotations

import os
import pathlib
import re
from dataclasses import dataclass, field

# Minimal .env loader so we stay dependency-light and don't need python-dotenv.
_ENV = pathlib.Path(__file__).resolve().parents[1] / ".env"
if _ENV.exists():
    for _line in _ENV.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#") or "=" not in _line:
            continue
        _k, _v = _line.split("=", 1)
        os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

FABRIC_SCOPE = "https://api.fabric.microsoft.com/.default"
CONNECTION_NAME_PATTERN = re.compile(r"^[A-Za-z0-9.-]{1,64}$")


class ConfigError(RuntimeError):
    pass


@dataclass
class Settings:
    # --- Fabric data agent -------------------------------------------------
    workspace_id: str = field(default_factory=lambda: os.getenv("FABRIC_WORKSPACE_ID", ""))
    data_agent_id: str = field(default_factory=lambda: os.getenv("FABRIC_DATA_AGENT_ID", ""))
    # Optional: paste the full URL from the data agent's Settings -> Model Context Protocol tab
    mcp_url_override: str = field(default_factory=lambda: os.getenv("FABRIC_MCP_URL", ""))

    # --- Foundry -----------------------------------------------------------
    project_endpoint: str = field(default_factory=lambda: os.getenv("FOUNDRY_PROJECT_ENDPOINT", ""))
    model_deployment: str = field(default_factory=lambda: os.getenv("MODEL_DEPLOYMENT_NAME", "gpt-4o-mini"))
    agent_name: str = field(default_factory=lambda: os.getenv("AGENT_NAME", "fabric-insights-agent"))
    mcp_connection_name: str = field(
        default_factory=lambda: os.getenv("FOUNDRY_MCP_CONNECTION_NAME", "fabric-agent-mcp-client")
    )

    # --- auth --------------------------------------------------------------
    # "user" = delegated identity (per-user RLS honoured). "spn" = service principal.
    auth_mode: str = field(default_factory=lambda: os.getenv("AUTH_MODE", "user").lower())
    tenant_id: str = field(default_factory=lambda: os.getenv("AZURE_TENANT_ID", ""))
    client_id: str = field(default_factory=lambda: os.getenv("AZURE_CLIENT_ID", ""))
    client_secret: str = field(default_factory=lambda: os.getenv("AZURE_CLIENT_SECRET", ""))

    # --- governance --------------------------------------------------------
    require_approval: str = field(default_factory=lambda: os.getenv("MCP_REQUIRE_APPROVAL", "never"))
    appinsights_conn: str = field(default_factory=lambda: os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING", ""))
    audit_path: pathlib.Path = field(
        default_factory=lambda: pathlib.Path(os.getenv("AUDIT_LOG_PATH", "audit/audit.jsonl"))
    )

    @property
    def mcp_url(self) -> str:
        """The Fabric data agent MCP endpoint.

        Format (from the data agent's Settings -> Model Context Protocol tab):
          https://api.fabric.microsoft.com/v1/mcp/workspaces/{workspaceId}/dataagents/{dataAgentId}/agent

        NOTE: this only resolves after the data agent is PUBLISHED. An unpublished
        agent returns an error even when the URL is correct.
        """
        if self.mcp_url_override:
            return self.mcp_url_override.strip()
        if not (self.workspace_id and self.data_agent_id):
            raise ConfigError(
                "Set FABRIC_MCP_URL, or both FABRIC_WORKSPACE_ID and FABRIC_DATA_AGENT_ID. "
                "Find them in Fabric: open the published data agent -> Settings -> Model Context Protocol."
            )
        return (
            f"https://api.fabric.microsoft.com/v1/mcp/workspaces/{self.workspace_id}"
            f"/dataagents/{self.data_agent_id}/agent"
        )

    def require_fabric(self) -> None:
        _ = self.mcp_url
        if self.auth_mode not in ("user", "spn"):
            raise ConfigError(f"AUTH_MODE must be 'user' or 'spn', got {self.auth_mode!r}")
        if self.auth_mode == "spn" and not all([self.tenant_id, self.client_id, self.client_secret]):
            raise ConfigError("AUTH_MODE=spn requires AZURE_TENANT_ID, AZURE_CLIENT_ID and AZURE_CLIENT_SECRET.")

    def require_foundry(self) -> None:
        if not self.project_endpoint:
            raise ConfigError(
                "FOUNDRY_PROJECT_ENDPOINT is required. Find it on the Overview page of your Foundry project, "
                "e.g. https://<resource>.services.ai.azure.com/api/projects/<project>"
            )
        if not CONNECTION_NAME_PATTERN.fullmatch(self.mcp_connection_name):
            raise ConfigError(
                "FOUNDRY_MCP_CONNECTION_NAME must be 1-64 characters and contain only letters, numbers, "
                "dashes, or dots."
            )

    def describe(self) -> str:
        url = self.mcp_url_override or (
            f"https://api.fabric.microsoft.com/v1/mcp/workspaces/{self.workspace_id or '<workspace>'}"
            f"/dataagents/{self.data_agent_id or '<agent>'}/agent"
        )
        return "\n".join(
            [
                f"  fabric mcp url : {url}",
                f"  auth mode      : {self.auth_mode}"
                + ("  (delegated - per-user RLS applies)" if self.auth_mode == "user" else "  (service principal - SHARED identity)"),
                f"  foundry project: {self.project_endpoint or '(not set)'}",
                f"  model          : {self.model_deployment}",
                f"  mcp connection : {self.mcp_connection_name}",
                f"  approval policy: {self.require_approval}",
                f"  tracing        : {'Application Insights' if self.appinsights_conn else 'console only'}",
            ]
        )


settings = Settings()
