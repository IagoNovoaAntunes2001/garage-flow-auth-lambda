locals {
  common_tags = merge(
    {
      project = var.project
      env     = var.environment
      service = var.service
    },
    var.owner != "" ? { owner = var.owner } : {},
    var.cost_center != "" ? { "cost-center" = var.cost_center } : {},
  )
}

locals {
  auth_function_name = "${var.project}-${var.environment}-customer-auth"
}

data "aws_iam_policy_document" "auth_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_cloudwatch_log_group" "auth" {
  count             = var.enable_customer_auth ? 1 : 0
  name              = "/aws/lambda/${local.auth_function_name}"
  retention_in_days = var.log_retention_days
}

resource "aws_iam_role" "auth" {
  count              = var.enable_customer_auth ? 1 : 0
  name               = "${local.auth_function_name}-execution"
  assume_role_policy = data.aws_iam_policy_document.auth_assume.json
}

data "aws_iam_policy_document" "auth_runtime" {
  count = var.enable_customer_auth ? 1 : 0

  statement {
    sid       = "WriteOwnLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.auth[0].arn}:*"]
  }

  statement {
    sid       = "ReadOnlyAuthSecrets"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [var.customer_jwt_secret_arn, var.readonly_credentials_secret_arn]
  }

  dynamic "statement" {
    for_each = length(var.secret_kms_key_arns) > 0 ? [1] : []
    content {
      sid       = "DecryptAuthSecrets"
      actions   = ["kms:Decrypt"]
      resources = var.secret_kms_key_arns
      condition {
        test     = "StringLike"
        variable = "kms:ViaService"
        values   = ["secretsmanager.${var.aws_region}.amazonaws.com"]
      }
    }
  }
}

resource "aws_iam_role_policy" "auth_runtime" {
  count  = var.enable_customer_auth ? 1 : 0
  name   = "auth-runtime"
  role   = aws_iam_role.auth[0].id
  policy = data.aws_iam_policy_document.auth_runtime[0].json
}

# Private RDS requires Lambda Hyperplane ENIs; the AWS managed VPC policy
# grants EC2 network-interface operations that cannot all be resource-scoped.
resource "aws_iam_role_policy_attachment" "auth_vpc" {
  count      = var.enable_customer_auth ? 1 : 0
  role       = aws_iam_role.auth[0].name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

resource "aws_security_group" "auth" {
  count       = var.enable_customer_auth ? 1 : 0
  name        = "${local.auth_function_name}-egress"
  description = "Customer auth Lambda to private PostgreSQL"
  vpc_id      = var.vpc_id
}

resource "aws_vpc_security_group_egress_rule" "auth_to_database" {
  count                        = var.enable_customer_auth ? 1 : 0
  security_group_id            = aws_security_group.auth[0].id
  referenced_security_group_id = var.database_security_group_id
  ip_protocol                  = "tcp"
  from_port                    = var.database_port
  to_port                      = var.database_port
}

resource "aws_vpc_security_group_egress_rule" "auth_to_secrets_endpoint" {
  count                        = var.enable_customer_auth ? 1 : 0
  security_group_id            = aws_security_group.auth[0].id
  referenced_security_group_id = var.secrets_manager_endpoint_security_group_id
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
}

resource "aws_vpc_security_group_ingress_rule" "database_from_auth" {
  count                        = var.enable_customer_auth ? 1 : 0
  security_group_id            = var.database_security_group_id
  referenced_security_group_id = aws_security_group.auth[0].id
  ip_protocol                  = "tcp"
  from_port                    = var.database_port
  to_port                      = var.database_port
}

resource "aws_vpc_security_group_ingress_rule" "secrets_endpoint_from_auth" {
  count                        = var.enable_customer_auth ? 1 : 0
  security_group_id            = var.secrets_manager_endpoint_security_group_id
  referenced_security_group_id = aws_security_group.auth[0].id
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
}

resource "aws_lambda_function" "auth" {
  count                          = var.enable_customer_auth ? 1 : 0
  function_name                  = local.auth_function_name
  role                           = aws_iam_role.auth[0].arn
  handler                        = "garage_flow_auth.handler.lambda_handler"
  runtime                        = "python3.12"
  architectures                  = ["x86_64"]
  filename                       = var.package_path
  source_code_hash               = filebase64sha256(var.package_path)
  timeout                        = 10
  memory_size                    = 256
  reserved_concurrent_executions = 2

  vpc_config {
    subnet_ids         = var.private_subnet_ids
    security_group_ids = [aws_security_group.auth[0].id]
  }

  environment {
    variables = {
      JWT_SECRET_ARN          = var.customer_jwt_secret_arn
      DATABASE_SECRET_ARN     = var.readonly_credentials_secret_arn
      DATABASE_HOST           = var.database_host
      DATABASE_CA_BUNDLE_PATH = var.database_ca_bundle_path
      DATABASE_NAME           = var.database_name
      DATABASE_PORT           = tostring(var.database_port)
      JWT_ISSUER              = "garage-flow-customer"
      JWT_AUDIENCE            = "garage-flow-api"
      TOKEN_TTL_SECONDS       = "900"
    }
  }

  depends_on = [aws_iam_role_policy.auth_runtime, aws_iam_role_policy_attachment.auth_vpc, aws_cloudwatch_log_group.auth]

  lifecycle {
    precondition {
      condition = (
        var.aws_region != "" && var.vpc_id != "" && length(var.private_subnet_ids) >= 2 &&
        var.database_security_group_id != "" && var.secrets_manager_endpoint_security_group_id != "" &&
        var.database_host != "" && var.database_ca_bundle_path != "" &&
        var.database_name != "" && var.customer_jwt_secret_arn != "" && var.admin_jwt_secret_arn != "" &&
        var.readonly_credentials_secret_arn != "" && var.package_path != ""
      )
      error_message = "Supply the approved Region, private network, database, secret ARNs and built zip before enabling auth."
    }
  }
}

resource "aws_cloudwatch_log_group" "authorizer" {
  count             = var.enable_customer_auth ? 1 : 0
  name              = "/aws/lambda/${var.project}-${var.environment}-jwt-authorizer"
  retention_in_days = var.log_retention_days
}

resource "aws_iam_role" "authorizer" {
  count              = var.enable_customer_auth ? 1 : 0
  name               = "${var.project}-${var.environment}-jwt-authorizer"
  assume_role_policy = data.aws_iam_policy_document.auth_assume.json
}

data "aws_iam_policy_document" "authorizer" {
  count = var.enable_customer_auth ? 1 : 0
  statement {
    sid       = "OwnLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.authorizer[0].arn}:*"]
  }
  statement {
    sid       = "ReadJwtSigningKeys"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [var.admin_jwt_secret_arn, var.customer_jwt_secret_arn]
  }
  dynamic "statement" {
    for_each = length(var.secret_kms_key_arns) > 0 ? [1] : []
    content {
      sid       = "DecryptJwtKeys"
      actions   = ["kms:Decrypt"]
      resources = var.secret_kms_key_arns
      condition {
        test     = "StringLike"
        variable = "kms:ViaService"
        values   = ["secretsmanager.${var.aws_region}.amazonaws.com"]
      }
    }
  }
}

