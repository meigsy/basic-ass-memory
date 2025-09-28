#!/usr/bin/env python3
"""
KISS MCP Server - Minimal implementation following official patterns
"""

import asyncio
import os
from fastmcp import FastMCP

# Get project info from environment
PROJECT_ID = os.getenv("GCP_PROJECT_ID", "default-project")

# Create minimal MCP server
mcp = FastMCP("GCP MCP Server")

@mcp.tool()
def get_server_info() -> str:
    """Get basic server information."""
    return f"MCP Server running on project: {PROJECT_ID}"

@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b

@mcp.tool()
def echo(message: str) -> str:
    """Echo a message back."""
    return f"Echo: {message}"

if __name__ == "__main__":
    # Run with streamable HTTP for Cloud Run
    port = int(os.getenv("PORT", 8000))
    asyncio.run(
        mcp.run_async(
            transport="streamable-http",
            host="0.0.0.0",
            port=port
        )
    )