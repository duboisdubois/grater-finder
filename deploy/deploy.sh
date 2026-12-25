#!/usr/bin/env bash
# Build and deploy the job, and (re)create the daily schedule. Safe to re-run after code changes.
#   PROJECT_ID=my-grater-finder ZIP_CODE=12345 FB_LOCATION_SLUG=la ./deploy/deploy.sh
set -euo pipefail
: "${PROJECT_ID:?}" "${ZIP_CODE:?}" "${FB_LOCATION_SLUG:?}"
REGION="${REGION:-us-west1}"
SCHEDULE="${SCHEDULE:-0 7 * * *}"   # daily at 7am
TZ_NAME="${TZ_NAME:-America/Los_Angeles}"
SA="grater-finder-job@${PROJECT_ID}.iam.gserviceaccount.com"
SECRETS="ANTHROPIC_API_KEY EBAY_CLIENT_ID EBAY_CLIENT_SECRET ETSY_API_KEY APIFY_TOKEN GMAIL_USER GMAIL_APP_PASSWORD ALERT_TO"

secret_flags=""
for s in $SECRETS; do secret_flags+="${s}=${s}:latest,"; done

gcloud run jobs deploy grater-finder --project "$PROJECT_ID" --region "$REGION" --source . \
  --service-account "$SA" --max-retries 0 --task-timeout 30m --memory 512Mi \
  --set-secrets "${secret_flags%,}" \
  --set-env-vars "ZIP_CODE=${ZIP_CODE},FB_LOCATION_SLUG=${FB_LOCATION_SLUG}"

URI="https://run.googleapis.com/v2/projects/${PROJECT_ID}/locations/${REGION}/jobs/grater-finder:run"
verb=create
gcloud scheduler jobs describe grater-finder-daily --project "$PROJECT_ID" --location "$REGION" >/dev/null 2>&1 && verb=update
gcloud scheduler jobs $verb http grater-finder-daily --project "$PROJECT_ID" --location "$REGION" \
  --schedule "$SCHEDULE" --time-zone "$TZ_NAME" --uri "$URI" --http-method POST \
  --oauth-service-account-email "$SA"

echo "Deployed. Test now with: gcloud run jobs execute grater-finder --project $PROJECT_ID --region $REGION --wait"
