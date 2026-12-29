# Vertex AI and Cloud Run: set-up and deploy

Checked on 29 Dec 2026 against the official docs (links at the end) and `gcloud` 570. Nothing here
was run against your project: replace `PROJECT_ID` and run the steps yourself. Costs: a few cents of
Claude calls; Cloud Run with min instances 0 stays in the free tier at demo traffic.

## A. Claude on Vertex AI (one time, about 20 minutes)

Google now calls this "Claude Models on Google Cloud (Google managed)", part of Agent Platform.
The code doesn't change: `AnthropicVertex` in `agent/config.py`.

```bash
gcloud auth login
gcloud config set project PROJECT_ID
gcloud services enable aiplatform.googleapis.com
```

1. Console > Vertex AI / Agent Platform > **Model Garden**, search "Claude", open **Claude Haiku 5.5**,
   click **Enable** and accept the terms. Do the same for **Claude Sonnet 5.6** (final evals and demo).
   Enabling goes through Cloud Marketplace, so it needs billing on the project and, on your own
   project, your owner rights are enough.
2. Your own account needs `roles/aiplatform.user` (an owner already has it).
3. Local credentials for the SDK: `gcloud auth application-default login`
4. `.env`: `PROVIDER=vertex`, `GCP_PROJECT_ID=PROJECT_ID`, `GCP_REGION=global`, `MODEL=claude-haiku-5-5`
5. `python scripts/check_setup.py`, then one cheap real call: `python -m agent.loop "What does EU 3A001 cover?"`

Use `global`. Regional endpoints only serve Claude Sonnet 4.6 and older, and the `eu` / `us`
multi-region endpoints cost 10% more than global. Model IDs on Vertex are the same as on the
Claude API for these models (`claude-haiku-5-5`, `claude-sonnet-5-6`). Google bills these calls,
at Google's prices.

## B. Cloud Run (about 30 minutes the first time)

```bash
PROJECT_ID=your-project-id
PROJECT_NUMBER=$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')
REGION=europe-west1

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com

# The build runs as the Compute Engine default service account: it needs Cloud Run Builder.
gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member=serviceAccount:$PROJECT_NUMBER-compute@developer.gserviceaccount.com --role=roles/run.builder

# The running service gets its own identity, allowed to call Claude and nothing else. No API key anywhere.
gcloud iam service-accounts create agent-runner --display-name="export-control-agent runtime"
gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member=serviceAccount:agent-runner@$PROJECT_ID.iam.gserviceaccount.com --role=roles/aiplatform.user

# Deploy from source (Cloud Build uses the Dockerfile). Private by default.
gcloud run deploy export-control-agent --source . --region $REGION \
  --service-account agent-runner@$PROJECT_ID.iam.gserviceaccount.com \
  --min-instances 0 --max-instances 1 --no-allow-unauthenticated \
  --set-env-vars PROVIDER=vertex,GCP_PROJECT_ID=$PROJECT_ID,GCP_REGION=global,MODEL=claude-sonnet-5-6
```

Wait two minutes after the `run.builder` grant before the first deploy: it takes time to apply.
Say yes if `gcloud` offers to create the `cloud-run-source-deploy` Artifact Registry repository.

**Test it privately** (nobody else can call it, so nobody else can spend your credit):

```bash
gcloud run services proxy export-control-agent --region $REGION --port 8080
# then open http://localhost:8080 and ask the 4 spec questions; /health should return {"ok": true}
```

**Make it public only for a demo, then close it again:**

```bash
gcloud run services add-iam-policy-binding export-control-agent --region $REGION \
  --member=allUsers --role=roles/run.invoker
gcloud run services remove-iam-policy-binding export-control-agent --region $REGION \
  --member=allUsers --role=roles/run.invoker
```

The health route is `/health`, not `/healthz`: Cloud Run reserves some paths ending in `z`.

## C. Budget alert and clean-up

```bash
gcloud billing budgets create --billing-account=BILLING_ACCOUNT_ID \
  --display-name="export-control-agent" --budget-amount=5EUR \
  --threshold-rule=percent=0.5 --threshold-rule=percent=1.0
```

An alert warns you; it doesn't stop spending. When the demo season is over:
`gcloud run services delete export-control-agent --region $REGION`.

## Sources

- [Claude Models on Google Cloud (Google managed)](https://platform.claude.com/docs/en/build-with-claude/claude-on-vertex-ai.md): set-up, IAM, `AnthropicVertex`, model IDs, endpoints
- [Request predictions with Claude models](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/partner-models/claude/use-claude)
- [Enable partner models](https://docs.cloud.google.com/gemini/platform/models/partner-models/enable-partner-models): Marketplace and Model Garden
- [Deploy services from source code](https://docs.cloud.google.com/run/docs/deploying-source-code.md): APIs, roles, `--source`
- [Cloud Run known issues](https://docs.cloud.google.com/run/docs/issues?hl=en): reserved paths ending in `z`
- [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing): Claude API list prices used in `agent/config.py`
