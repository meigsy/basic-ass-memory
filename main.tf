# minimal-gcp-identity.tf
# KISS approach: Enable Identity Platform, deploy to Cloud Run

terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
  # Using local backend for now
  # backend "gcs" {
  #   bucket = "your-project-tfstate"
  #   prefix = "terraform/state"
  # }
}


variable "project_id" {
  description = "GCP Project ID (from env var)"
  type        = string
  
  validation {
    condition     = length(var.project_id) > 0
    error_message = "GCP_PROJECT_ID required. Set TF_VAR_project_id environment variable."
  }
}

variable "billing_account" {
  description = "GCP Billing Account ID (from env var)"
  type        = string
  default     = ""
}


variable "region" {
  description = "GCP Region"
  type        = string
  default     = "us-central1"
}

# Link billing account to existing project
resource "google_billing_project_info" "project" {
  count           = var.billing_account != "" ? 1 : 0
  project         = var.project_id
  billing_account = var.billing_account
}

# Enable required APIs
resource "google_project_service" "apis" {
  for_each = toset([
    "cloudresourcemanager.googleapis.com", # Cloud Resource Manager
    "cloudbilling.googleapis.com",         # Cloud Billing
    "identitytoolkit.googleapis.com",      # Identity Platform
    "run.googleapis.com",                   # Cloud Run
    "cloudbuild.googleapis.com",            # For deployment
    "secretmanager.googleapis.com",         # Secret Manager
    "iap.googleapis.com"                    # IAP for OAuth client creation
  ])

  project = var.project_id
  service = each.value
  
  depends_on = [google_billing_project_info.project]
}

# TODO: Identity Platform configuration - temporarily disabled due to quota project issues
# resource "google_identity_platform_config" "default" {
#   project = var.project_id
#
#   sign_in {
#     email {
#       enabled = true
#     }
#
#     anonymous {
#       enabled = false
#     }
#   }
#
#   depends_on = [google_project_service.apis]
# }


# Note: For personal projects, OAuth credentials need to be created manually
# in Google Cloud Console > APIs & Services > Credentials
# This is a GCP limitation - IAP brands require organization membership

# For now, Identity Platform will use default Google OAuth
# You'll need to configure OAuth credentials manually for production use

# Cloud Run service for MCP server
resource "google_cloud_run_v2_service" "mcp_server" {
  name     = "${var.project_id}-server"
  location = var.region
  project  = var.project_id

  template {
    containers {
      # Use exact image digest for guaranteed updates
      image = "gcr.io/${var.project_id}/${var.project_id}-server@${var.image_digest}"

      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }

      env {
        name  = "SERVER_BASE_URL"
        value = var.custom_domain != "" ? "https://${var.custom_domain}" : ""
      }

      env {
        name  = "ALLOWED_USERS"
        value = var.allowed_users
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

    # Service account for Secret Manager access
    service_account = google_service_account.cloud_run.email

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

# Service account for Cloud Run
resource "google_service_account" "cloud_run" {
  project      = var.project_id
  account_id   = "${var.project_id}-sa"
  display_name = "MCP Server Service Account"
}



# Make Cloud Run publicly accessible (required for OAuth)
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

output "env_validation" {
  description = "Environment validation status"
  value = {
    project_id = var.project_id
    status     = "configured"
  }
}

output "identity_platform_config" {
  description = "Identity Platform project config"
  value = {
    project_id = var.project_id
    auth_domain = "${var.project_id}.firebaseapp.com"
  }
}

# Service account for OAuth (100% IAC approach)
resource "google_service_account" "oauth_client" {
  project      = var.project_id
  account_id   = "mcp-oauth-client"
  display_name = "MCP Server OAuth Client"
  description  = "Service account for MCP server OAuth authentication"
}

# Service account key for OAuth client credentials
resource "google_service_account_key" "oauth_client" {
  service_account_id = google_service_account.oauth_client.name
  public_key_type    = "TYPE_X509_PEM_FILE"
}

output "oauth_credentials" {
  description = "100% IAC OAuth credentials for Claude.ai integration"
  value = {
    client_email = google_service_account.oauth_client.email
    client_id    = google_service_account.oauth_client.unique_id
    private_key  = base64decode(google_service_account_key.oauth_client.private_key)
    auth_uri     = "https://accounts.google.com/o/oauth2/auth"
    token_uri    = "https://oauth2.googleapis.com/token"
    project_id   = var.project_id
  }
  sensitive = true
}

variable "custom_domain" {
  description = "Custom domain for MCP server (optional)"
  type        = string
  default     = ""
}

variable "allowed_users" {
  description = "Comma-separated list of allowed user emails (from env var)"
  type        = string
  default     = ""
}

variable "image_digest" {
  description = "Container image digest (from deploy script)"
  type        = string
}

# Generate .env template if it doesn't exist
resource "local_file" "env_template" {
  count = !fileexists(".env") ? 1 : 0
  
  filename = ".env"
  content = templatefile("${path.module}/.env.example", {})
  
  lifecycle {
    ignore_changes = [content]
  }
}

