"""GeoCrack hazard service: lets any AI assistant that speaks MCP ask for officer-confirmed road hazards.

    pip install -r mcp_server/requirements.txt
    python -m mcp_server.server                 # http://localhost:8080/mcp

It is its own small service, so a problem here can never touch the GeoCrack app. Read only, no key, no personal data.
Works with version 1 and version 2 of the official MCP library.
"""
from __future__ import annotations

import os

from mcp_server import tools

NAME = "GeoCrack hazards"
OPTIONS = {"host": os.getenv("HOST", "0.0.0.0"), "port": int(os.getenv("PORT", "8080")), "stateless_http": True, "json_response": True}


def confirmed_hazards(lat: float, lng: float, radius_km: float = 20, lang: str = "en") -> dict:
    """Road hazards in Sri Lanka (rocks, landslide debris, fallen trees, collapsed road, flood water) that a government
    officer has confirmed, within radius_km (at most 300) of a point, nearest first. lang: en, si or ta.
    An empty list does not mean the road is safe."""
    return tools.confirmed_hazards(lat, lng, radius_km, lang)


def build():
    """(server, options for run). Version 1 takes the options when the server is made, version 2 when it runs."""
    try:
        from mcp.server.mcpserver import MCPServer
        server, run = MCPServer(NAME), OPTIONS
    except ImportError:
        from mcp.server.fastmcp import FastMCP
        server, run = FastMCP(name=NAME, **OPTIONS), {}
    server.tool()(confirmed_hazards)
    return server, run


if __name__ == "__main__":
    server, run = build()
    server.run(transport="streamable-http", **run)
