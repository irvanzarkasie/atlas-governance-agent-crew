"""CrewAI tool wrappers around AtlasClient."""

from __future__ import annotations

from crewai.tools import tool

from atlas_governance.atlas_client import AtlasClient, dumps


def _client() -> AtlasClient:
    return AtlasClient()


@tool("search_atlas_assets")
def search_atlas_assets(query: str, type_name: str = "") -> str:
    """Search CDP Atlas for lakehouse assets by natural language or keyword query.

    Args:
        query: Search phrase (table name, model name, glossary term fragment, etc.).
        type_name: Optional Atlas type filter (e.g. hive_table, ml_model_build, kafka_topic).
    """
    client = _client()
    result = client.search_assets(query, type_name=type_name or None)
    return dumps(result)


@tool("get_entity_details")
def get_entity_details(type_name: str, qualified_name: str) -> str:
    """Fetch detailed metadata for a single Atlas entity.

    Args:
        type_name: Atlas entity type (e.g. hive_table, ml_model_deployment).
        qualified_name: Entity qualifiedName from search results.
    """
    client = _client()
    result = client.get_entity(type_name=type_name, qualified_name=qualified_name)
    return dumps(result)


@tool("inspect_lineage")
def inspect_lineage(type_name: str, qualified_name: str, direction: str = "BOTH") -> str:
    """Inspect upstream/downstream lineage for an Atlas entity.

    Falls back to relationshipAttributes when the lineage API errors.

    Args:
        type_name: Atlas entity type.
        qualified_name: Entity qualifiedName.
        direction: BOTH, INPUT, or OUTPUT.
    """
    client = _client()
    result = client.inspect_lineage(
        type_name=type_name,
        qualified_name=qualified_name,
        direction=direction.upper(),
    )
    return dumps(result)
