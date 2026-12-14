# Runbook: rotating access

## There is no JSON key

GitHub deploys with Workload Identity Federation. Do not create a service account key to "make deploy easier." If a key exists, delete it:

```bash
gcloud iam service-accounts keys list --iam-account=aegis-deployer@PROJECT.iam.gserviceaccount.com
gcloud iam service-accounts keys delete KEY_ID --iam-account=aegis-deployer@PROJECT.iam.gserviceaccount.com
```

## Replace the GitHub binding

1. In Terraform, the provider condition is `assertion.sub == "repo:OWNER/NAME:ref:refs/heads/main"`.
2. To cut off GitHub immediately, remove `google_service_account_iam_member.deployer_wif` and apply. Deploys start failing. The running Cloud Run service keeps serving.
3. To rotate the pool, change `workload_identity_pool_id`, apply, and replace the GitHub secret `GCP_WORKLOAD_IDENTITY_PROVIDER` with the new output. Remove the old pool after the new deploy succeeds.
4. Replace `GCP_SERVICE_ACCOUNT` only if you replaced the deployer account. The new account needs the same Artifact Registry writer role, Cloud Run developer on `aegis-agent`, and `roles/iam.serviceAccountUser` on the runtime account. Nothing broader.

## Runtime account

The runtime account's power is `roles/aiplatform.user`, `roles/bigquery.jobUser`, `roles/logging.logWriter`, dataset viewer on `emissions_warehouse`, and secret accessor on `aegis-runtime-config`. If that account is suspected, create a new runtime account in Terraform, point Cloud Run at it, and disable the old one. Do not grant the runtime account `dataEditor` on `aegis_audit`. The sink writer holds that.

## Secrets in GitHub

After any change, update the Actions secrets from `terraform output`. Remove secrets when the project is deleted. See DEPLOY.md for the list.
