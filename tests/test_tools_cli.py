"""CLI smoke tests for Agent Studio ported tools."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ARTIFACT = Path(__file__).resolve().parents[1] / "artifact"
TOOL_ROOT = ARTIFACT / "studio-data/workflows/atlas_governance/tools"


def _run_tool(tool_name: str, tool_params: dict) -> str:
    tool_py = TOOL_ROOT / tool_name / "tool.py"
    proc = subprocess.run(
        [
            sys.executable,
            str(tool_py),
            "--user-params",
            json.dumps({"mock_mode": True}),
            "--tool-params",
            json.dumps(tool_params),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def test_search_tool_cli():
    out = _run_tool("search_atlas_assets", {"query": "portfolio"})
    assert "tool_output" in out
    assert "entities" in out


def test_entity_tool_cli():
    out = _run_tool(
        "get_entity_details",
        {"type_name": "hive_table", "qualified_name": "danantara_demo.bumn_portfolio@primary"},
    )
    assert "tool_output" in out


def test_lineage_tool_cli():
    out = _run_tool(
        "inspect_lineage",
        {"type_name": "hive_table", "qualified_name": "danantara_demo.bumn_portfolio@primary"},
    )
    assert "tool_output" in out


def test_search_tool_agent_studio_sandbox_layout(tmp_path):
    """Agent Studio copies only tool.py + siblings into /tool/, not workflow lib/."""
    tool_dir = TOOL_ROOT / "search_atlas_assets"
    for name in ("tool.py", "atlas_client.py", "requirements.txt"):
        (tmp_path / name).write_text((tool_dir / name).read_text())
    proc = subprocess.run(
        [
            sys.executable,
            str(tmp_path / "tool.py"),
            "--user-params",
            json.dumps({"mock_mode": True}),
            "--tool-params",
            json.dumps({"query": "danantara"}),
        ],
        capture_output=True,
        text=True,
        cwd=tmp_path,
        check=True,
    )
    assert "tool_output" in proc.stdout
    assert "entities" in proc.stdout
