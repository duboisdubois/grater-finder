#!/usr/bin/env bash
# One-time setup of a PERSONAL Google Cloud project. Run from the repo root:
#   PROJECT_ID=my-grater-finder ./deploy/setup.sh
# Requires the gcloud CLI, signed in with the personal Google account that owns the project.
set -euo pipefail
: "${PROJECT_ID:?set PROJECT_ID to your personal GCP project id}"
REGION="${REGION:-us-west1}"
SA="grater-finder-job@${PROJECT_ID}.iam.gserviceaccount.com"

echo "Active gcloud account: $(gcloud config get-value account 2>/dev/null)"
read -r -p "Is this your PERSONAL Google account (not a work one)? [y/N] " ok
[[ "$ok" == "y" ]] || { echo "Stopping. Run: gcloud auth login"; exit 1; }

gcloud config set project "$PROJECT_ID"
gcloud services enable run.googleapis.com cloudscheduler.googleapis.com firestore.googleapis.com \
  secretmanager.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com

gcloud firestore databases describe >/dev/null 2>&1 || \
  gcloud firestore databases create --location="$REGION"

gcloud iam service-accounts describe "$SA" >/dev/null 2>&1 || \
  gcloud iam service-accounts create grater-finder-job --display-name="Grater Finder job"
for role in roles/datastore.user roles/secretmanager.secretAccessor roles/run.invoker; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$SA" --role="$role" \
    --condition=None --quiet >/dev/null
done

# Secrets are typed here and go straight to Secret Manager; nothing is written to disk.
for name in ANTHROPIC_API_KEY EBAY_CLIENT_ID EBAY_CLIENT_SECRET ETSY_API_KEY APIFY_TOKEN \
            GMAIL_USER GMAIL_APP_PASSWORD ALERT_TO; do
  if gcloud secrets describe "$name" >/dev/null 2>&1; then
    echo "secret $name already exists, leaving it"; continue
  fi
  read -r -s -p "Value for $name (leave empty to skip that source for now): " value; echo
  [[ -n "$value" ]] || value="-"
  printf '%s' "$value" | gcloud secrets create "$name" --data-file=- --replication-policy=automatic
done

echo "Setup done. Next: ZIP_CODE=... FB_LOCATION_SLUG=... PROJECT_ID=$PROJECT_ID ./deploy/deploy.sh"
