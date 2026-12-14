variable "project_id" {
  type        = string
  description = "Existing project id, or the id to create when create_project is true."
}

variable "project_number" {
  type        = string
  description = "Required when create_project is false. Used to build the Workload Identity principal."
  default     = ""
}

variable "project_name" {
  type    = string
  default = "Aegis"
}

variable "create_project" {
  type        = bool
  description = "Create the project. Needs billing_account and org_id or folder_id. Personal accounts usually create the project in the console and set this false."
  default     = false
}

variable "billing_account" {
  type    = string
  default = ""
}

variable "org_id" {
  type    = string
  default = ""
}

variable "folder_id" {
  type    = string
  default = ""
}

variable "environment" {
  type = string
}

variable "region" {
  type        = string
  description = "Region for Cloud Run, BigQuery, Artifact Registry, and Secret Manager."
  default     = "us-central1"
}

variable "model_region" {
  type        = string
  description = "Vertex AI region. Must be on the allowlist. Gemini Flash is called here."
  default     = "us-central1"
}

variable "allowed_regions" {
  type    = list(string)
  default = ["us-central1", "us-south1"]
}

variable "manage_org_policy" {
  type        = bool
  description = "Set gcp.resourceLocations on the project. Requires org policy admin. Leave false until the constraint values are confirmed."
  default     = false
}

variable "github_repository" {
  type        = string
  description = "GitHub repo allowed to deploy, owner/name."
  default     = "qwajd-data/gcp-ai-agent-platform"
}

variable "github_ref" {
  type    = string
  default = "refs/heads/main"
}

variable "model_name" {
  type    = string
  default = "gemini-3.5-flash-lite"
}

variable "container_image" {
  type        = string
  description = "Initial Cloud Run image. Later deploys change the image out of band; Terraform ignores image drift."
  default     = ""
}

variable "max_instances" {
  type    = number
  default = 2
}

variable "rag_corpus" {
  type        = string
  description = "Full Vertex AI RAG corpus name. Empty keeps the bundled approved corpus."
  default     = ""
}
