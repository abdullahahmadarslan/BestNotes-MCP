resource "aws_security_group" "app" {
  name        = "${var.app_name}-sg"
  description = "BestNotes MCP — allow HTTPS inbound, SSH from admin, all outbound"
  vpc_id      = data.aws_vpc.default.id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "HTTP (redirect to HTTPS after certbot setup)"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "SSH — restrict this to your IP in production"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.allowed_ssh_cidr]
  }

  egress {
    description = "All outbound — needed for ECR, Secrets Manager, BestNotes API"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "${var.app_name}-sg" }
}

resource "aws_instance" "app" {
  ami                    = data.aws_ami.amazon_linux_2023.id
  instance_type          = var.instance_type
  key_name               = var.key_name
  vpc_security_group_ids = [aws_security_group.app.id]
  iam_instance_profile   = aws_iam_instance_profile.ec2.name

  # Re-run user_data if the script changes (destroys + recreates instance)
  user_data_replace_on_change = true
  user_data = templatefile("${path.module}/templates/user_data.sh", {
    app_name = var.app_name
  })

  root_block_device {
    volume_size           = 20
    volume_type           = "gp3"
    delete_on_termination = true
  }

  tags = { Name = var.app_name }
}

# Static public IP — give this to BestNotes admin for IP whitelisting
resource "aws_eip" "app" {
  instance = aws_instance.app.id
  domain   = "vpc"

  # Prevent accidental replacement — losing the EIP breaks BestNotes whitelisting
  lifecycle {
    prevent_destroy = true
  }

  tags = { Name = "${var.app_name}-eip" }
}
