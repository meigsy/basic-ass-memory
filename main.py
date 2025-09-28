#!/usr/bin/env python3
"""
KISS GCP Identity Platform MCP Server
GCP Identity Platform handles OAuth, we just verify tokens.
"""

import os
import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Depends, status, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from google.auth.transport import requests
from google.oauth2 import id_token
from pydantic import BaseModel

# Structured logging
logging.basicConfig(
    level=logging.INFO,
    format='[MCP-SERVER] %(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration validation
PROJECT_ID = os.getenv("GCP_PROJECT_ID")
if not PROJECT_ID:
    raise ValueError("GCP_PROJECT_ID environment variable required")

SERVER_BASE_URL = os.getenv("SERVER_BASE_URL")

# User authorization
ALLOWED_USERS = os.getenv("ALLOWED_USERS", "").split(",")
ALLOWED_USERS = [email.strip() for email in ALLOWED_USERS if email.strip()]

logger.info(f"Starting MCP server for project: {PROJECT_ID}")
logger.info(f"Authorized users: {len(ALLOWED_USERS)} configured")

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


def verify_user_authorized(email: str) -> bool:
    """Check if user email is in allow-list."""
    if not ALLOWED_USERS:
        logger.warning("No ALLOWED_USERS configured - allowing all users")
        return True
    
    authorized = email in ALLOWED_USERS
    if not authorized:
        logger.warning(f"Unauthorized user attempted access: {email}")
    
    return authorized


def verify_gcp_token(authorization: str) -> dict[str, Any]:
    """Verify GCP Identity Platform token and user authorization."""
    if not authorization or not authorization.startswith("Bearer "):
        logger.warning("Missing or invalid authorization header")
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

        # Check user authorization
        user_email = idinfo.get("email")
        if not user_email:
            raise ValueError("Token missing email claim")
        
        if not verify_user_authorized(user_email):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User not authorized to access this MCP server"
            )

        logger.info(f"Token verified and authorized for user: {user_email}")
        return idinfo

    except HTTPException:
        raise  # Re-raise HTTP exceptions as-is
    except Exception as e:
        logger.error(f"Token verification failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}"
        )


def get_user(authorization: str = Header(None)):
    """Get authenticated user."""
    return verify_gcp_token(authorization)


# OAuth metadata - points to GCP Identity Platform
@app.get("/.well-known/oauth-authorization-server")
def oauth_metadata():
    """OAuth server metadata for GCP Identity Platform."""
    return {
        "issuer": f"https://securetoken.google.com/{PROJECT_ID}",
        "authorization_endpoint": f"https://{PROJECT_ID}.firebaseapp.com/__/auth/handler",
        "token_endpoint": f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword",
        "jwks_uri": f"https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code"],
        "code_challenge_methods_supported": ["S256"],
        "scopes_supported": ["openid", "email", "profile"]
    }


@app.get("/.well-known/oauth-protected-resource")
def resource_metadata(request: Request):
    """Protected resource metadata."""
    # Use the actual request URL if SERVER_BASE_URL is not set
    # For Cloud Run, always use HTTPS as it's behind a TLS terminating proxy
    base_url = SERVER_BASE_URL or f"https://{request.url.netloc}"
    
    return {
        "resource": base_url,
        "authorization_servers": [f"https://securetoken.google.com/{PROJECT_ID}"],
        "scopes_supported": ["read", "write"],
        "bearer_methods_supported": ["header"]
    }


# MCP endpoints
@app.get("/health")
def health_check():
    """Health check for Cloud Run."""
    return {"status": "healthy", "project_id": PROJECT_ID}


@app.get("/")
def server_info():
    """MCP server info."""
    return {
        "name": "GCP Identity MCP Server",
        "version": "1.0.0",
        "capabilities": {"tools": {"listChanged": True}}
    }


@app.get("/tools/list")
def list_tools(user=Depends(get_user)):
    """List available tools."""
    return {
        "tools": [{
            "name": "get_server_info",
            "description": "Get basic server information",
            "inputSchema": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }]
    }


@app.post("/tools/call")
def call_tool(request: ToolRequest, user=Depends(get_user)):
    """Execute MCP tool."""
    logger.info(f"Tool called: {request.name} by user: {user.get('email')}")
    
    if request.name == "get_server_info":
        return {
            "content": [{
                "type": "text",
                "text": f"MCP Server running on project: {PROJECT_ID}, authenticated as: {user.get('email')}"
            }]
        }

    logger.error(f"Unknown tool requested: {request.name}")
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unknown tool: {request.name}"
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
