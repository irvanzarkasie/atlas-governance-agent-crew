"""Atlas REST client for CDP Data Catalog / Apache Atlas."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

import requests
from requests.auth import HTTPBasicAuth

DEFAULT_ATLAS_BASE = (
    "https://irz-tstenv04-datalake-gateway.irz-tste.a465-9q4k.cloudera.site"
    "/irz-tstenv04-datalake/cdp-proxy-api/atlas/api/atlas"
)

MOCK_SEARCH_RESULTS = [
    {
        "typeName": "hive_table",
        "qualifiedName": "danantara_demo.bumn_portfolio@primary",
        "name": "bumn_portfolio",
        "displayText": "danantara_demo.bumn_portfolio",
        "description": "BUMN portfolio holdings (mock)",
    },
    {
        "typeName": "ml_model_build",
        "qualifiedName": "bumn-investment-scorer@danantara-portfolio-risk",
        "name": "bumn-investment-scorer",
        "displayText": "bumn-investment-scorer",
        "description": "Portfolio risk scoring model build (mock)",
    },
]

MOCK_ENTITY = {
    "entity": {
        "typeName": "hive_table",
        "attributes": {
            "qualifiedName": "danantara_demo.bumn_portfolio@primary",
            "name": "bumn_portfolio",
            "description": "BUMN portfolio holdings",
            "owner": "DE",
        },
        "relationshipAttributes": {
            "schema": [{"typeName": "hive_column", "displayText": "bumn_id"}],
            "inputToProcesses": [{"typeName": "hive_process", "displayText": "create bumn_portfolio"}],
        },
    }
}

MOCK_LINEAGE = {
    "baseEntityGuid": "mock-guid",
    "lineageDirection": "BOTH",
    "relations": [
        {"fromEntityId": "src", "toEntityId": "tgt", "relationshipId": "mock-rel"},
    ],
    "guidEntityMap": {
        "src": {"typeName": "hive_table", "displayText": "danantara_demo.investment_transactions@primary"},
        "tgt": {"typeName": "hive_table", "displayText": "danantara_demo.bumn_portfolio@primary"},
    },
}


@dataclass
class AtlasConfig:
    base_url: str
    username: str
    password: str
    mock_mode: bool = False
    verify_ssl: bool = False
    timeout: int = 120

    @classmethod
    def from_env(cls) -> AtlasConfig:
        mock = os.environ.get("ATLAS_MOCK_MODE", "").lower() in ("1", "true", "yes")
        return cls(
            base_url=os.environ.get("ATLAS_BASE_URL", DEFAULT_ATLAS_BASE).rstrip("/"),
            username=os.environ.get("CDP_WORKLOAD_USERNAME", ""),
            password=os.environ.get("CDP_WORKLOAD_PASSWORD", ""),
            mock_mode=mock,
        )

    def validate_live(self) -> None:
        if self.mock_mode:
            return
        missing = [k for k, v in [
            ("ATLAS_BASE_URL", self.base_url),
            ("CDP_WORKLOAD_USERNAME", self.username),
            ("CDP_WORKLOAD_PASSWORD", self.password),
        ] if not v]
        if missing:
            raise RuntimeError(
                f"Missing Atlas credentials: {', '.join(missing)}. "
                "Set env vars or ATLAS_MOCK_MODE=1 for offline tests."
            )


class AtlasClient:
    def __init__(self, config: AtlasConfig | None = None) -> None:
        self.config = config or AtlasConfig.from_env()
        self.config.validate_live()
        self._auth = HTTPBasicAuth(self.config.username, self.config.password)

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
    ) -> requests.Response:
        url = f"{self.config.base_url}{path}"
        return requests.request(
            method,
            url,
            auth=self._auth,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            params=params,
            json=body,
            verify=self.config.verify_ssl,
            timeout=self.config.timeout,
        )

    def search_assets(
        self,
        query: str,
        *,
        type_name: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> dict[str, Any]:
        if self.config.mock_mode:
            needle = query.casefold()
            matches = [
                e for e in MOCK_SEARCH_RESULTS
                if needle in e["displayText"].casefold()
                or needle in e.get("description", "").casefold()
                or not needle.strip()
            ]
            if not matches and needle.strip():
                matches = MOCK_SEARCH_RESULTS
            return {"query": query, "count": len(matches), "entities": matches[:limit]}

        dsl = query.strip()
        if type_name:
            payload: dict[str, Any] = {
                "typeName": type_name,
                "query": dsl or "*",
                "limit": limit,
                "offset": offset,
            }
        else:
            payload = {
                "query": dsl if dsl else "*",
                "limit": limit,
                "offset": offset,
            }

        resp = self._request("POST", "/v2/search/basic", body=payload)
        if resp.status_code >= 400:
            return {"error": resp.status_code, "message": resp.text[:500], "query": query}

        data = resp.json()
        entities = []
        for item in data.get("entities", []) or []:
            attrs = item.get("attributes") or {}
            entities.append({
                "guid": item.get("guid"),
                "typeName": item.get("typeName"),
                "qualifiedName": attrs.get("qualifiedName"),
                "name": attrs.get("name"),
                "displayText": item.get("displayText") or attrs.get("name"),
                "description": attrs.get("description"),
                "status": attrs.get("status"),
            })
        return {
            "query": query,
            "typeName": type_name,
            "count": data.get("approximateCount", len(entities)),
            "entities": entities,
        }

    def get_entity(
        self,
        *,
        type_name: str | None = None,
        qualified_name: str | None = None,
        guid: str | None = None,
    ) -> dict[str, Any]:
        if self.config.mock_mode:
            return self._summarize_entity(MOCK_ENTITY["entity"])

        if guid:
            resp = self._request("GET", f"/v2/entity/guid/{guid}")
        elif type_name and qualified_name:
            resp = self._request(
                "GET",
                f"/v2/entity/uniqueAttribute/type/{type_name}",
                params={"attr:qualifiedName": qualified_name},
            )
        else:
            return {"error": "Provide guid or (type_name + qualified_name)"}

        if resp.status_code >= 400:
            return {"error": resp.status_code, "message": resp.text[:500]}

        entity = resp.json().get("entity") or resp.json()
        return self._summarize_entity(entity)

    def inspect_lineage(
        self,
        *,
        type_name: str | None = None,
        qualified_name: str | None = None,
        guid: str | None = None,
        direction: str = "BOTH",
        depth: int = 3,
    ) -> dict[str, Any]:
        if self.config.mock_mode:
            return MOCK_LINEAGE

        if guid:
            path = f"/v2/lineage/{guid}"
        elif type_name and qualified_name:
            path = f"/v2/lineage/uniqueAttribute/type/{type_name}"
            params: dict[str, Any] = {
                "attr:qualifiedName": qualified_name,
                "direction": direction,
                "depth": depth,
            }
            resp = self._request("GET", path, params=params)
            if resp.status_code >= 400:
                return self._lineage_fallback(type_name, qualified_name, resp)
            return self._summarize_lineage(resp.json())
        else:
            return {"error": "Provide guid or (type_name + qualified_name)"}

        resp = self._request("GET", path, params={"direction": direction, "depth": depth})
        if resp.status_code >= 400:
            if type_name and qualified_name:
                return self._lineage_fallback(type_name, qualified_name, resp)
            return {"error": resp.status_code, "message": resp.text[:500]}
        return self._summarize_lineage(resp.json())

    def _lineage_fallback(
        self,
        type_name: str,
        qualified_name: str,
        failed_resp: requests.Response,
    ) -> dict[str, Any]:
        entity_payload = self.get_entity(type_name=type_name, qualified_name=qualified_name)
        if "error" in entity_payload:
            return {
                "error": failed_resp.status_code,
                "message": failed_resp.text[:300],
                "fallback": "relationshipAttributes unavailable",
            }
        rel = entity_payload.get("relationshipAttributes") or {}
        return {
            "source": "relationshipAttributes",
            "qualifiedName": qualified_name,
            "typeName": type_name,
            "upstream": _rel_list(rel.get("inputToProcesses") or rel.get("inputs")),
            "downstream": _rel_list(rel.get("outputFromProcesses") or rel.get("outputs")),
            "schema": _rel_list(rel.get("schema") or rel.get("columns")),
            "note": "Lineage API returned an error; showing entity relationships instead.",
        }

    @staticmethod
    def _summarize_entity(entity: dict[str, Any]) -> dict[str, Any]:
        attrs = entity.get("attributes") or {}
        rel = entity.get("relationshipAttributes") or {}
        return {
            "guid": entity.get("guid"),
            "typeName": entity.get("typeName"),
            "status": entity.get("status"),
            "attributes": {
                k: attrs.get(k)
                for k in (
                    "qualifiedName", "name", "description", "owner",
                    "createTime", "updateTime", "comment", "path",
                )
                if attrs.get(k) is not None
            },
            "classifications": [
                c.get("typeName") for c in (entity.get("classifications") or [])
            ],
            "relationshipAttributes": {
                key: _rel_list(val) for key, val in rel.items() if val
            },
        }

    @staticmethod
    def _summarize_lineage(data: dict[str, Any]) -> dict[str, Any]:
        guid_map = data.get("guidEntityMap") or {}
        nodes = []
        for guid, ent in guid_map.items():
            nodes.append({
                "guid": guid,
                "typeName": ent.get("typeName"),
                "displayText": ent.get("displayText"),
                "qualifiedName": (ent.get("attributes") or {}).get("qualifiedName"),
            })
        edges = []
        for rel in data.get("relations") or []:
            edges.append({
                "from": rel.get("fromEntityId"),
                "to": rel.get("toEntityId"),
                "relationshipId": rel.get("relationshipId"),
            })
        return {
            "baseEntityGuid": data.get("baseEntityGuid"),
            "direction": data.get("lineageDirection"),
            "nodes": nodes,
            "edges": edges,
            "nodeCount": len(nodes),
            "edgeCount": len(edges),
        }


def _rel_list(value: Any) -> list[dict[str, str | None]]:
    if not value:
        return []
    if isinstance(value, dict):
        value = [value]
    out: list[dict[str, str | None]] = []
    for item in value:
        if isinstance(item, dict):
            out.append({
                "typeName": item.get("typeName"),
                "displayText": item.get("displayText"),
                "qualifiedName": (item.get("uniqueAttributes") or {}).get("qualifiedName")
                or (item.get("attributes") or {}).get("qualifiedName"),
            })
    return out


def dumps(obj: Any) -> str:
    return json.dumps(obj, indent=2, default=str)
