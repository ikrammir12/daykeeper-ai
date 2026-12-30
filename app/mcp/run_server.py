"""Run a focused Daykeeper MCP server over local stdio transport."""

from __future__ import annotations

import argparse
import os

from app.mcp.registry import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a Daykeeper MCP server over stdio.")
    parser.add_argument(
        "server",
        choices=("memory", "productivity", "reminder", "research"),
        help="Which focused MCP server to run.",
    )
    args = parser.parse_args()

    raw_owner_id = os.getenv("DAYKEEPER_MCP_OWNER_ID", "").strip()
    if not raw_owner_id.isdigit() or int(raw_owner_id) <= 0:
        raise SystemExit(
            "Set DAYKEEPER_MCP_OWNER_ID to an allowed Daykeeper user ID before starting this server."
        )

    server = create_server(args.server, int(raw_owner_id))
    # MCP protocol traffic uses stdio. Do not print logs or debug text to stdout.
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
