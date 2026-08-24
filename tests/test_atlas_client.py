"""Tests for Atlas client (mock mode)."""

from __future__ import annotations

import os

import pytest

from atlas_governance.atlas_client import AtlasClient, AtlasConfig


@pytest.fixture(autouse=True)
def mock_env(monkeypatch):
    monkeypatch.setenv("ATLAS_MOCK_MODE", "1")
    monkeypatch.delenv("CDP_WORKLOAD_USERNAME", raising=False)
    monkeypatch.delenv("CDP_WORKLOAD_PASSWORD", raising=False)


def test_search_returns_entities():
    client = AtlasClient(AtlasConfig.from_env())
    result = client.search_assets("bumn")
    assert "entities" in result
    assert len(result["entities"]) >= 1
    assert result["entities"][0]["typeName"]


def test_get_entity_mock():
    client = AtlasClient(AtlasConfig.from_env())
    result = client.get_entity(
        type_name="hive_table",
        qualified_name="danantara_demo.bumn_portfolio@primary",
    )
    assert result.get("typeName") == "hive_table"


def test_inspect_lineage_mock():
    client = AtlasClient(AtlasConfig.from_env())
    result = client.inspect_lineage(
        type_name="hive_table",
        qualified_name="danantara_demo.bumn_portfolio@primary",
    )
    assert "nodes" in result or "guidEntityMap" in result or "relations" in result


def test_live_config_requires_credentials(monkeypatch):
    monkeypatch.delenv("ATLAS_MOCK_MODE", raising=False)
    cfg = AtlasConfig.from_env()
    cfg.mock_mode = False
    cfg.username = ""
    with pytest.raises(RuntimeError, match="Missing Atlas credentials"):
        cfg.validate_live()
