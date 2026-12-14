terraform {
  required_version = ">= 1.6.0"

  # State starts local so CI can plan with no credentials.
  # DEPLOY.md moves this to the GCS bucket from terraform/bootstrap.

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project      = var.project_id
  region       = var.region
  access_token = var.access_token
}