resource "aws_iam_role_policy" "authorizer" {
  count  = var.enable_customer_auth ? 1 : 0
  name   = "authorizer-runtime"
  role   = aws_iam_role.authorizer[0].id
  policy = data.aws_iam_policy_document.authorizer[0].json
}

resource "aws_lambda_function" "authorizer" {
  count            = var.enable_customer_auth ? 1 : 0
  function_name    = "${var.project}-${var.environment}-jwt-authorizer"
  role             = aws_iam_role.authorizer[0].arn
  handler          = "garage_flow_auth.authorizer.lambda_handler"
  runtime          = "python3.12"
  architectures    = ["x86_64"]
  filename         = var.package_path
  source_code_hash = filebase64sha256(var.package_path)
  timeout          = 10
  memory_size      = 128

  environment {
    variables = {
      JWT_ADMIN_SECRET_ARN    = var.admin_jwt_secret_arn
      JWT_CUSTOMER_SECRET_ARN = var.customer_jwt_secret_arn
      JWT_ADMIN_ISSUER        = "garage-flow"
      JWT_CUSTOMER_ISSUER     = "garage-flow-customer"
      JWT_CUSTOMER_AUDIENCE   = "garage-flow-api"
    }
  }

  depends_on = [aws_iam_role_policy.authorizer, aws_cloudwatch_log_group.authorizer]
}

locals {
  notification_function_name = "${var.project}-${var.environment}-status-notifications"
  notification_queue_name    = "${var.project}-${var.environment}-status-notifications.fifo"
}

resource "aws_sqs_queue" "status_notifications_dlq" {
  count                      = var.enable_notifications ? 1 : 0
  name                       = "${var.project}-${var.environment}-status-notifications-dlq.fifo"
  fifo_queue                 = true
  sqs_managed_sse_enabled    = true
  message_retention_seconds  = 1209600
  visibility_timeout_seconds = 180
  tags                       = local.common_tags
}

resource "aws_sqs_queue" "status_notifications" {
  count                       = var.enable_notifications ? 1 : 0
  name                        = local.notification_queue_name
  fifo_queue                  = true
  sqs_managed_sse_enabled     = true
  content_based_deduplication = false
  message_retention_seconds   = 345600
  visibility_timeout_seconds  = 180
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.status_notifications_dlq[0].arn
    maxReceiveCount     = 5
  })
  tags = local.common_tags
}

