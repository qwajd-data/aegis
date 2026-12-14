variable "project_id" { type = string }
variable "project_number" {
  type    = string
  default = ""
}
variable "project_name" {
  type    = string
  default = "Aegis prod"
}
variable "create_project" {
  type    = bool
  default = false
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
variable "region" {
  type    = string
  default = "us-central1"
}
variable "model_region" {
  type    = string
  default = "us-central1"
}
variable "allowed_regions" {
  type    = list(string)
  default = ["us-central1", "us-south1"]
}
variable "manage_org_policy" {
  type    = bool
  default = false
}
variable "github_repository" {
  type    = string
  default = "qwajd-data/gcp-ai-agent-platform"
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
  type    = string
  default = ""
}
variable "max_instances" {
  type    = number
  default = 2
}
variable "rag_corpus" {
  type    = string
  default = ""
}
variable "access_token" {
  type        = string
  default     = null
  sensitive   = true
  description = "Leave null to use Application Default Credentials. CI passes a dummy token with -refresh=false."
}
