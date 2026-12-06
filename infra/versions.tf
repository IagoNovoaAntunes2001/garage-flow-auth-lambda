terraform {
  required_version = ">= 1.11.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.71.0"
    }
  }
}

provider "aws" {
  # Dummy Region is used only for offline, zero-resource plans.
  region              = var.enable_customer_auth ? var.aws_region : "us-east-2"
  allowed_account_ids = var.enable_customer_auth ? [var.approved_project_account_id] : null

  skip_credentials_validation = !var.enable_customer_auth
  skip_requesting_account_id  = !var.enable_customer_auth
  skip_metadata_api_check     = !var.enable_customer_auth

  default_tags {
    tags = local.common_tags
  }
}
