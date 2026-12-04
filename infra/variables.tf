variable "aws_region" {
  description = "AWS region selected for this project"
  type        = string
  default     = "us-east-2"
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
  description = "Owner tag; keep empty until the cross-repository tagging convention is finalized"
  type        = string
  default     = ""
}

variable "cost_center" {
  description = "Cost-center tag; keep empty until the cross-repository tagging convention is finalized"
  type        = string
  default     = ""
}
