#!/usr/bin/env python3
"""
KISS testing for MCP server.
Tests token verification and MCP endpoints.
"""

import os
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

# Mock PROJECT_ID before importing main
os.environ["GCP_PROJECT_ID"] = "test-project"

from main import app, verify_gcp_token

client = TestClient(app)


def test_health_check():
    """Test health endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["project_id"] == "test-project"


def test_server_info():
    """Test MCP server info."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "GCP Identity MCP Server"
    assert data["version"] == "1.0.0"


def test_oauth_metadata():
    """Test OAuth server metadata."""
    response = client.get("/.well-known/oauth-authorization-server")
    assert response.status_code == 200
    data = response.json()
    assert "test-project" in data["issuer"]
    assert "authorization_endpoint" in data
    assert "S256" in data["code_challenge_methods_supported"]


def test_resource_metadata():
    """Test OAuth resource metadata."""
    response = client.get("/.well-known/oauth-protected-resource")
    assert response.status_code == 200
    data = response.json()
    assert "authorization_servers" in data
    assert "scopes_supported" in data


@patch('main.id_token.verify_oauth2_token')
def test_valid_token(mock_verify):
    """Test valid token verification."""
    mock_verify.return_value = {
        "iss": "https://securetoken.google.com/test-project",
        "email": "test@example.com",
        "uid": "test-uid"
    }
    
    response = client.get("/tools/list", headers={
        "Authorization": "Bearer valid-token"
    })
    assert response.status_code == 200
    assert "tools" in response.json()


def test_missing_auth():
    """Test missing authorization header."""
    response = client.get("/tools/list")
    assert response.status_code == 401


def test_invalid_auth_format():
    """Test invalid authorization format."""
    response = client.get("/tools/list", headers={
        "Authorization": "Invalid token"
    })
    assert response.status_code == 401


@patch('main.id_token.verify_oauth2_token')
def test_tool_execution(mock_verify):
    """Test MCP tool execution."""
    mock_verify.return_value = {
        "iss": "https://securetoken.google.com/test-project",
        "email": "test@example.com",
        "uid": "test-uid"
    }
    
    response = client.post("/tools/call", 
        headers={"Authorization": "Bearer valid-token"},
        json={"name": "get_user_info"}
    )
    assert response.status_code == 200
    content = response.json()["content"][0]["text"]
    assert "test@example.com" in content


@patch('main.id_token.verify_oauth2_token')
def test_unknown_tool(mock_verify):
    """Test unknown tool call."""
    mock_verify.return_value = {
        "iss": "https://securetoken.google.com/test-project",
        "email": "test@example.com",
        "uid": "test-uid"
    }
    
    response = client.post("/tools/call",
        headers={"Authorization": "Bearer valid-token"},
        json={"name": "unknown_tool"}
    )
    assert response.status_code == 400


if __name__ == "__main__":
    pytest.main([__file__, "-v"])