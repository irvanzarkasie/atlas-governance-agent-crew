#!/usr/bin/env bash
# Deploy Atlas Governance Agent to Cloudera AI Agent Studio (irz-tstenv04).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
source .venv/bin/activate

# Workbench / Agent Studio (subdomain app URL — NOT /agent-studio on main host)
export CAI_WORKBENCH_HOST="${CAI_WORKBENCH_HOST:-https://ml-efc1807b-a66.irz-tste.a465-9q4k.cloudera.site}"
export AGENT_STUDIO_URL="${AGENT_STUDIO_URL:-https://cai-agent-studio-22f3fc.ml-efc1807b-a66.irz-tste.a465-9q4k.cloudera.site}"
export CAI_PROJECT_ID="${CAI_PROJECT_ID:-vred-wglv-b1nz-gu8t}"

: "${CDSW_APIV2_KEY:?Set CDSW_APIV2_KEY (Workbench API v2 key)}"

./scripts/build_artifact.sh

mkdir -p dist
collated-to-template \
  --collated artifact/collated_input.json \
  --artifact-root artifact \
  --output dist/atlas_governance_template.zip

echo "== Import template to Agent Studio =="
import-workflow-template \
  --zip dist/atlas_governance_template.zip \
  --remote-name atlas_governance_template.zip \
  --project-id "$CAI_PROJECT_ID" \
  --insecure

if [[ -n "${GITHUB_WORKFLOW_URL:-}" ]]; then
  echo "== GitHub deploy (production endpoint) =="
  : "${CDP_WORKLOAD_PASSWORD:?Set CDP_WORKLOAD_PASSWORD for Atlas tool user parameters}"
  python scripts/redeploy_with_tool_params.py \
    --config deployment-config.json \
    --collated artifact/collated_input.json \
    --agent-studio-url "$AGENT_STUDIO_URL" \
    --api-key "$CDSW_APIV2_KEY" \
    --wait 180 \
    --test-kickoff \
    --insecure
else
  cat <<EOF

Template imported. Finish in Agent Studio UI:
  ${CAI_WORKBENCH_HOST}/izarkasie/agent-studio-izarkasie/
  → Workflows → Templates → "Atlas Governance Agent Crew" → Create workflow → Deploy

For GitHub deploy (HA application endpoint):
  1. Push artifact/ to a Git repo root (see README)
  2. export GITHUB_WORKFLOW_URL=https://github.com/you/danantara-atlas-governance-agent.git
  3. Re-run this script

Configure tool User Parameters (all 3 Atlas tools):
  - atlas_base_url (default: irz-tstenv04 datalake Atlas Knox URL)
  - cdp_workload_username / cdp_workload_password

EOF
fi
