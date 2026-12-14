output "runtime_service_account" {
  value = module.platform.runtime_service_account
}

output "deployer_service_account" {
  value = module.platform.deployer_service_account
}

output "workload_identity_provider" {
  value = module.platform.workload_identity_provider
}

output "artifact_repository" {
  value = module.platform.artifact_repository
}

output "cloud_run_service" {
  value = module.platform.cloud_run_service
}
