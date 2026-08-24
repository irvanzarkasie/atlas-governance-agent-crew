#!/usr/bin/env python3
"""Replace Phase-0 random LLM UUIDs with workbench-registered model IDs."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import requests


def fetch_workbench_models(agent_studio_url: str, api_key: str, *, insecure: bool) -> dict[str, str]:
    url = f"{agent_studio_url.rstrip('/')}/api/grpc/listModels"
    resp = requests.get(
        url,
        headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
        timeout=60,
        verify=not insecure,
    )
    resp.raise_for_status()
    by_name = {}
    for m in resp.json().get("model_details", []):
        by_name[m["model_name"]] = m["model_id"]
    return by_name


def patch_collated(collated_path: Path, model_name: str, workbench_model_id: str) -> None:
    data = json.loads(collated_path.read_text(encoding="utf-8"))
    old_id = data.get("default_language_model_id")
    if old_id == workbench_model_id:
        print(f"LLM id already patched ({model_name} -> {workbench_model_id})")
        return

    data["default_language_model_id"] = workbench_model_id
    for entry in data.get("language_models", []):
        if entry.get("model_name") == model_name or entry.get("model_id") == old_id:
            entry["model_id"] = workbench_model_id
            entry["model_name"] = model_name

    for agent in data.get("agents", []):
        if agent.get("llm_provider_model_id") == old_id:
            agent["llm_provider_model_id"] = workbench_model_id

    if data.get("workflow", {}).get("llm_provider_model_id") == old_id:
        data["workflow"]["llm_provider_model_id"] = workbench_model_id

    collated_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"Patched {collated_path.name}: {old_id} -> {workbench_model_id} ({model_name})")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("collated", type=Path, nargs="+")
    parser.add_argument("--model-name", default=os.environ.get("WORKBENCH_LLM_NAME", "agentstudiomodel"))
    parser.add_argument("--agent-studio-url", default=os.environ.get("AGENT_STUDIO_URL"))
    parser.add_argument("--api-key", default=os.environ.get("CDSW_APIV2_KEY"))
    parser.add_argument("--insecure", action="store_true")
    args = parser.parse_args()

    if not args.agent_studio_url or not args.api_key:
        print("Skip LLM patch: set AGENT_STUDIO_URL and CDSW_APIV2_KEY", file=sys.stderr)
        return 0

    models = fetch_workbench_models(args.agent_studio_url, args.api_key, insecure=args.insecure)
    if args.model_name not in models:
        print(f"Model '{args.model_name}' not on workbench. Available: {list(models)}", file=sys.stderr)
        return 1

    wb_id = models[args.model_name]
    for path in args.collated:
        patch_collated(path.resolve(), args.model_name, wb_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
