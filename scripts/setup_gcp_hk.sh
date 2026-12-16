#!/bin/bash
# One-time idempotent GCP Hong Kong (asia-east2) setup for zero-egress Cloud Run + GitHub Actions OIDC.
#
# Configures least-privilege resources:
#   1. Required APIs (run, artifactregistry, iamcredentials)
#   2. Artifact Registry Docker repository in asia-east2 with a strict cleanup policy
#      (retains only 2 most recent versions; prunes untagged >1h and superseded >1d)
#   3. Dedicated zero-role runtime SA (hk-rules-runtime) for Cloud Run
#   4. Workload Identity Federation (OIDC) scoped strictly to this repo AND refs/heads/main
#   5. Resource-scoped deployer SA (hk-rules-deployer) bound only to this AR repo, runtime SA, and Cloud Run service
#
# Usage:
#   GCP_PROJECT_ID="<your-gcp-project>" ./scripts/setup_gcp_hk.sh

set -euo pipefail

GCP_PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID before running setup}"
GCP_REGION="${GCP_REGION:-asia-east2}"
GITHUB_REPO="${GITHUB_REPO:-DUCKJAIII/hk-rules-mcp}"
GITHUB_REPO_ID="${GITHUB_REPO_ID:-}"
GITHUB_ENVIRONMENT="${GITHUB_ENVIRONMENT:-}"
AR_REPO="${AR_REPO:-hk-rules-mcp}"
SERVICE_NAME="${SERVICE_NAME:-hk-rules-mcp}"
AR_KEEP_COUNT="${AR_KEEP_COUNT:-2}"
WIF_POOL="${WIF_POOL:-github-actions}"
WIF_PROVIDER="${WIF_PROVIDER:-github-oidc}"
DEPLOY_SA_NAME="${DEPLOY_SA_NAME:-hk-rules-deployer}"
RUNTIME_SA_NAME="${RUNTIME_SA_NAME:-hk-rules-runtime}"
DEPLOY_SA_EMAIL="${DEPLOY_SA_NAME}@${GCP_PROJECT_ID}.iam.gserviceaccount.com"
RUNTIME_SA_EMAIL="${RUNTIME_SA_NAME}@${GCP_PROJECT_ID}.iam.gserviceaccount.com"

if ! [[ "$GCP_PROJECT_ID" =~ ^[a-z][a-z0-9-]{4,28}[a-z0-9]$ ]]; then
  echo "FAIL: Invalid GCP_PROJECT_ID '${GCP_PROJECT_ID}'." >&2
  exit 2
fi
if ! [[ "$GITHUB_REPO" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]]; then
  echo "FAIL: Invalid GITHUB_REPO '${GITHUB_REPO}'." >&2
  exit 2
fi
if [ -n "$GITHUB_REPO_ID" ] && ! [[ "$GITHUB_REPO_ID" =~ ^[0-9]+$ ]]; then
  echo "FAIL: Invalid GITHUB_REPO_ID '${GITHUB_REPO_ID}'." >&2
  exit 2
fi
if [ -n "$GITHUB_ENVIRONMENT" ] && ! [[ "$GITHUB_ENVIRONMENT" =~ ^[A-Za-z0-9_.-]+$ ]]; then
  echo "FAIL: Invalid GITHUB_ENVIRONMENT '${GITHUB_ENVIRONMENT}'." >&2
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
if ! [[ "$WIF_POOL" =~ ^[a-z][a-z0-9-]{2,30}[a-z0-9]$ ]]; then
  echo "FAIL: Invalid WIF_POOL '${WIF_POOL}'." >&2
  exit 2
fi
if ! [[ "$WIF_PROVIDER" =~ ^[a-z][a-z0-9-]{2,30}[a-z0-9]$ ]]; then
  echo "FAIL: Invalid WIF_PROVIDER '${WIF_PROVIDER}'." >&2
  exit 2
fi
if ! [[ "$DEPLOY_SA_NAME" =~ ^[a-z][a-z0-9-]{4,28}[a-z0-9]$ ]]; then
  echo "FAIL: Invalid DEPLOY_SA_NAME '${DEPLOY_SA_NAME}'." >&2
  exit 2
