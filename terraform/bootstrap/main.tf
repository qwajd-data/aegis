variable "project_id" { type = string }
variable "region" {
  type    = string
  default = "us-central1"
}
variable "access_token" {
  type      = string
  default   = null
  sensitive = true
}

resource "google_storage_bucket" "state_logs" {
  #checkov:skip=CKV_GCP_62:This bucket stores access logs for the state bucket.
  project                     = var.project_id
  name                        = "${var.project_id}-aegis-tfstate-logs"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true

  versioning {
    enabled = true
  }
}

resource "google_storage_bucket" "state" {
  project                     = var.project_id
  name                        = "${var.project_id}-aegis-tfstate"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true

  versioning {
    enabled = true
  }

  logging {
    log_bucket = google_storage_bucket.state_logs.name
  }

  labels = {
    app = "aegis"
  }
}

output "state_bucket" {
  value = google_storage_bucket.state.name
}
