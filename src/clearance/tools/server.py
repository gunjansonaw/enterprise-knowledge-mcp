"""MCP server (Weeks 8-9).

Every tool takes identity from the bearer token on the connection, never from its
arguments; applies `can_read` inside its SQL; gives a restricted record and a missing
record the same neutral reply; and writes an audit row. Contracts: docs/tool-contracts.md.

Tools to register here: search_knowledge, get_service, get_incident, list_deployments,
find_service_owner, find_dependencies. For bearer-token identity, look at MCPServer's
`token_verifier` argument. This uses MCP Python SDK 2.x, where FastMCP became MCPServer.
"""

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("clearance")


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