fi
if ! [[ "$RUNTIME_SA_NAME" =~ ^[a-z][a-z0-9-]{4,28}[a-z0-9]$ ]]; then
  echo "FAIL: Invalid RUNTIME_SA_NAME '${RUNTIME_SA_NAME}'." >&2
  exit 2
fi
if ! [[ "$AR_KEEP_COUNT" =~ ^[1-9][0-9]?$ ]]; then
  echo "FAIL: AR_KEEP_COUNT must be 1..99 (got '${AR_KEEP_COUNT}')." >&2
  exit 2
fi
if [ "$GCP_REGION" != "asia-east2" ] && [ "${ALLOW_NON_HK_REGION:-0}" != "1" ]; then
  echo "FAIL: Refusing non-HK region '${GCP_REGION}'. Set ALLOW_NON_HK_REGION=1 to override." >&2
  exit 1
fi

echo "[1/6] Enabling required GCP APIs on ${GCP_PROJECT_ID}..."
gcloud services enable \
  run.googleapis.com \
  artifactregistry.googleapis.com \
  iamcredentials.googleapis.com \
  --project="$GCP_PROJECT_ID" \
  --quiet

echo "[2/6] Creating Artifact Registry Docker repo '${AR_REPO}' in ${GCP_REGION}..."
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
fi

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

echo "[3/6] Applying Artifact Registry cleanup policy (keep ${AR_KEEP_COUNT} most recent, prune untagged >1h, superseded >1d)..."
gcloud artifacts repositories set-cleanup-policies "$AR_REPO" \
  --project="$GCP_PROJECT_ID" \
  --location="$GCP_REGION" \
  --policy="$POLICY_FILE" \
  --no-dry-run \
  --quiet

echo "[4/6] Creating zero-role Cloud Run runtime SA '${RUNTIME_SA_EMAIL}'..."
if ! gcloud iam service-accounts describe "$RUNTIME_SA_EMAIL" \
  --project="$GCP_PROJECT_ID" \
  --quiet >/dev/null 2>&1; then
  gcloud iam service-accounts create "$RUNTIME_SA_NAME" \
    --project="$GCP_PROJECT_ID" \
    --display-name="hk-rules-mcp Zero-Role Runtime" \
    --quiet
fi

echo "[5/6] Configuring GitHub Actions Workload Identity Federation (${GITHUB_REPO} @ main)..."
if ! gcloud iam workload-identity-pools describe "$WIF_POOL" \
  --project="$GCP_PROJECT_ID" \
  --location=global \
  --quiet >/dev/null 2>&1; then
  gcloud iam workload-identity-pools create "$WIF_POOL" \
    --project="$GCP_PROJECT_ID" \
    --location=global \
    --display-name="GitHub Actions" \
    --quiet
fi

ATTRIBUTE_MAPPING="google.subject=assertion.sub,attribute.actor=assertion.actor,attribute.repository=assertion.repository,attribute.repository_owner=assertion.repository_owner,attribute.ref=assertion.ref"
ATTRIBUTE_CONDITION="assertion.repository == '${GITHUB_REPO}' && assertion.ref == 'refs/heads/main'"
if [ -n "$GITHUB_REPO_ID" ]; then
  ATTRIBUTE_MAPPING="${ATTRIBUTE_MAPPING},attribute.repository_id=assertion.repository_id"
  ATTRIBUTE_CONDITION="${ATTRIBUTE_CONDITION} && assertion.repository_id == '${GITHUB_REPO_ID}'"
fi
if [ -n "$GITHUB_ENVIRONMENT" ]; then
  ATTRIBUTE_MAPPING="${ATTRIBUTE_MAPPING},attribute.environment=assertion.environment"
  ATTRIBUTE_CONDITION="${ATTRIBUTE_CONDITION} && assertion.environment == '${GITHUB_ENVIRONMENT}'"
fi

if ! gcloud iam workload-identity-pools providers describe "$WIF_PROVIDER" \
  --project="$GCP_PROJECT_ID" \
  --location=global \
  --workload-identity-pool="$WIF_POOL" \
  --quiet >/dev/null 2>&1; then
  gcloud iam workload-identity-pools providers create-oidc "$WIF_PROVIDER" \
    --project="$GCP_PROJECT_ID" \
    --location=global \
    --workload-identity-pool="$WIF_POOL" \
    --display-name="GitHub OIDC" \
    --issuer-uri="https://token.actions.githubusercontent.com" \
    --attribute-mapping="$ATTRIBUTE_MAPPING" \
    --attribute-condition="$ATTRIBUTE_CONDITION" \
    --quiet
