terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  # Uncomment to store state in S3 (recommended for team use):
  # backend "s3" {
  #   bucket  = "your-tfstate-bucket"
  #   key     = "bestnotes-mcp/terraform.tfstate"
  #   region  = "us-east-2"
  #   encrypt = true
  # }
}

provider "aws" {
  region = var.aws_region
}

# Current AWS account — used in IAM policy ARNs
data "aws_caller_identity" "current" {}

# Default VPC — avoids needing to create networking from scratch
data "aws_vpc" "default" {
  default = true
}

# Latest Amazon Linux 2023 x86_64 AMI
data "aws_ami" "amazon_linux_2023" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }
}
