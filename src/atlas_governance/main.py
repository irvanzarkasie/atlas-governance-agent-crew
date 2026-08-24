"""CLI entry point for Atlas governance CrewAI workflow."""

from __future__ import annotations

import argparse
import os
import sys

from dotenv import load_dotenv

from atlas_governance.crew import build_crew


def run(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Natural-language Atlas metadata & lineage search (CrewAI)",
    )
    parser.add_argument("query", nargs="?", help="Governance question in natural language")
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Use bundled mock Atlas responses (sets ATLAS_MOCK_MODE=1)",
    )
    args = parser.parse_args(argv)

    if args.mock:
        os.environ["ATLAS_MOCK_MODE"] = "1"

    query = args.query or os.environ.get("ATLAS_GOVERNANCE_QUERY")
    if not query:
        parser.error("Provide a query argument or set ATLAS_GOVERNANCE_QUERY")

    crew = build_crew()
    result = crew.kickoff(
        inputs={"user_input": query, "query": query, "context": ""},
    )
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(run())
