"""CrewAI crew factory for Atlas governance workflow."""

from __future__ import annotations

from pathlib import Path

import yaml
from crewai import Agent, Crew, Process, Task

from atlas_governance.tools import get_entity_details, inspect_lineage, search_atlas_assets

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


def _load_yaml(name: str) -> dict:
    with (CONFIG_DIR / name).open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_crew() -> Crew:
    agents_cfg = _load_yaml("agents.yaml")
    tasks_cfg = _load_yaml("tasks.yaml")

    catalog_searcher = Agent(
        config=agents_cfg["atlas_catalog_searcher"],
        tools=[search_atlas_assets],
        verbose=True,
    )
    metadata_inspector = Agent(
        config=agents_cfg["atlas_metadata_inspector"],
        tools=[get_entity_details, inspect_lineage],
        verbose=True,
    )
    advisor = Agent(
        config=agents_cfg["governance_advisor"],
        tools=[],
        verbose=True,
    )

    search_task = Task(
        config=tasks_cfg["search_assets_task"],
        agent=catalog_searcher,
    )
    inspect_task = Task(
        config=tasks_cfg["inspect_metadata_task"],
        agent=metadata_inspector,
        context=[search_task],
    )
    answer_task = Task(
        config=tasks_cfg["compose_answer_task"],
        agent=advisor,
        context=[search_task, inspect_task],
    )

    return Crew(
        agents=[catalog_searcher, metadata_inspector, advisor],
        tasks=[search_task, inspect_task, answer_task],
        process=Process.sequential,
        verbose=True,
    )
