"""Search CDP Atlas for lakehouse assets."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import BaseModel, Field

WORKFLOW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKFLOW_ROOT))

from lib.atlas_client import AtlasClient, AtlasSettings, dumps  # noqa: E402


class UserParameters(BaseModel):
    atlas_base_url: str = Field(default="", description="Atlas API base URL (Knox cdp-proxy-api path)")
    cdp_workload_username: str = Field(default="", description="CDP workload username")
    cdp_workload_password: str = Field(default="", description="CDP workload password")
    mock_mode: bool = Field(default=False, description="Use mock responses when true")


class ToolParameters(BaseModel):
    query: str = Field(description="Search keywords or natural language fragment")
    type_name: str = Field(default="", description="Optional Atlas typeName filter")


def run_tool(config: UserParameters, args: ToolParameters) -> str:
    client = AtlasClient(AtlasSettings.from_user_params(config))
    return dumps(client.search_assets(args.query, type_name=args.type_name or None))


OUTPUT_KEY = "tool_output"

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--user-params", required=True)
    parser.add_argument("--tool-params", required=True)
    cli = parser.parse_args()
    try:
        cfg = UserParameters(**json.loads(cli.user_params))
        params = ToolParameters(**json.loads(cli.tool_params))
        print(OUTPUT_KEY, run_tool(cfg, params))
    except Exception as exc:
        print(OUTPUT_KEY, dumps({"error": type(exc).__name__, "message": str(exc)}))
        sys.exit(1)
