#!/usr/bin/env python3
"""Deploy workflow with Atlas tool user parameters and env credentials."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

DEFAULT_ATLAS_BASE = (
    "https://irz-tstenv04-datalake-gateway.irz-tste.a465-9q4k.cloudera.site"
    "/irz-tstenv04-datalake/cdp-proxy-api/atlas/api/atlas"
)


def _require_requests():
    try:
        import requests
    except ImportError:
        print("Install: pip install requests", file=sys.stderr)
        sys.exit(1)
    return requests


def atlas_user_params() -> dict[str, str]:
    return {
        "atlas_base_url": os.environ.get("ATLAS_BASE_URL", DEFAULT_ATLAS_BASE),
        "cdp_workload_username": os.environ.get("CDP_WORKLOAD_USERNAME", "izarkasie"),
        "cdp_workload_password": os.environ.get("CDP_WORKLOAD_PASSWORD", ""),
        "mock_mode": os.environ.get("ATLAS_MOCK_MODE", "false"),
    }


def apply_tool_config(config: dict, collated: dict) -> dict[str, dict[str, str]]:
    params = atlas_user_params()
    if not params["cdp_workload_password"]:
        print("Set CDP_WORKLOAD_PASSWORD before redeploying.", file=sys.stderr)
        sys.exit(1)

    tool_config: dict[str, dict[str, str]] = {}
    tool_user_parameters: dict[str, dict[str, dict[str, str]]] = {}
    for tool in collated.get("tool_instances", []):
        tool_id = tool["id"]
        tool_config[tool_id] = dict(params)
        tool_user_parameters[tool_id] = {"parameters": dict(params)}

    deployment_config = config.setdefault("deployment_config", {})
    deployment_config["tool_config"] = tool_config
    deployment_config.setdefault("environment", {}).update(
        {
            "ATLAS_BASE_URL": params["atlas_base_url"],
            "CDP_WORKLOAD_USERNAME": params["cdp_workload_username"],
            "CDP_WORKLOAD_PASSWORD": params["cdp_workload_password"],
        }
    )
    return tool_user_parameters


def deploy(
    config: dict,
    tool_user_parameters: dict[str, str],
    agent_studio_url: str,
    api_key: str,
    verify_tls: bool,
) -> dict:
    requests = _require_requests()
    generation_config = config.get("deployment_config", {}).get("generation_config", {})
    body = {
        "workflow_id": "",
        "env_variable_overrides": {},
        "tool_user_parameters": tool_user_parameters,
        "mcp_instance_env_vars": {},
        "bypass_authentication": False,
        "generation_config": json.dumps(generation_config),
        "deployment_payload": json.dumps(config),
    }
    endpoint = urljoin(agent_studio_url.rstrip("/") + "/", "api/grpc/deployWorkflow")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    resp = requests.post(endpoint, json=body, headers=headers, timeout=120, verify=verify_tls)
    resp.raise_for_status()
    return resp.json()


def list_deployed(agent_studio_url: str, api_key: str, verify_tls: bool) -> dict:
    requests = _require_requests()
    endpoint = urljoin(agent_studio_url.rstrip("/") + "/", "api/grpc/listDeployedWorkflows")
    headers = {"Authorization": f"Bearer {api_key}"}
    resp = requests.get(endpoint, headers=headers, timeout=60, verify=verify_tls)
    resp.raise_for_status()
    return resp.json()


def poll_kickoff(app_url: str, api_key: str, verify_tls: bool, query: str, polls: int = 12) -> None:
    requests = _require_requests()
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    kickoff = requests.post(
        app_url.rstrip("/") + "/api/workflow/kickoff",
        headers=headers,
        json={"inputs": {"user_input": query, "context": ""}},
        timeout=120,
        verify=verify_tls,
    )
    print("kickoff:", kickoff.status_code, kickoff.text[:300])
    if not kickoff.ok:
        return
    trace_id = kickoff.json().get("trace_id")
    if not trace_id:
        return
    for i in range(polls):
        time.sleep(10)
        events = requests.get(
            app_url.rstrip("/") + "/api/workflow/events",
            headers=headers,
            params={"trace_id": trace_id},
            timeout=60,
            verify=verify_tls,
        )
        payload = events.json() if events.ok else {}
        event_list = payload.get("events") or []
        print(f"poll {i}: {len(event_list)} events")
        if event_list:
            print(json.dumps(event_list[:3], indent=2)[:1500])
            types = {e.get("type") or e.get("event_type") for e in event_list}
            if "crew_kickoff_completed" in types:
                print("Workflow completed.")
                return


def main() -> int:
    parser = argparse.ArgumentParser(description="Redeploy with Atlas tool user parameters")
    parser.add_argument("--config", type=Path, default=Path("deployment-config.json"))
    parser.add_argument("--collated", type=Path, default=Path("collated_input.json"))
    parser.add_argument("--agent-studio-url", default=os.environ.get("AGENT_STUDIO_URL"))
    parser.add_argument("--api-key", default=os.environ.get("CDSW_APIV2_KEY"))
    parser.add_argument("--insecure", action="store_true")
    parser.add_argument("--wait", type=int, default=180)
    parser.add_argument("--test-kickoff", action="store_true")
    args = parser.parse_args()

    if not args.agent_studio_url or not args.api_key:
        print("Set AGENT_STUDIO_URL and CDSW_APIV2_KEY", file=sys.stderr)
        return 1

    config = json.loads(args.config.read_text(encoding="utf-8"))
    collated = json.loads(args.collated.read_text(encoding="utf-8"))
    github_url = os.environ.get("GITHUB_WORKFLOW_URL")
    if github_url:
        config.setdefault("workflow_target", {})["github_url"] = github_url

    tool_user_parameters = apply_tool_config(config, collated)
    verify = not args.insecure

    print(f"Deploying with tool params for {len(tool_user_parameters)} tools")
    print(f"GitHub: {config.get('workflow_target', {}).get('github_url')}")

    requests = _require_requests()
    try:
        result = deploy(config, tool_user_parameters, args.agent_studio_url, args.api_key, verify)
        print(json.dumps(result, indent=2))
    except requests.HTTPError as exc:
        print(f"Deploy failed: {exc}", file=sys.stderr)
        if exc.response is not None:
            print(exc.response.text, file=sys.stderr)
        return 1

    if args.wait > 0:
        print(f"Waiting {args.wait}s for deployment...")
        time.sleep(args.wait)
        listed = list_deployed(args.agent_studio_url, args.api_key, verify)
        workflows = listed.get("deployed_workflows", [])
        atlas = [w for w in workflows if w.get("workflow_name") == config["workflow_target"]["workflow_name"]]
        atlas.sort(key=lambda w: w.get("created_at", ""), reverse=True)
        if atlas:
            latest = atlas[0]
            print(
                latest.get("deployed_workflow_name"),
                latest.get("application_status"),
                latest.get("application_url"),
            )
            if args.test_kickoff and latest.get("application_url"):
                poll_kickoff(latest["application_url"], args.api_key, verify, "List danantara hive tables")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
