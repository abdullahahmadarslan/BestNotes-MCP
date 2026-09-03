variable "aws_region" {
  description = "AWS region to deploy into"
  type        = string
  default     = "us-east-2"
}

variable "app_name" {
  description = "Name prefix applied to every AWS resource"
  type        = string
  default     = "bestnotes-mcp"
}

variable "instance_type" {
  description = "EC2 instance type. t3.small handles this I/O-bound workload well."
  type        = string
  default     = "t3.small"
}

variable "key_name" {
  description = "Name of an existing EC2 key pair for SSH access"
  type        = string
}

variable "allowed_ssh_cidr" {
  description = "CIDR allowed to SSH to EC2. Restrict to your IP in production."
  type        = string
  default     = "0.0.0.0/0"
}

variable "bestnotes_secret_name" {
  description = "AWS Secrets Manager secret holding BESTNOTES_PUBLIC_KEY and BESTNOTES_PRIVATE_KEY"
  type        = string
  default     = "bestnotes/api-keys"
}

variable "github_repo" {
  description = "GitHub repo in 'owner/repo' format — used to scope the OIDC trust for CI/CD"
  type        = string
  # e.g. "abdullahahmadarslan/BestNotes-MCP"
}

variable "mcp_server_url" {
  description = "Public HTTPS URL of the deployed server, e.g. https://mcp.yourclinic.com — sets MCP_SERVER_URL to enable OAuth"
  type        = string
  default     = ""
}
