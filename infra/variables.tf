variable "project" {
  description = "Name prefix for every resource."
  type        = string
  default     = "cloud-resume"
}

variable "aws_region" {
  description = "Region for the bucket, the Lambda function and the table. CloudFront itself is global."
  type        = string
  default     = "eu-central-1"
}

variable "domain_name" {
  description = "Optional custom domain, for example cv.example.org. Leave empty to use the cloudfront.net address."
  type        = string
  default     = ""
}

variable "acm_certificate_arn" {
  description = "ACM certificate for domain_name. It must live in us-east-1, which is where CloudFront reads certificates. Required when domain_name is set."
  type        = string
  default     = ""

  validation {
    condition     = var.acm_certificate_arn == "" || can(regex("^arn:aws:acm:us-east-1:", var.acm_certificate_arn))
    error_message = "The certificate must be an ACM certificate in us-east-1."
  }
}

variable "price_class" {
  description = "PriceClass_100 serves from Europe and North America only, which is the cheapest class."
  type        = string
  default     = "PriceClass_100"
}

variable "log_retention_days" {
  description = "How long to keep the Lambda function's CloudWatch logs."
  type        = number
  default     = 14
}
