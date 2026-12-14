# Deploy Aegis to a new Google Cloud account

This is the path for a personal billing account, including the free trial. The public demo does not need any of this. Do these steps only if you want the Cloud Run service.

Cost posture: Cloud Run minimum instances are 0, the model is Gemini Flash-class (`gemini-3.5-flash-lite`), BigQuery holds a small synthetic table, and there is no Cloud Build. Set a **$10 monthly budget** before the first apply. Delete the project when you are done. Deleting the project is what stops charges.

Region: create resources in `us-central1`. The allowlist is `us-central1` and `us-south1`. Model calls stay in `us-central1`.

## 1. Account, project, billing

1. Open https://console.cloud.google.com and sign in with the Google account that should own the project.
2. If this is a new account, start the free trial when the console offers it. You still need a billing account. The budget in step 6 is what keeps an accident small.
3. Create a project. Pick an id you can reuse in the commands below, for example `qwajd-aegis-dev`. Project ids are global and permanent.
4. Copy the **project number** from the project dashboard (a long integer, not the id).
5. Confirm billing is linked: Billing → Account management → the new project shows your billing account.
6. Create a budget before Terraform:
   - Billing → Budgets & alerts → Create budget.
   - Scope: this project.
   - Amount: **$10** per month.
   - Thresholds: 50%, 90%, 100%.
   - Email yourself. A budget does not stop spend. It tells you.

## 2. APIs and the gcloud CLI

Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) on your machine, then:

```bash
gcloud auth login
gcloud auth application-default login
gcloud config set project YOUR_PROJECT_ID
```

Terraform enables the service APIs itself (`run`, `artifactregistry`, `bigquery`, `logging`, `secretmanager`, `aiplatform`, `iam`, `iamcredentials`, `cloudresourcemanager`, `sts`, `orgpolicy`). The first apply needs your user to be Owner or Editor on the project, which you are if you created it.

## 3. Bootstrap the state bucket

From a clone of this repo:

```bash
cd terraform/bootstrap
cp ci.tfvars terraform.tfvars
# edit terraform.tfvars: set project_id to YOUR_PROJECT_ID
terraform init
terraform apply
```

This creates `YOUR_PROJECT_ID-aegis-tfstate` in `us-central1`, with uniform access, public access prevention, versioning, and access logs in a second bucket. Leave `access_token` unset so Terraform uses your application-default credentials.

## 4. Move dev state to that bucket

Edit `terraform/envs/dev/versions.tf`. Inside the `terraform` block, add:

```hcl
backend "gcs" {
  prefix = "aegis/dev"
}
```

Then:

```bash
cd terraform/envs/dev
terraform init -migrate-state -backend-config="bucket=YOUR_PROJECT_ID-aegis-tfstate"
```

Answer yes to copy the local state. Do the same later for prod with prefix `aegis/prod` if you apply prod. Do not commit a `terraform.tfvars` that contains a billing account id if you consider that private. `terraform.tfvars.example` is the template. `ci.tfvars` is only for CI and uses a fake project id.

## 5. Apply the platform

```bash
cd terraform/envs/dev
cp terraform.tfvars.example terraform.tfvars
```

Set:

- `project_id` — the id from step 1
- `project_number` — the number from step 1
- `create_project` — `false` (you already created it)
- `manage_org_policy` — `false` until you have confirmed the org-policy permission and the location group names
- `github_repository` — `qwajd-data/gcp-ai-agent-platform`
- `github_ref` — `refs/heads/main`

```bash
terraform plan
terraform apply
```

The first Cloud Run revision uses Google's hello image so the service can exist before your container is pushed. Terraform ignores later image changes. The GitHub deploy workflow replaces the image.

Note the outputs:

- `workload_identity_provider`
- `deployer_service_account`
- `runtime_service_account`
- `artifact_repository`

## 6. GitHub Actions identity

No JSON key. The apply already created the pool `github-actions`, the provider `github`, and `roles/iam.workloadIdentityUser` on the deployer for this repository's main branch.

In the GitHub repo, Settings → Secrets and variables → Actions → Secrets, add:

| Secret | Value |
| --- | --- |
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | the `workload_identity_provider` output |
| `GCP_SERVICE_ACCOUNT` | the `deployer_service_account` output |
| `GCP_PROJECT_ID` | your project id |
| `GCP_RUNTIME_SERVICE_ACCOUNT` | the `runtime_service_account` output |
| `GCP_REGION` | `us-central1` |

`GCP_REGION` may be omitted. The workflow defaults to `us-central1`.

Until those four required secrets exist, the **deploy** workflow runs and exits successfully with “Skipping Cloud Run deploy.” It does not fail the check.

Push to `main`, or run Actions → deploy → Run workflow. The job builds the image, pushes it to Artifact Registry, and deploys Cloud Run with `--no-allow-unauthenticated`, min instances 0, max 2, 512Mi.

Call it with your own identity:

```bash
gcloud run services proxy aegis-agent --region us-central1 --project YOUR_PROJECT_ID
```

Then open the proxied URL. Or:

```bash
curl -H "Authorization: Bearer $(gcloud auth print-identity-token)" \
  https://SERVICE_URL/health
```

## 7. Load the synthetic inventory

```bash
python scripts/export_bq_rows.py
bq load --project_id=YOUR_PROJECT_ID \
  --source_format=NEWLINE_DELIMITED_JSON \
  --location=us-central1 \
  emissions_warehouse.facility_emissions \
  var/facility_emissions.jsonl
```

The table already has the schema. This load replaces nothing if the table is empty; if you need a reload, `bq load --replace`.

## 8. Audit views

Send one request through the service so the log sink creates its BigQuery table. Then run [`analytics/audit_views.sql`](analytics/audit_views.sql) in the BigQuery editor. If the sink table name is not `run_googleapis_com_stdout`, replace that name. Point Looker Studio at `v_model_usage_by_project`, `v_requests`, and `v_anomalies`.

## 9. Optional: RAG Engine and the org policy

The service answers from the corpus shipped in the image until you set a corpus.

```bash
# Confirm the current import command in the Vertex AI RAG Engine docs, then:
# upload data/corpus.json to a bucket in us-central1 and create a corpus there.
```

Put the corpus resource name in `rag_corpus` and apply again. The runtime env `AEGIS_RAG_MODE` becomes `vertex`.

`manage_org_policy = true` sets `constraints/gcp.resourceLocations` to `in:us-central1-locations` and `in:us-south1-locations`. You need `roles/orgpolicy.policyAdmin`. If apply rejects a location group, the value name has changed: turn the flag back off. The application still refuses any region outside the allowlist.

Turning on `create_project = true` also turns on admin, data-read, and data-write audit logs for all services. Data-read logs cost money if the project gets busy. Leave `create_project` false for the path in this document.

## 10. Tear it down

From each environment you applied, state bucket last:

```bash
cd terraform/envs/dev && terraform destroy
cd terraform/envs/prod && terraform destroy   # if you applied it
cd terraform/bootstrap && terraform destroy
```

Then delete the project: IAM & Admin → Settings → Shut down. That removes leftover APIs, images, and log storage. Remove the five GitHub secrets so a later workflow cannot deploy.

Confirm the budget email goes quiet and Billing → Reports shows no new cost for the project id.
