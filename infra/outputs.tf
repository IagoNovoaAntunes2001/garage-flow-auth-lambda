output "common_tags" {
  description = "Base tags that will be applied by this repository"
  value       = local.common_tags
}

output "auth_lambda_arn" {
  description = "Consumed read-only by the platform gateway state"
  value       = try(aws_lambda_function.auth[0].arn, null)
}

output "auth_lambda_invoke_arn" {
  description = "API Gateway integration URI; never an HTTP function URL"
  value       = try(aws_lambda_function.auth[0].invoke_arn, null)
}

output "authorizer_lambda_arn" {
  value = try(aws_lambda_function.authorizer[0].arn, null)
}

output "authorizer_lambda_invoke_arn" {
  value = try(aws_lambda_function.authorizer[0].invoke_arn, null)
}
