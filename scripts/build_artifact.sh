#!/usr/bin/env bash
# Regenerate CollatedInput (Phase 0) then re-apply ported Atlas tool implementations.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ARTIFACT="$ROOT/artifact"
PORTED="$ROOT/portable_tools"

if command -v crewai-to-collated >/dev/null 2>&1; then
  crewai-to-collated \
    --config-dir "$ROOT/config" \
    --crew-spec "$ROOT/crew_specs/atlas_governance.yaml" \
    -o "$ARTIFACT"
  echo "CollatedInput regenerated."
else
  echo "crewai-to-collated not installed — skipping Phase 0."
fi

# Phase 1: overlay ported tools (crewai-to-collated writes stubs)
rsync -a "$PORTED/" "$ARTIFACT/studio-data/workflows/atlas_governance/"

# Agent Studio runs each tool from an isolated /tool/ directory — bundle atlas_client locally.
ATLAS_LIB="$PORTED/lib/atlas_client.py"
for tool_dir in "$ARTIFACT/studio-data/workflows/atlas_governance/tools/"*/; do
  cp "$ATLAS_LIB" "$tool_dir/atlas_client.py"
done

if command -v validate-artifact >/dev/null 2>&1; then
  validate-artifact --root "$ARTIFACT"
fi

# Register Atlas UserParameters in tool_metadata (required for deploy-time tool config).
python "$ROOT/scripts/patch_tool_user_params.py" "$ARTIFACT/collated_input.json"

# Patch random Phase-0 LLM UUIDs with workbench-registered model IDs (fixes agent stall).
if [[ -n "${AGENT_STUDIO_URL:-}" && -n "${CDSW_APIV2_KEY:-}" ]]; then
  PATCH_ARGS=(--insecure)
  python "$ROOT/scripts/patch_workbench_llm_ids.py" "${PATCH_ARGS[@]}" "$ARTIFACT/collated_input.json"
fi

python "$ARTIFACT/studio-data/workflows/atlas_governance/tools/search_atlas_assets/tool.py" \
  --user-params '{"mock_mode": true}' \
  --tool-params '{"query":"bumn_portfolio"}'

python "$ARTIFACT/studio-data/workflows/atlas_governance/tools/get_entity_details/tool.py" \
  --user-params '{"mock_mode": true}' \
  --tool-params '{"type_name":"hive_table","qualified_name":"danantara_demo.bumn_portfolio@primary"}'

python "$ARTIFACT/studio-data/workflows/atlas_governance/tools/inspect_lineage/tool.py" \
  --user-params '{"mock_mode": true}' \
  --tool-params '{"type_name":"hive_table","qualified_name":"danantara_demo.bumn_portfolio@primary"}'

# Agent Studio GitHub deploy clones repo root — mirror artifact layout there.
cp "$ARTIFACT/workflow.yaml" "$ARTIFACT/collated_input.json" "$ROOT/"
rsync -a --delete --exclude '__pycache__' \
  "$ARTIFACT/studio-data/" "$ROOT/studio-data/"

echo "Artifact ready at $ARTIFACT (mirrored to repo root for GitHub deploy)"
