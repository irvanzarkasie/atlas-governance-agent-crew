"""Shared Atlas client for Agent Studio tools (runtime copy)."""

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


def _coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes")
    return bool(value)


@dataclass
class AtlasSettings:
    base_url: str
    username: str
    password: str
    mock_mode: bool = False

    @classmethod
    def from_user_params(cls, config: Any) -> AtlasSettings:
        mock = _coerce_bool(getattr(config, "mock_mode", False)) or os.environ.get(
            "ATLAS_MOCK_MODE", ""
        ) in ("1", "true", "yes")
        return cls(
            base_url=(
                getattr(config, "atlas_base_url", None)
                or os.environ.get("ATLAS_BASE_URL")
                or DEFAULT_ATLAS_BASE
            ).rstrip("/"),
            username=getattr(config, "cdp_workload_username", None)
            or os.environ.get("CDP_WORKLOAD_USERNAME", ""),
            password=getattr(config, "cdp_workload_password", None)
            or os.environ.get("CDP_WORKLOAD_PASSWORD", ""),
            mock_mode=mock,
        )

    def validate_live(self) -> None:
        if self.mock_mode:
            return
        missing = [
            name
            for name, value in [
                ("atlas_base_url", self.base_url),
                ("cdp_workload_username", self.username),
                ("cdp_workload_password", self.password),
            ]
            if not value
        ]
        if missing:
            raise ValueError(
                "Missing Atlas tool User Parameters: "
                + ", ".join(missing)
                + ". Configure them on the tool in Agent Studio."
            )


class AtlasClient:
    def __init__(self, settings: AtlasSettings) -> None:
        self.settings = settings
        self.settings.validate_live()
        self._auth = HTTPBasicAuth(settings.username, settings.password)

    def _request(self, method: str, path: str, *, params=None, body=None) -> requests.Response:
        return requests.request(
            method,
            f"{self.settings.base_url}{path}",
            auth=self._auth,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            params=params,
            json=body,
            verify=False,
            timeout=120,
        )

    def search_assets(self, query: str, type_name: str | None = None, limit: int = 25) -> dict[str, Any]:
        if self.settings.mock_mode:
            return {
                "query": query,
                "count": 1,
                "entities": [
                    {
                        "typeName": "hive_table",
                        "qualifiedName": "danantara_demo.bumn_portfolio@cm",
                        "name": "bumn_portfolio",
                    }
                ],
            }

        dsl = (query or "").strip()
        if type_name:
            payload: dict[str, Any] = {
                "typeName": type_name,
                "query": dsl or "*",
                "limit": limit,
            }
        else:
            payload = {"query": dsl if dsl else "*", "limit": limit}

        resp = self._request("POST", "/v2/search/basic", body=payload)
        if resp.status_code >= 400:
            return {"error": resp.status_code, "message": resp.text[:500], "query": query}

        data = resp.json()
        entities = []
        for item in data.get("entities") or []:
            attrs = item.get("attributes") or {}
            entities.append(
                {
                    "guid": item.get("guid"),
                    "typeName": item.get("typeName"),
                    "qualifiedName": attrs.get("qualifiedName"),
                    "name": attrs.get("name"),
                    "displayText": item.get("displayText") or attrs.get("name"),
                }
            )
        return {
            "query": query,
            "typeName": type_name,
            "count": data.get("approximateCount", len(entities)),
            "entities": entities,
        }

    def get_entity(self, type_name: str, qualified_name: str) -> dict[str, Any]:
        if self.settings.mock_mode:
            return {"typeName": type_name, "qualifiedName": qualified_name, "mock": True}
        resp = self._request(
            "GET",
            f"/v2/entity/uniqueAttribute/type/{type_name}",
            params={"attr:qualifiedName": qualified_name},
        )
        if resp.status_code >= 400:
            return {"error": resp.status_code, "message": resp.text[:500]}
        ent = resp.json().get("entity") or resp.json()
        attrs = ent.get("attributes") or {}
        return {
            "typeName": ent.get("typeName"),
            "attributes": attrs,
            "relationshipAttributes": ent.get("relationshipAttributes") or {},
        }

    def inspect_lineage(self, type_name: str, qualified_name: str, direction: str = "BOTH") -> dict[str, Any]:
        if self.settings.mock_mode:
            return {"qualifiedName": qualified_name, "nodes": [], "mock": True}
        resp = self._request(
            "GET",
            f"/v2/lineage/uniqueAttribute/type/{type_name}",
            params={"attr:qualifiedName": qualified_name, "direction": direction, "depth": 3},
        )
        if resp.status_code >= 400:
            entity = self.get_entity(type_name, qualified_name)
            rel = entity.get("relationshipAttributes") or {}
            return {"source": "relationshipAttributes", "relationshipAttributes": rel}
        data = resp.json()
        guid_map = data.get("guidEntityMap") or {}
        return {
            "nodes": [
                {"guid": g, "typeName": e.get("typeName"), "displayText": e.get("displayText")}
                for g, e in guid_map.items()
            ],
            "edgeCount": len(data.get("relations") or []),
        }


def dumps(obj: Any) -> str:
    return json.dumps(obj, indent=2, default=str)
