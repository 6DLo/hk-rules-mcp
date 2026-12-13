#!/bin/bash
# One-time idempotent GCP Hong Kong (asia-east2) setup for zero-egress Cloud Run + GitHub Actions OIDC.
#
# Configures:
#   1. Required APIs (run, artifactregistry, iamcredentials)
#   2. Artifact Registry Docker repository in asia-east2 with a strict cleanup policy
#      (retains only 2 most recent versions; prunes untagged >1h and superseded >1d
#       so storage stays well inside the 0.5 GiB Artifact Registry free tier)
#   3. Workload Identity Federation (OIDC) pool/provider scoped strictly to this GitHub repo
#   4. Least-privilege deployer service account (no long-lived JSON keys)
#
# Usage:
#   GCP_PROJECT_ID="<your-gcp-project>" ./scripts/setup_gcp_hk.sh

set -euo pipefail

GCP_PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID before running setup}"
GCP_REGION="${GCP_REGION:-asia-east2}"
GITHUB_REPO="${GITHUB_REPO:-DUCKJAIII/hk-rules-mcp}"
AR_REPO="${AR_REPO:-hk-rules-mcp}"
AR_KEEP_COUNT="${AR_KEEP_COUNT:-2}"
WIF_POOL="${WIF_POOL:-github-actions-hk}"
WIF_PROVIDER="${WIF_PROVIDER:-github-oidc}"
DEPLOY_SA_NAME="${DEPLOY_SA_NAME:-hk-rules-deployer}"
DEPLOY_SA_EMAIL="${DEPLOY_SA_NAME}@${GCP_PROJECT_ID}.iam.gserviceaccount.com"

if [ "$GCP_REGION" != "asia-east2" ] && [ "${ALLOW_NON_HK_REGION:-0}" != "1" ]; then
  echo "FAIL: Refusing non-HK region '${GCP_REGION}'. Set ALLOW_NON_HK_REGION=1 to override." >&2
  exit 1
fi

echo "[1/5] Enabling required GCP APIs on ${GCP_PROJECT_ID}..."
gcloud services enable \
  run.googleapis.com \
  artifactregistry.googleapis.com \
  iamcredentials.googleapis.com \
  --project="$GCP_PROJECT_ID" \
  --quiet

echo "[2/5] Creating Artifact Registry Docker repo '${AR_REPO}' in ${GCP_REGION}..."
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

echo "[3/5] Applying Artifact Registry cleanup policy (keep ${AR_KEEP_COUNT} most recent, prune untagged >1h, superseded >1d)..."
gcloud artifacts repositories set-cleanup-policies "$AR_REPO" \
  --project="$GCP_PROJECT_ID" \
  --location="$GCP_REGION" \
  --policy="$POLICY_FILE" \
  --no-dry-run \
  --quiet

echo "[4/5] Configuring GitHub Actions Workload Identity Federation (${GITHUB_REPO})..."
if ! gcloud iam workload-identity-pools describe "$WIF_POOL" \
  --project="$GCP_PROJECT_ID" \
  --location=global \
  --quiet >/dev/null 2>&1; then
  gcloud iam workload-identity-pools create "$WIF_POOL" \
    --project="$GCP_PROJECT_ID" \
    --location=global \
    --display-name="GitHub Actions HK Rules" \
    --quiet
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
    --attribute-mapping="google.subject=assertion.sub,attribute.actor=assertion.actor,attribute.repository=assertion.repository,attribute.repository_owner=assertion.repository_owner" \
    --attribute-condition="assertion.repository == '${GITHUB_REPO}'" \
    --quiet
fi

echo "[5/5] Configuring deployer service account '${DEPLOY_SA_EMAIL}'..."
if ! gcloud iam service-accounts describe "$DEPLOY_SA_EMAIL" \
  --project="$GCP_PROJECT_ID" \
  --quiet >/dev/null 2>&1; then
  gcloud iam service-accounts create "$DEPLOY_SA_NAME" \
    --project="$GCP_PROJECT_ID" \
    --display-name="hk-rules-mcp GitHub Actions Deployer" \
    --quiet
fi

for role in roles/run.admin roles/artifactregistry.writer roles/iam.serviceAccountUser; do
  gcloud projects add-iam-policy-binding "$GCP_PROJECT_ID" \
    --member="serviceAccount:${DEPLOY_SA_EMAIL}" \
    --role="$role" \
    --quiet >/dev/null
done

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

Or set them with GitHub CLI:
  gh variable set GCP_PROJECT_ID --body "${GCP_PROJECT_ID}"
  gh variable set GCP_WIF_PROVIDER --body "${WIF_PROVIDER_FULL}"
  gh variable set GCP_DEPLOY_SA --body "${DEPLOY_SA_EMAIL}"
EOF
