#!/bin/bash
# Zero-burn, zero-cross-region-egress GCP Cloud Run (Hong Kong asia-east2) deploy script.
#
# Builds & pushes the runtime container directly to Hong Kong Artifact Registry
# (`asia-east2-docker.pkg.dev`) rather than `gcloud run deploy --source`, deploys by
# immutable `@sha256:` image digest, and runs the service under a dedicated zero-role
# runtime service account (`hk-rules-runtime`).
#
# Usage:
#   GCP_PROJECT_ID="<your-gcp-project>" ./scripts/deploy_cloudrun_hk.sh [--stamp]
#   BUILD_MODE=cloudbuild GCP_PROJECT_ID="<your-gcp-project>" ./scripts/deploy_cloudrun_hk.sh

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

STAMP=0
for arg in "$@"; do
  case "$arg" in
    --stamp) STAMP=1 ;;
    -h|--help)
      sed -n '2,12p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown argument: $arg" >&2
      exit 2
      ;;
  esac
done

GCP_PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID in your environment before deploying}"
GCP_REGION="${GCP_REGION:-asia-east2}"
AR_REPO="${AR_REPO:-hk-rules-mcp}"
AR_KEEP_COUNT="${AR_KEEP_COUNT:-2}"
SERVICE_NAME="${SERVICE_NAME:-hk-rules-mcp}"
RUNTIME_SA_EMAIL="${RUNTIME_SA_EMAIL:-hk-rules-runtime@${GCP_PROJECT_ID}.iam.gserviceaccount.com}"
BUILD_MODE="${BUILD_MODE:-docker}"
MAX_INSTANCES="${MAX_INSTANCES:-2}"
RATE_LIMIT_RPM="${RATE_LIMIT_RPM:-60}"
IMAGE_TAG="${IMAGE_TAG:-$(git rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)}"
IMAGE_URI="${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/${AR_REPO}/${SERVICE_NAME}:${IMAGE_TAG}"

if ! [[ "$GCP_PROJECT_ID" =~ ^[a-z][a-z0-9-]{4,28}[a-z0-9]$ ]]; then
  echo "FAIL: Invalid GCP_PROJECT_ID '${GCP_PROJECT_ID}'." >&2
  exit 2
fi
if ! [[ "$AR_REPO" =~ ^[a-z]([a-z0-9-]{0,61}[a-z0-9])?$ ]]; then
  echo "FAIL: Invalid AR_REPO '${AR_REPO}'." >&2
  exit 2
fi
if ! [[ "$SERVICE_NAME" =~ ^[a-z]([a-z0-9-]{0,61}[a-z0-9])?$ ]]; then
  echo "FAIL: Invalid SERVICE_NAME '${SERVICE_NAME}'." >&2
  exit 2
fi
if ! [[ "$AR_KEEP_COUNT" =~ ^[1-9][0-9]?$ ]]; then
  echo "FAIL: AR_KEEP_COUNT must be 1..99 (got '${AR_KEEP_COUNT}')." >&2
  exit 2
fi
if ! [[ "$MAX_INSTANCES" =~ ^[1-9][0-9]{0,2}$ ]]; then
  echo "FAIL: MAX_INSTANCES must be 1..999 (got '${MAX_INSTANCES}')." >&2
  exit 2
fi
if ! [[ "$RATE_LIMIT_RPM" =~ ^[0-9]{1,6}$ ]]; then
  echo "FAIL: RATE_LIMIT_RPM must be an integer 0..999999 (got '${RATE_LIMIT_RPM}')." >&2
  exit 2
fi
if ! [[ "$IMAGE_TAG" =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$ ]]; then
  echo "FAIL: Invalid IMAGE_TAG '${IMAGE_TAG}'." >&2
  exit 2
