# Atlas Governance Agent (CrewAI)

Natural-language interface for **searching**, **identifying**, and **inspecting** lakehouse asset metadata and lineage from the CDP **Apache Atlas** deployment on `irz-tstenv04`. Aligns with Danantara **TR-057** (governed NL access to catalog and lineage).

## Architecture

```text
User query
    │
    ▼
┌─────────────────────────┐
│ Atlas Catalog Searcher  │── search_atlas_assets
└───────────┬─────────────┘
            ▼
┌─────────────────────────┐
│ Metadata & Lineage      │── get_entity_details, inspect_lineage
│ Inspector               │
└───────────┬─────────────┘
            ▼
┌─────────────────────────┐
│ Governance Advisor      │── final NL answer (no tools)
└─────────────────────────┘
```

Atlas auth uses **HTTP Basic** via Knox `cdp-proxy-api` (same pattern as `scripts/tr054/bootstrap.py`).

## Quick start (local CrewAI)

```bash
cd crewai/atlas-governance-agent
python3.13 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env
# Edit CDP_WORKLOAD_USERNAME, CDP_WORKLOAD_PASSWORD, OPENAI_API_KEY

# Mock mode (no Atlas credentials)
python -m atlas_governance.main --mock "What tables hold BUMN portfolio data?"

# Live Atlas (irz-tstenv04)
python -m atlas_governance.main "Show lineage for bumn-investment-scorer model"
```

## Agent Studio deploy path

This project is structured for conversion with [crewai_to_agentstudio_conv](https://github.com/irvanzarkasie/crewai_to_agentstudio_conv):

| Path | Purpose |
|------|---------|
| `config/agents.yaml`, `config/tasks.yaml` | CrewAI agent/task definitions |
| `crew_specs/atlas_governance.yaml` | Crew spec for `crewai-to-collated` |
| `portable_tools/` | Source-of-truth ported Agent Studio tools (overlaid after Phase 0) |
| `artifact/` | CollatedInput deploy artifact + runtime tools |

### Build artifact

```bash
pip install -e /path/to/crewai_to_agentstudio_conv
chmod +x scripts/build_artifact.sh
./scripts/build_artifact.sh
```

Ported tools live under:

```text
artifact/studio-data/workflows/atlas_governance/tools/
├── search_atlas_assets/
├── get_entity_details/
└── inspect_lineage/
```

Configure **UserParameters** on the workbench (Atlas URL + workload credentials) — never commit secrets.

### Deploy to Cloudera AI Agent Studio

Follow the converter docs:

1. Push `artifact/` contents to a Git repo (repo root = artifact root).
2. `validate-artifact --root artifact`
3. `deploy-workflow` with workbench API key
4. Optional: `collated-to-template` → `import-workflow-template`

See [docs/PLATFORM_INTERACTION.md](https://github.com/irvanzarkasie/crewai_to_agentstudio_conv/blob/main/docs/PLATFORM_INTERACTION.md).

## Environment variables

| Variable | Description |
|----------|-------------|
| `ATLAS_BASE_URL` | Atlas REST base (default: irz-tstenv04 datalake gateway) |
| `CDP_WORKLOAD_USERNAME` | CDP workload user |
| `CDP_WORKLOAD_PASSWORD` | CDP workload password |
| `ATLAS_MOCK_MODE` | `1` for offline mock responses |
| `OPENAI_API_KEY` | LLM for CrewAI agents |

## Tests

```bash
pytest -v
```

## Related Danantara assets

- TR-054 bootstrap: `scripts/tr054/bootstrap.py` (Atlas glossary, custom entities)
- Governance responses: `docs/domain5-governance-requirement-responses.md` (TR-057, TR-059, TR-061)
