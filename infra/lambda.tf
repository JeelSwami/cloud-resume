resource "aws_dynamodb_table" "visits" {
  name         = "${var.project}-visits"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "pk"

  attribute {
    name = "pk"
    type = "S"
  }

  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
}

# Salt for the visitor digest. It lives in the Terraform state and in the
# function's environment, nowhere else.
resource "random_password" "hash_salt" {
  length  = 48
  special = false
}

data "archive_file" "visitor_counter" {
  type        = "zip"
  source_dir  = "${path.module}/../lambda/visitor_counter"
  output_path = "${path.module}/build/visitor_counter.zip"
  excludes    = ["__pycache__"]
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "visitor_counter" {
  name               = "${var.project}-visitor-counter"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_cloudwatch_log_group" "visitor_counter" {
  name              = "/aws/lambda/${var.project}-visitor-counter"
  retention_in_days = var.log_retention_days
}

data "aws_iam_policy_document" "visitor_counter" {
  statement {
    sid       = "Table"
    actions   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem"]
    resources = [aws_dynamodb_table.visits.arn]
  }

  statement {
    sid       = "Logs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.visitor_counter.arn}:*"]
  }
}

resource "aws_iam_role_policy" "visitor_counter" {
  name   = "visitor-counter"
  role   = aws_iam_role.visitor_counter.id
  policy = data.aws_iam_policy_document.visitor_counter.json
}

resource "aws_lambda_function" "visitor_counter" {
  function_name    = "${var.project}-visitor-counter"
  role             = aws_iam_role.visitor_counter.arn
  runtime          = "python3.13"
  architectures    = ["arm64"]
  handler          = "handler.handler"
  filename         = data.archive_file.visitor_counter.output_path
  source_code_hash = data.archive_file.visitor_counter.output_base64sha256
  memory_size      = 128
  timeout          = 5

  environment {
    variables = {
      TABLE_NAME = aws_dynamodb_table.visits.name
      HASH_SALT  = random_password.hash_salt.result
    }
  }

  depends_on = [
    aws_cloudwatch_log_group.visitor_counter,
    aws_iam_role_policy.visitor_counter,
  ]
}

# The function URL accepts only requests signed with IAM credentials, and the
# only principal allowed to sign them is the CloudFront distribution.
resource "aws_lambda_function_url" "visitor_counter" {
  function_name      = aws_lambda_function.visitor_counter.function_name
  authorization_type = "AWS_IAM"
}

# Function URLs created since October 2025 need both permissions.
resource "aws_lambda_permission" "cloudfront_invoke_url" {
  statement_id  = "AllowCloudFrontServicePrincipal"
  action        = "lambda:InvokeFunctionUrl"
  function_name = aws_lambda_function.visitor_counter.function_name
  principal     = "cloudfront.amazonaws.com"
  source_arn    = aws_cloudfront_distribution.site.arn
}

resource "aws_lambda_permission" "cloudfront_invoke_function" {
  statement_id  = "AllowCloudFrontServicePrincipalInvokeFunction"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.visitor_counter.function_name
  principal     = "cloudfront.amazonaws.com"
  source_arn    = aws_cloudfront_distribution.site.arn
}
