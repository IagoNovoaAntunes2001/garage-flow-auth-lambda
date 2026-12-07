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

output "notification_queue_url" {
  description = "FIFO queue consumed by the notification function and targeted by the application publisher"
  value       = try(aws_sqs_queue.status_notifications[0].url, null)
}

output "notification_queue_arn" {
  value = try(aws_sqs_queue.status_notifications[0].arn, null)
}

output "notification_dlq_arn" {
  value = try(aws_sqs_queue.status_notifications_dlq[0].arn, null)
}

output "notification_function_arn" {
  value = try(aws_lambda_function.notifications[0].arn, null)
}

output "notification_idempotency_table_name" {
  value = try(aws_dynamodb_table.notification_idempotency[0].name, null)
}
