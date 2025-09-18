# minimal-gcp-identity.tf
# KISS approach: Enable Identity Platform, deploy to Cloud Run

terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

variable "project_id" {
  description = "GCP Project ID"
  type        = string
}

variable "region" {
  description = "GCP Region"
  type        = string
  default     = "us-central1"
}

# Enable required APIs
resource "google_project_service" "apis" {
  for_each = toset([
    "identitytoolkit.googleapis.com",    # Identity Platform
    "run.googleapis.com",                 # Cloud Run
    "cloudbuild.googleapis.com"           # For deployment
  ])

  project = var.project_id
  service = each.value
}

# Enable Identity Platform (this is the key piece)
resource "google_identity_platform_config" "default" {
  project = var.project_id

  # Enable sign-in providers you want
  sign_in {
    email {
      enabled = true
    }

    # Optional: Add Google provider
    anonymous {
      enabled = false
    }
  }

  depends_on = [google_project_service.apis]
}

# Optional: Add Google OAuth provider for enterprise SSO
resource "google_identity_platform_default_supported_idp_config" "google" {
  project   = var.project_id
  idp_id    = "google.com"
  client_id = var.google_oauth_client_id
  client_secret = var.google_oauth_client_secret
  enabled   = true

  depends_on = [google_identity_platform_config.default]
}

# Cloud Run service for MCP server
resource "google_cloud_run_v2_service" "mcp_server" {
  name     = "mcp-server"
  location = var.region
  project  = var.project_id

  template {
    containers {
      image = "gcr.io/${var.project_id}/mcp-server:latest"

      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }

      env {
        name  = "SERVER_BASE_URL"
        value = "https://${google_cloud_run_v2_service.mcp_server.uri}"
      }

      ports {
        container_port = 8000
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
    }

    scaling {
      min_instance_count = 0
      max_instance_count = 10
    }
  }

  traffic {
    percent = 100
    type    = "TRAFFIC_TARGET_ALLOCATION_TYPE_LATEST"
  }

  depends_on = [google_project_service.apis]
}

# Make Cloud Run publicly accessible
resource "google_cloud_run_v2_service_iam_binding" "public" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.mcp_server.name
  role     = "roles/run.invoker"
  members  = ["allUsers"]
}

# Optional: Custom domain
resource "google_cloud_run_domain_mapping" "default" {
  count    = var.custom_domain != "" ? 1 : 0
  location = var.region
  name     = var.custom_domain
  project  = var.project_id

  metadata {
    namespace = var.project_id
  }

  spec {
    route_name = google_cloud_run_v2_service.mcp_server.name
  }
}

# Outputs
output "mcp_server_url" {
  description = "MCP Server URL"
  value       = google_cloud_run_v2_service.mcp_server.uri
}

output "identity_platform_config" {
  description = "Identity Platform project config"
  value = {
    project_id = var.project_id
    auth_domain = "${var.project_id}.firebaseapp.com"
  }
}

# Variables for optional features
variable "google_oauth_client_id" {
  description = "Google OAuth Client ID (optional)"
  type        = string
  default     = ""
}

variable "google_oauth_client_secret" {
  description = "Google OAuth Client Secret (optional)"
  type        = string
  default     = ""
  sensitive   = true
}

variable "custom_domain" {
  description = "Custom domain for MCP server (optional)"
  type        = string
  default     = ""
}