data "aws_iam_policy_document" "notification_queue_tls" {
  count = var.enable_notifications ? 1 : 0

  statement {
    sid       = "DenyInsecureTransport"
    effect    = "Deny"
    actions   = ["sqs:*"]
    resources = [aws_sqs_queue.status_notifications[0].arn]

    principals {
      type        = "*"
      identifiers = ["*"]
    }

    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

data "aws_iam_policy_document" "notification_dlq_tls" {
  count = var.enable_notifications ? 1 : 0

  statement {
    sid       = "DenyInsecureTransport"
    effect    = "Deny"
    actions   = ["sqs:*"]
    resources = [aws_sqs_queue.status_notifications_dlq[0].arn]

    principals {
      type        = "*"
      identifiers = ["*"]
    }

    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_sqs_queue_policy" "status_notifications" {
  count     = var.enable_notifications ? 1 : 0
  queue_url = aws_sqs_queue.status_notifications[0].url
  policy    = data.aws_iam_policy_document.notification_queue_tls[0].json
}

resource "aws_sqs_queue_policy" "status_notifications_dlq" {
  count     = var.enable_notifications ? 1 : 0
  queue_url = aws_sqs_queue.status_notifications_dlq[0].url
  policy    = data.aws_iam_policy_document.notification_dlq_tls[0].json
}

resource "aws_dynamodb_table" "notification_idempotency" {
  count                       = var.enable_notifications ? 1 : 0
  name                        = "${var.project}-${var.environment}-notification-idempotency"
  billing_mode                = "PAY_PER_REQUEST"
  hash_key                    = "event_id"
  deletion_protection_enabled = true
  table_class                 = "STANDARD"
  tags                        = local.common_tags

  attribute {
    name = "event_id"
    type = "S"
  }

  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
}

resource "aws_sesv2_email_identity" "notifications" {
  count          = var.enable_notifications ? 1 : 0
  email_identity = var.notification_sender_email
  tags           = local.common_tags
}

resource "aws_cloudwatch_log_group" "notifications" {
  count             = var.enable_notifications ? 1 : 0
  name              = "/aws/lambda/${local.notification_function_name}"
  retention_in_days = var.log_retention_days
  tags              = local.common_tags
}

resource "aws_iam_role" "notifications" {
  count              = var.enable_notifications ? 1 : 0
  name               = "${local.notification_function_name}-execution"
  assume_role_policy = data.aws_iam_policy_document.auth_assume.json
  tags               = local.common_tags
}

data "aws_iam_policy_document" "notifications" {
  count = var.enable_notifications ? 1 : 0

  statement {
    sid       = "WriteOwnLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.notifications[0].arn}:*"]
  }

  statement {
    sid = "ConsumeNotificationQueue"
    actions = [
      "sqs:ChangeMessageVisibility",
      "sqs:DeleteMessage",
      "sqs:GetQueueAttributes",
      "sqs:ReceiveMessage",
    ]
    resources = [aws_sqs_queue.status_notifications[0].arn]
  }

  statement {
    sid = "MaintainNotificationIdempotency"
    actions = [
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:UpdateItem",
    ]
    resources = [aws_dynamodb_table.notification_idempotency[0].arn]
  }

  statement {
    sid       = "SendApprovedNotificationEmail"
    actions   = ["ses:SendEmail"]
    resources = [aws_sesv2_email_identity.notifications[0].arn]
  }
}

resource "aws_iam_role_policy" "notifications" {
  count  = var.enable_notifications ? 1 : 0
  name   = "notifications-runtime"
  role   = aws_iam_role.notifications[0].id
  policy = data.aws_iam_policy_document.notifications[0].json
}

resource "aws_lambda_function" "notifications" {
  count            = var.enable_notifications ? 1 : 0
  function_name    = local.notification_function_name
  role             = aws_iam_role.notifications[0].arn
  handler          = "garage_flow_auth.notification_handler.lambda_handler"
  runtime          = "python3.12"
  architectures    = ["x86_64"]
  filename         = var.package_path
  source_code_hash = filebase64sha256(var.package_path)
  timeout          = 30
  memory_size      = 256

  environment {
    variables = {
      NOTIFICATION_SENDER_EMAIL      = var.notification_sender_email
      NOTIFICATION_IDEMPOTENCY_TABLE = aws_dynamodb_table.notification_idempotency[0].name
    }
  }

  depends_on = [aws_iam_role_policy.notifications, aws_cloudwatch_log_group.notifications]

  lifecycle {
    precondition {
      condition     = var.package_path != "" && var.notification_sender_email != ""
      error_message = "Supply the built zip and approved sender identity before enabling notifications."
    }
  }
}

resource "aws_lambda_event_source_mapping" "status_notifications" {
  count                   = var.enable_notifications ? 1 : 0
  event_source_arn        = aws_sqs_queue.status_notifications[0].arn
  function_name           = aws_lambda_function.notifications[0].arn
  batch_size              = 10
  enabled                 = true
  function_response_types = ["ReportBatchItemFailures"]

  scaling_config {
    maximum_concurrency = 5
  }
}
