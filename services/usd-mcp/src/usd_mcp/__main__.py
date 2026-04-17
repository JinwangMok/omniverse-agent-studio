import os

from usd_mcp.server import mcp


def main() -> None:
    mcp.settings.host = os.environ.get("USD_MCP_HOST", "0.0.0.0")
    mcp.settings.port = int(os.environ.get("USD_MCP_PORT", "8001"))
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
