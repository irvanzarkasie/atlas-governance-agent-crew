#!/usr/bin/env python3
"""Patch CollatedInput tool_metadata with Atlas UserParameters field names."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ATLAS_USER_PARAMS = [
    "atlas_base_url",
    "cdp_workload_username",
    "cdp_workload_password",
    "mock_mode",
]

ATLAS_USER_PARAMS_METADATA = {
    "atlas_base_url": {
        "description": "Atlas API base URL (Knox cdp-proxy-api path)",
        "type": "string",
    },
    "cdp_workload_username": {
        "description": "CDP workload username for Atlas Knox auth",
        "type": "string",
    },
    "cdp_workload_password": {
        "description": "CDP workload password for Atlas Knox auth",
        "type": "string",
        "secret": True,
    },
    "mock_mode": {
        "description": "Use mock responses when true",
        "type": "boolean",
    },
}


def patch_collated(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    for tool in data.get("tool_instances", []):
        tool["tool_metadata"] = json.dumps(
            {
                "user_params": ATLAS_USER_PARAMS,
                "user_params_metadata": ATLAS_USER_PARAMS_METADATA,
                "status": "",
            }
        )
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"Patched tool user_params metadata in {path}")


def main() -> int:
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <collated_input.json>", file=sys.stderr)
        return 1
    patch_collated(Path(sys.argv[1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
