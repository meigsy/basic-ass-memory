#!/usr/bin/env python3
"""
KISS GCP Identity Platform MCP Server
GCP Identity Platform handles OAuth, we just verify tokens.
"""

import os
from typing import Any

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from google.auth.transport import requests
from google.oauth2 import id_token
from pydantic import BaseModel

# Configuration at top level
PROJECT_ID = os.getenv("GCP_PROJECT_ID")
SERVER_BASE_URL = os.getenv("SERVER_BASE_URL", "https://your-server.com")

app = FastAPI(title="GCP Identity MCP Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://claude.ai", "https://claude.com"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class ToolRequest(BaseModel):
    name: str
    arguments: dict[str, Any] = {}


def verify_gcp_token(authorization: str) -> dict[str, Any]:
    """Verify GCP Identity Platform token."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers={"WWW-Authenticate": f'Bearer realm="https://cloud.google.com/identity-platform"'}
        )

    token = authorization[7:]
    try:
        # GCP Identity Platform tokens are standard Firebase tokens
        idinfo = id_token.verify_oauth2_token(token, requests.Request(), PROJECT_ID)

        # Verify issuer is GCP Identity Platform
        expected_issuer = f"https://securetoken.google.com/{PROJECT_ID}"
        if idinfo["iss"] != expected_issuer:
            raise ValueError(f"Wrong issuer: {idinfo['iss']}")

        return idinfo

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}"
        )


def get_user(authorization: str = Depends(lambda r: r.headers.get("authorization"))):
    """Get authenticated user."""
    return verify_gcp_token(authorization)


# OAuth metadata - points to GCP Identity Platform
@app.get("/.well-known/oauth-authorization-server")
def oauth_metadata():
    """OAuth server metadata for GCP Identity Platform."""
    return {
        "issuer": f"https://securetoken.google.com/{PROJECT_ID}",
        "authorization_endpoint": f"https://{PROJECT_ID}.firebaseapp.com/__/auth/handler",
        "token_endpoint": f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={{API_KEY}}",
        "jwks_uri": f"https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code"],
        "code_challenge_methods_supported": ["S256"],
        "scopes_supported": ["openid", "email", "profile"]
    }


@app.get("/.well-known/oauth-protected-resource")
def resource_metadata():
    """Protected resource metadata."""
    return {
        "resource": SERVER_BASE_URL,
        "authorization_servers": [f"https://securetoken.google.com/{PROJECT_ID}"],
        "scopes_supported": ["read", "write"],
        "bearer_methods_supported": ["header"]
    }


# MCP endpoints
@app.get("/")
def server_info():
    """MCP server info."""
    return {
        "name": "GCP Identity MCP Server",
        "version": "1.0.0",
        "capabilities": {"tools": {"listChanged": True}}
    }


@app.get("/tools/list")
def list_tools(user: dict = Depends(get_user)):
    """List available tools."""
    return {
        "tools": [{
            "name": "get_user_info",
            "description": "Get authenticated user information",
            "inputSchema": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }]
    }


@app.post("/tools/call")
def call_tool(request: ToolRequest, user: dict = Depends(get_user)):
    """Execute MCP tool."""
    if request.name == "get_user_info":
        return {
            "content": [{
                "type": "text",
                "text": f"User: {user.get('email', 'Unknown')} (ID: {user.get('uid')})"
            }]
        }

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unknown tool: {request.name}"
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
