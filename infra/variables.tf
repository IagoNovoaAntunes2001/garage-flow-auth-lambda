variable "aws_region" {
  description = "Selected Region confirmed in AWS Settings; required when enabling resources"
  type        = string
  default     = ""
}

variable "approved_project_account_id" {
  description = "AWS account ID inside the approved Garage Flow project; used only to block the wrong project"
  type        = string
  default     = ""
}

variable "enable_customer_auth" {
  description = "Opt-in only after project, selected Region, costs, backend and plan checkpoint"
  type        = bool
  default     = false

  validation {
    condition     = !var.enable_customer_auth || can(regex("^[0-9]{12}$", var.approved_project_account_id))
    error_message = "Supply the approved Garage Flow project account ID before enabling auth."
  }
}

variable "package_path" {
  description = "Absolute path to the locally built, verified Lambda zip"
  type        = string
  default     = ""
}

variable "vpc_id" {
  type    = string
  default = ""
}

variable "private_subnet_ids" {
  type    = list(string)
  default = []
}

variable "database_security_group_id" {
  type    = string
  default = ""
}

variable "secrets_manager_endpoint_security_group_id" {
  description = "Platform-owned private Secrets Manager interface endpoint SG (443 ingress from Lambda SG required)"
  type        = string
  default     = ""
}

variable "database_host" {
  type    = string
  default = ""
}

variable "database_ca_bundle_path" {
  description = "Absolute path inside the zip to the verified RDS CA bundle"
  type        = string
  default     = ""
}

variable "database_name" {
  type    = string
  default = ""
}

variable "database_port" {
  type    = number
  default = 5432
}

variable "customer_jwt_secret_arn" {
  type    = string
  default = ""
}

variable "admin_jwt_secret_arn" {
  description = "Existing ADMIN JWT signing secret ARN, never its plaintext value"
  type        = string
  default     = ""
}

variable "readonly_credentials_secret_arn" {
  type    = string
  default = ""
}

variable "secret_kms_key_arns" {
  description = "CMK ARNs if auth secrets use customer-managed KMS keys"
  type        = list(string)
  default     = []
}


variable "enable_notifications" {
  description = "Opt-in only after sender identity, SES sandbox strategy, cost and deploy checkpoint are approved"
  type        = bool
  default     = false

  validation {
    condition     = !var.enable_notifications || can(regex("^[^@\\s]+@[^@\\s]+$", var.notification_sender_email))
    error_message = "Supply the approved notification sender email before enabling notifications."
  }
}

variable "notification_sender_email" {
  description = "Verified SES sender identity address; the address itself is not a secret but must be explicitly approved"
  type        = string
  default     = ""
}

variable "log_retention_days" {
  type    = number
  default = 14
}

variable "project" {
  description = "Project tag applied to all resources"
  type        = string
  default     = "garage-flow"
}

variable "service" {
  description = "Service/repository tag applied to resources owned here"
  type        = string
  default     = "garage-flow-auth"
}

variable "environment" {
  description = "Logical environment or shared partition represented by this configuration"
  type        = string
  default     = "homologacao"

  validation {
    condition     = contains(["homologacao", "producao", "shared"], var.environment)
    error_message = "Environment must be homologacao, producao or shared."
  }
}

variable "owner" {
  description = "Owner tag approved for all Garage Flow resources"
  type        = string
  default     = "garage-flow-team"
}

variable "cost_center" {
  description = "Cost-center tag approved for all Garage Flow resources"
  type        = string
  default     = "fiap-soat"
}
