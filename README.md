# grater-finder

A personal project. Checks marketplaces daily for two vintage Alessi Twergi pear-wood cheese
graters (GR-0115, larger with a sloped handle; GR-0105, smaller with a flat handle) and emails
when one is for sale.

## How it works

1. Searches eBay and Etsy (official APIs) and Facebook Marketplace, Mercari and Poshmark
   (Apify scrapers) with broad queries, because sellers often don't know the brand.
2. Skips listings it has already judged (Firestore).
3. Sends each new listing's text and photos, with the photos in `reference/`, to a Claude vision
   model, which answers GR-0115, GR-0105, unsure which, or not a match.
4. Emails confident matches and, separately labelled, possible ones. Every Monday it emails a
   check-in with counts per source, so silence means "no matches" and not "broken".

A source with no credentials is skipped, so it can start with eBay alone.

## Accounts needed (all personal)

| Secret | Where it comes from |
|---|---|
| `ANTHROPIC_API_KEY` | platform.claude.com |
| `EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET` | developer.ebay.com, production keyset |
| `ETSY_API_KEY` | etsy.com/developers |
| `APIFY_TOKEN` | apify.com, Settings > API & Integrations |
| `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `ALERT_TO` | Gmail address, an app password for it (needs 2-step verification), and where alerts go |

## Run locally

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
cp .env.example .env   # fill in what you have; STORE=local and DRY_RUN=1 keep it offline-safe
set -a; source .env; set +a
.venv/bin/python -m pytest -q
.venv/bin/python -m grater_finder.main
```

## Deploy to Google Cloud

Create a project under your personal Google account with billing enabled, install the `gcloud`
CLI (or use Cloud Shell), copy your reference photos into `reference/` (see the note there), then:

```bash
gcloud auth login
PROJECT_ID=your-project ./deploy/setup.sh
PROJECT_ID=your-project ZIP_CODE=your-zip FB_LOCATION_SLUG=la ./deploy/deploy.sh
```

`setup.sh` asks for each secret and stores it in Secret Manager. `deploy.sh` builds the container,
deploys a Cloud Run Job and schedules it daily at 7am Pacific; re-run it after code changes.

## Known limits

- The Apify scrapers are third-party and can break or change their output format.
- Facebook Marketplace is searched around one city only.
- The first run judges every existing listing, so it costs more than later runs.
