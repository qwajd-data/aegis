output "project_id" {
  value = var.project_id
}

output "runtime_service_account" {
  value = google_service_account.agent.email
}

output "deployer_service_account" {
  value = google_service_account.deployer.email
}

output "workload_identity_provider" {
  value = "projects/${local.project_number}/locations/global/workloadIdentityPools/github-actions/providers/github"
}

output "cloud_run_service" {
  value = google_cloud_run_v2_service.agent.name
}

output "artifact_repository" {
  value = "${var.region}-docker.pkg.dev/${var.project_id}/aegis/agent"
}

output "emissions_dataset" {
  value = google_bigquery_dataset.emissions.dataset_id
}

output "audit_dataset" {
  value = google_bigquery_dataset.audit.dataset_id
}
