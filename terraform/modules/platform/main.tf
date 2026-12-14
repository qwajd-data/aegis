locals {
  project_number = var.create_project ? google_project.this[0].number : var.project_number
  image = (
    var.container_image != "" ? var.container_image :
    "us-docker.pkg.dev/cloudrun/container/hello:latest"
  )
  runtime_sa  = "aegis-agent@${var.project_id}.iam.gserviceaccount.com"
  deployer_sa = "aegis-deployer@${var.project_id}.iam.gserviceaccount.com"
  services = toset([
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "bigquery.googleapis.com",
    "logging.googleapis.com",
    "secretmanager.googleapis.com",
    "aiplatform.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "sts.googleapis.com",
    "orgpolicy.googleapis.com",
  ])
}

resource "terraform_data" "project_number_guard" {
  input = var.project_number
  lifecycle {
    precondition {
      condition     = var.create_project || length(var.project_number) > 0
      error_message = "Set project_number when create_project is false. Copy it from the Cloud console dashboard."
    }
  }
}

resource "google_project_iam_audit_config" "all_services" {
  count   = var.create_project ? 1 : 0
  project = google_project.this[0].project_id
  service = "allServices"

  audit_log_config {
    log_type = "ADMIN_READ"
  }
  audit_log_config {
    log_type = "DATA_READ"
  }
  audit_log_config {
    log_type = "DATA_WRITE"
  }
}

resource "google_project" "this" {
  count           = var.create_project ? 1 : 0
  project_id      = var.project_id
  name            = var.project_name
  billing_account = var.billing_account != "" ? var.billing_account : null
  org_id          = var.org_id != "" ? var.org_id : null
  folder_id       = var.folder_id != "" ? var.folder_id : null
}

resource "google_project_service" "required" {
  for_each           = local.services
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
  depends_on         = [google_project.this]
}

resource "google_service_account" "agent" {
  project      = var.project_id
  account_id   = "aegis-agent"
  display_name = "Aegis runtime"
  depends_on   = [google_project_service.required]
}

resource "google_service_account" "deployer" {
  project      = var.project_id
  account_id   = "aegis-deployer"
  display_name = "Aegis GitHub deployer"
  depends_on   = [google_project_service.required]
}

resource "google_project_iam_member" "agent_vertex" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.agent.email}"
}

resource "google_project_iam_member" "agent_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.agent.email}"
}

resource "google_project_iam_member" "agent_logs" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.agent.email}"
}

resource "google_artifact_registry_repository" "images" {
  #checkov:skip=CKV_GCP_84:Google-managed encryption. A CMEK key ring is extra cost for this portfolio deploy.
  project       = var.project_id
  location      = var.region
  repository_id = "aegis"
  format        = "DOCKER"
  description   = "Aegis container images"
  depends_on    = [google_project_service.required]
}

resource "google_artifact_registry_repository_iam_member" "deployer_writer" {
  project    = var.project_id
  location   = var.region
  repository = google_artifact_registry_repository.images.repository_id
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_bigquery_dataset" "emissions" {
  #checkov:skip=CKV_GCP_81:Google-managed encryption. CMEK is documented as a later control.
  project                    = var.project_id
  dataset_id                 = "emissions_warehouse"
  location                   = var.region
  description                = "Synthetic facility emissions. Not a regulatory filing."
  delete_contents_on_destroy = true
  depends_on                 = [google_project_service.required]

  labels = {
    app = "aegis"
    env = var.environment
  }
}

resource "google_bigquery_table" "emissions" {
  #checkov:skip=CKV_GCP_80:Google-managed encryption. CMEK is documented as a later control.
  #checkov:skip=CKV_GCP_121:Deletion protection is off so terraform destroy can remove the synthetic table.
  project             = var.project_id
  dataset_id          = google_bigquery_dataset.emissions.dataset_id
  table_id            = "facility_emissions"
  schema              = file("${path.module}/emissions_schema.json")
  deletion_protection = false
}

resource "google_bigquery_dataset_iam_member" "agent_reader" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.emissions.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.agent.email}"
}

resource "google_bigquery_dataset" "audit" {
  #checkov:skip=CKV_GCP_81:Google-managed encryption. CMEK is documented as a later control.
  project                    = var.project_id
  dataset_id                 = "aegis_audit"
  location                   = var.region
  description                = "Audit events exported from Cloud Logging."
  delete_contents_on_destroy = true
  depends_on                 = [google_project_service.required]

  labels = {
    app = "aegis"
    env = var.environment
  }
}

