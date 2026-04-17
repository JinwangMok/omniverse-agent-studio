"""Entrypoint: `python -m agent` → uvicorn server."""

from __future__ import annotations

import os


def main() -> None:
    import uvicorn

    port = int(os.environ.get("AGENT_PORT", "8080"))
    uvicorn.run("agent.main:app", host="0.0.0.0", port=port, log_level="info")


if __name__ == "__main__":
    main()
