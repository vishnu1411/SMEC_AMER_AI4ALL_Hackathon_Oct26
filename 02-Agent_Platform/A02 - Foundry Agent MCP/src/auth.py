"""
auth.py — Entra token acquisition for the Fabric data agent MCP endpoint.

THE GOVERNANCE CRUX
-------------------
Which identity reaches Fabric decides whether row-level security means anything.

  AUTH_MODE=user   delegated identity. Fabric sees the SIGNED-IN USER, so RLS/OLS,
                   workspace permissions and sensitivity labels all apply per user.
                   Two users asking the same question can legitimately get
                   different answers. This is what you want, and what you demo.

  AUTH_MODE=spn    service principal. Fabric sees ONE shared identity. Every caller
                   gets whatever that principal can see. RLS predicates that key off
                   USER_NAME()/UPN silently stop discriminating. Fine for a batch job,
                   dangerous for a chat surface fronting many users.

Note the asymmetry between the two Fabric integration paths (both preview, verified
against Microsoft Learn on 2026-08-06):

  Foundry FabricTool  : user identity ONLY. "Service principal authentication isn't
                        supported for the Fabric data agent."
  Fabric MCP endpoint : "The token can represent either a user identity or a service
                        principal."

So the MCP path is the more flexible one - which also means it is the one where you
can accidentally ship a shared-identity agent. Choose deliberately.
"""

from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass

from azure.core.credentials import TokenCredential

from config import FABRIC_SCOPE, Settings


@dataclass
class Principal:
    """Who Fabric will think is asking. Decoded from the token for audit purposes."""

    upn: str = ""
    oid: str = ""
    tenant: str = ""
    app_id: str = ""
    is_user: bool = False

    def label(self) -> str:
        if self.is_user:
            return f"user:{self.upn or self.oid}"
        return f"spn:{self.app_id or self.oid}"


def build_credential(settings: Settings) -> TokenCredential:
    if settings.auth_mode == "spn":
        from azure.identity import ClientSecretCredential

        return ClientSecretCredential(
            tenant_id=settings.tenant_id,
            client_id=settings.client_id,
            client_secret=settings.client_secret,
        )

    # Delegated. AzureCliCredential reuses `az login`, which keeps the local demo
    # honest: the token really is yours, so Fabric really does apply your RLS.
    # In a hosted app you swap this for an OBO exchange of the incoming user token.
    #
    # We deliberately do NOT chain to InteractiveBrowserCredential by default: a
    # script that silently opens a browser and blocks forever is a terrible failure
    # mode in CI, in a container, or over SSH. Fail fast with a clear message instead.
    # Set ALLOW_INTERACTIVE_LOGIN=1 if you genuinely want the browser prompt.
    from azure.identity import AzureCliCredential

    if os.getenv("ALLOW_INTERACTIVE_LOGIN") == "1":
        from azure.identity import ChainedTokenCredential, InteractiveBrowserCredential

        return ChainedTokenCredential(AzureCliCredential(), InteractiveBrowserCredential())
    return AzureCliCredential()


def get_token(credential: TokenCredential, scope: str = FABRIC_SCOPE) -> str:
    return credential.get_token(scope).token


def auth_headers(credential: TokenCredential, scope: str = FABRIC_SCOPE) -> dict[str, str]:
    return {"Authorization": f"Bearer {get_token(credential, scope)}"}


def inspect_token(token: str) -> Principal:
    """Decode the JWT payload WITHOUT validating it.

    We never trust this for authorization - Fabric does that. We decode it purely so
    the audit log can record which principal was presented, which is exactly the
    question an auditor asks: 'who was this query run as?'
    """
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
    except (IndexError, ValueError, json.JSONDecodeError):
        return Principal()

    # idtyp/appid distinguish an app-only token from a delegated one.
    is_user = bool(claims.get("upn") or claims.get("preferred_username")) or claims.get("idtyp") != "app"
    return Principal(
        upn=claims.get("upn") or claims.get("preferred_username") or claims.get("unique_name", ""),
        oid=claims.get("oid", ""),
        tenant=claims.get("tid", ""),
        app_id=claims.get("appid") or claims.get("azp", ""),
        is_user=bool(is_user),
    )


def whoami(settings: Settings) -> Principal:
    cred = build_credential(settings)
    return inspect_token(get_token(cred))