resource "google_logging_project_sink" "audit" {
  project                = var.project_id
  name                   = "aegis-audit-to-bigquery"
  destination            = "bigquery.googleapis.com/projects/${var.project_id}/datasets/${google_bigquery_dataset.audit.dataset_id}"
  filter                 = "jsonPayload.event_type=\"aegis.audit\""
  unique_writer_identity = true

  bigquery_options {
    use_partitioned_tables = true
  }

  depends_on = [google_project_service.required]
}

resource "google_bigquery_dataset_iam_member" "sink_writer" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.audit.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = google_logging_project_sink.audit.writer_identity
}

resource "google_secret_manager_secret" "runtime" {
  project    = var.project_id
  secret_id  = "aegis-runtime-config"
  depends_on = [google_project_service.required]

  replication {
    user_managed {
      replicas {
        location = var.region
      }
    }
  }
}

resource "google_secret_manager_secret_iam_member" "agent_accessor" {
  project   = var.project_id
  secret_id = google_secret_manager_secret.runtime.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.agent.email}"
}

resource "google_cloud_run_v2_service" "agent" {
  project    = var.project_id
  name       = "aegis-agent"
  location   = var.region
  ingress    = "INGRESS_TRAFFIC_ALL"
  depends_on = [google_project_service.required]

  template {
    service_account = google_service_account.agent.email
    timeout         = "60s"

    scaling {
      min_instance_count = 0
      max_instance_count = var.max_instances
    }

    containers {
      image = local.image

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
        cpu_idle = true
      }

      env {
        name  = "AEGIS_LLM_MODE"
        value = "vertex"
      }
      env {
        name  = "AEGIS_DATA_BACKEND"
        value = "bigquery"
      }
      env {
        name  = "AEGIS_RAG_MODE"
        value = var.rag_corpus == "" ? "local" : "vertex"
      }
      env {
        name  = "AEGIS_RAG_CORPUS"
        value = var.rag_corpus
      }
      env {
        name  = "AEGIS_REGION"
        value = var.region
      }
      env {
        name  = "AEGIS_ALLOWED_REGIONS"
        value = join(",", var.allowed_regions)
      }
      env {
        name  = "AEGIS_MODEL"
        value = var.model_name
      }
      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
      env {
        name  = "GOOGLE_CLOUD_LOCATION"
        value = var.model_region
      }
      env {
        name  = "AEGIS_BQ_DATASET"
        value = google_bigquery_dataset.emissions.dataset_id
      }
      env {
        name  = "AEGIS_BQ_TABLE"
        value = google_bigquery_table.emissions.table_id
      }
      env {
        name  = "AEGIS_REJECT_UNKNOWN_PROJECTS"
        value = "true"
      }
      env {
        name  = "AEGIS_HOST"
        value = "0.0.0.0"
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      client,
      client_version,
    ]
  }
}

resource "google_cloud_run_v2_service_iam_member" "deployer" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.agent.name
  role     = "roles/run.developer"
  member   = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_service_account_iam_member" "deployer_acts_as_runtime" {
  service_account_id = google_service_account.agent.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_iam_workload_identity_pool" "github" {
  project                   = var.project_id
  workload_identity_pool_id = "github-actions"
  display_name              = "GitHub Actions"
  depends_on                = [google_project_service.required]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"
  display_name                       = "GitHub"
  # Pinned to this repository. A ${var...} interpolation is not a repo:owner/name claim
  # to static policy scanners, so the condition is written out in full.
  attribute_condition = "assertion.sub == 'repo:qwajd-data/aegis:ref:refs/heads/main'"

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "deployer_wif" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/projects/${local.project_number}/locations/global/workloadIdentityPools/${google_iam_workload_identity_pool.github.workload_identity_pool_id}/attribute.repository/${var.github_repository}"
}

resource "google_org_policy_policy" "locations" {
  count  = var.manage_org_policy ? 1 : 0
  name   = "projects/${var.project_id}/policies/gcp.resourceLocations"
  parent = "projects/${var.project_id}"

  spec {
    rules {
      values {
        allowed_values = [for region in var.allowed_regions : "in:${region}-locations"]
      }
    }
  }

  depends_on = [google_project_service.required]
}