fi
if [ -n "${HK_RULES_PUBLIC_URL:-}" ] && ! [[ "$HK_RULES_PUBLIC_URL" =~ ^https://[^,@[:space:]]+$ ]]; then
  echo "FAIL: Invalid HK_RULES_PUBLIC_URL '${HK_RULES_PUBLIC_URL}'." >&2
  exit 2
fi
if [ "$GCP_REGION" != "asia-east2" ] && [ "${ALLOW_NON_HK_REGION:-0}" != "1" ]; then
  echo "FAIL: Refusing non-HK region '${GCP_REGION}' to prevent cross-region egress. Set ALLOW_NON_HK_REGION=1 to override." >&2
  exit 1
fi

echo "[1/4] Running fast local integrity & schema gates..."
./scripts/check.sh --fast

echo "[2/4] Ensuring Artifact Registry repository exists in ${GCP_REGION}..."
if ! gcloud artifacts repositories describe "$AR_REPO" \
  --project="$GCP_PROJECT_ID" \
  --location="$GCP_REGION" \
  --quiet >/dev/null 2>&1; then
  gcloud artifacts repositories create "$AR_REPO" \
    --project="$GCP_PROJECT_ID" \
    --location="$GCP_REGION" \
    --repository-format=docker \
    --description="hk-rules-mcp container images (Hong Kong asia-east2)" \
    --quiet

  POLICY_FILE="$(mktemp)"
  trap 'rm -f "$POLICY_FILE"' EXIT
  cat >"$POLICY_FILE" <<EOF
[
  {
    "name": "delete-untagged-images",
    "action": { "type": "Delete" },
    "condition": {
      "tagState": "untagged",
      "olderThan": "1h"
    }
  },
  {
    "name": "delete-superseded-images",
    "action": { "type": "Delete" },
    "condition": {
      "tagState": "any",
      "olderThan": "1d"
    }
  },
  {
    "name": "keep-recent-${AR_KEEP_COUNT}",
    "action": { "type": "Keep" },
    "mostRecentVersions": {
      "keepCount": ${AR_KEEP_COUNT}
    }
  }
]
EOF
  gcloud artifacts repositories set-cleanup-policies "$AR_REPO" \
    --project="$GCP_PROJECT_ID" \
    --location="$GCP_REGION" \
    --policy="$POLICY_FILE" \
    --no-dry-run \
    --quiet
fi

echo "[3/4] Building & pushing ${IMAGE_URI} (mode=${BUILD_MODE}, region=${GCP_REGION})..."
case "$BUILD_MODE" in
  docker)
    gcloud auth configure-docker "${GCP_REGION}-docker.pkg.dev" --quiet
    docker build -t "$IMAGE_URI" "$REPO_DIR"
    docker push "$IMAGE_URI"
    DEPLOY_IMAGE="$(docker inspect --format='{{index .RepoDigests 0}}' "$IMAGE_URI")"
    test -n "$DEPLOY_IMAGE"
    ;;
  cloudbuild)
    gcloud builds submit "$REPO_DIR" \
      --project="$GCP_PROJECT_ID" \
      --region="$GCP_REGION" \
      --default-buckets-behavior=regional-user-owned-bucket \
      --tag="$IMAGE_URI" \
      --quiet
    DEPLOY_IMAGE="$(gcloud artifacts docker images describe "$IMAGE_URI" \
      --project="$GCP_PROJECT_ID" \
      --format='value(image_summary.fully_qualified_digest)' \
      --quiet)"
    ;;
  *)
    echo "FAIL: BUILD_MODE must be 'docker' or 'cloudbuild' (got '${BUILD_MODE}')." >&2
    exit 2
    ;;
esac
test -n "$DEPLOY_IMAGE"

ENV_VARS="HK_RULES_RATE_LIMIT_RPM=${RATE_LIMIT_RPM}@HK_RULES_TELEMETRY=1@HK_RULES_TRUST_XFF=1"
if [ -n "${HK_RULES_PUBLIC_URL:-}" ]; then
  ENV_VARS="${ENV_VARS}@HK_RULES_PUBLIC_URL=${HK_RULES_PUBLIC_URL}"
fi

echo "[4/4] Deploying ${SERVICE_NAME} to Cloud Run (${GCP_REGION}, runtime SA=${RUNTIME_SA_EMAIL})..."
gcloud run deploy "$SERVICE_NAME" \
  --project="$GCP_PROJECT_ID" \
  --region="$GCP_REGION" \
  --image="$DEPLOY_IMAGE" \
  --service-account="$RUNTIME_SA_EMAIL" \
  --min-instances=0 \
  --max-instances="$MAX_INSTANCES" \
  --cpu=1 \
  --memory=256Mi \
  --concurrency=80 \
  --cpu-throttling \
  --timeout=15s \
  --ingress=all \
  --set-env-vars="^@^${ENV_VARS}" \
  --allow-unauthenticated \
  --quiet

SERVICE_URL="$(gcloud run services describe "$SERVICE_NAME" \
  --project="$GCP_PROJECT_ID" \
  --region="$GCP_REGION" \
  --format='value(status.url)' \
  --quiet)"

MCP_URL="${SERVICE_URL%/}/mcp"

echo "Smoke-testing live Cloud Run endpoint (${MCP_URL})..."
curl -fsS "${SERVICE_URL%/}/health" >/dev/null
curl -fsS -X POST "$MCP_URL" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' >/dev/null
curl -fsS "${SERVICE_URL%/}/.well-known/mcp.json" >/dev/null
docs_code="$(curl -s -o /dev/null -w '%{http_code}' "${SERVICE_URL%/}/docs")"
test "$docs_code" = "404"

if [ "$STAMP" -eq 1 ]; then
  python3 scripts/stamp_registry_url.py "$MCP_URL"
fi

cat <<EOF

DEPLOYED SUCCESSFULLY (Region: ${GCP_REGION}, Digest: ${DEPLOY_IMAGE}):
  Streamable HTTP MCP URL : ${MCP_URL}
  Telemetry Summary (agg) : ${SERVICE_URL%/}/v1/telemetry/summary
  MCP Discovery Manifest  : ${SERVICE_URL%/}/.well-known/mcp.json

Publish to Official MCP Registry (one-time local GitHub OAuth login):
  python3 scripts/stamp_registry_url.py "${MCP_URL}"
  mcp-publisher login github
  mcp-publisher validate
  mcp-publisher publish
EOF
