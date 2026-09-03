output "elastic_ip" {
  description = "Server public IP — whitelist this in BestNotes Settings → APIs before going live"
  value       = aws_eip.app.public_ip
}

output "ecr_repository_url" {
  description = "ECR image URL — add as ECR_REGISTRY secret in GitHub"
  value       = aws_ecr_repository.app.repository_url
}

output "github_actions_role_arn" {
  description = "IAM role ARN for GitHub Actions OIDC — add as AWS_ROLE_ARN secret in GitHub"
  value       = aws_iam_role.github_actions.arn
}

output "ssh_command" {
  description = "SSH into the server"
  value       = "ssh -i <your-key>.pem ec2-user@${aws_eip.app.public_ip}"
}

output "health_check_url" {
  description = "Verify the server is running"
  value       = "http://${aws_eip.app.public_ip}/health"
}
