output "site_url" {
  description = "Public address of the resume."
  value       = var.domain_name == "" ? "https://${aws_cloudfront_distribution.site.domain_name}" : "https://${var.domain_name}"
}

output "cloudfront_domain_name" {
  description = "Point a CNAME or ALIAS record for domain_name at this."
  value       = aws_cloudfront_distribution.site.domain_name
}

output "distribution_id" {
  value = aws_cloudfront_distribution.site.id
}

output "site_bucket" {
  value = aws_s3_bucket.site.bucket
}
