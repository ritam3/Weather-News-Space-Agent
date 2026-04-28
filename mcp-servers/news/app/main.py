"""Application entrypoint for the news MCP server."""

from __future__ import annotations

import os

import uvicorn
from dotenv import load_dotenv

from .server import create_app


load_dotenv()
app = create_app()


def main() -> None:
    """Run the news MCP FastAPI server on the configured host and port.

    Environment:
        MCP_SERVER_HOST: Interface to bind. Defaults to 0.0.0.0.
        MCP_SERVER_PORT: Port to bind. Defaults to 8002.
    """

    host = os.getenv("MCP_SERVER_HOST", "0.0.0.0")
    port = int(os.getenv("MCP_SERVER_PORT", "8002"))
    uvicorn.run("app.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