else
  gcloud iam workload-identity-pools providers update-oidc "$WIF_PROVIDER" \
    --project="$GCP_PROJECT_ID" \
    --location=global \
    --workload-identity-pool="$WIF_POOL" \
    --display-name="GitHub OIDC" \
    --issuer-uri="https://token.actions.githubusercontent.com" \
    --attribute-mapping="$ATTRIBUTE_MAPPING" \
    --attribute-condition="$ATTRIBUTE_CONDITION" \
    --quiet
fi

echo "[6/6] Configuring resource-scoped deployer SA '${DEPLOY_SA_EMAIL}'..."
if ! gcloud iam service-accounts describe "$DEPLOY_SA_EMAIL" \
  --project="$GCP_PROJECT_ID" \
  --quiet >/dev/null 2>&1; then
  gcloud iam service-accounts create "$DEPLOY_SA_NAME" \
    --project="$GCP_PROJECT_ID" \
    --display-name="hk-rules-mcp CI Deployer" \
    --quiet
fi

gcloud artifacts repositories add-iam-policy-binding "$AR_REPO" \
  --project="$GCP_PROJECT_ID" \
  --location="$GCP_REGION" \
  --member="serviceAccount:${DEPLOY_SA_EMAIL}" \
  --role="roles/artifactregistry.writer" \
  --quiet >/dev/null

gcloud iam service-accounts add-iam-policy-binding "$RUNTIME_SA_EMAIL" \
  --project="$GCP_PROJECT_ID" \
  --member="serviceAccount:${DEPLOY_SA_EMAIL}" \
  --role="roles/iam.serviceAccountUser" \
  --quiet >/dev/null

if gcloud run services describe "$SERVICE_NAME" \
  --project="$GCP_PROJECT_ID" \
  --region="$GCP_REGION" \
  --quiet >/dev/null 2>&1; then
  gcloud run services add-iam-policy-binding "$SERVICE_NAME" \
    --project="$GCP_PROJECT_ID" \
    --region="$GCP_REGION" \
    --member="serviceAccount:${DEPLOY_SA_EMAIL}" \
    --role="roles/run.developer" \
    --quiet >/dev/null
else
  echo "Note: Run one initial admin deploy (or ./scripts/deploy_cloudrun_hk.sh) so '${SERVICE_NAME}' exists, then re-run this script to bind service-scoped roles/run.developer."
fi

PROJECT_NUMBER="$(gcloud projects describe "$GCP_PROJECT_ID" --format='value(projectNumber)' --quiet)"
WIF_PROVIDER_FULL="$(gcloud iam workload-identity-pools providers describe "$WIF_PROVIDER" \
  --project="$GCP_PROJECT_ID" \
  --location=global \
  --workload-identity-pool="$WIF_POOL" \
  --format='value(name)' \
  --quiet)"

gcloud iam service-accounts add-iam-policy-binding "$DEPLOY_SA_EMAIL" \
  --project="$GCP_PROJECT_ID" \
  --member="principalSet://iam.googleapis.com/projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${WIF_POOL}/attribute.repository/${GITHUB_REPO}" \
  --role="roles/iam.workloadIdentityUser" \
  --quiet >/dev/null

cat <<EOF

GCP HK (asia-east2) SETUP COMPLETE.
Configure these GitHub repository variables (Settings -> Secrets and variables -> Actions -> Variables):

  GCP_PROJECT_ID   = ${GCP_PROJECT_ID}
  GCP_WIF_PROVIDER = ${WIF_PROVIDER_FULL}
  GCP_DEPLOY_SA    = ${DEPLOY_SA_EMAIL}
  GCP_RUNTIME_SA   = ${RUNTIME_SA_EMAIL}

Or set them with GitHub CLI:
  gh variable set GCP_PROJECT_ID --body "${GCP_PROJECT_ID}"
  gh variable set GCP_WIF_PROVIDER --body "${WIF_PROVIDER_FULL}"
  gh variable set GCP_DEPLOY_SA --body "${DEPLOY_SA_EMAIL}"
  gh variable set GCP_RUNTIME_SA --body "${GCP_RUNTIME_SA}"
EOF
