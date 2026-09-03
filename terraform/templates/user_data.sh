#!/bin/bash
# Runs once when EC2 first boots. Sets up Docker + Nginx.
# Subsequent deployments are handled by GitHub Actions (docker pull + restart).
set -euo pipefail

# ── Install packages ──────────────────────────────────────────────────────────
dnf install -y docker nginx aws-cli
systemctl enable docker nginx
systemctl start docker
usermod -aG docker ec2-user

# ── Nginx reverse proxy ───────────────────────────────────────────────────────
# Proxies port 80 → uvicorn on 8000.
# For HTTPS, run: sudo certbot --nginx after pointing a domain to this server.
cat > /etc/nginx/conf.d/${app_name}.conf << 'NGINX'
server {
    listen 80;
    server_name _;

    # Health check — used by load balancers and monitoring
    location /health {
        proxy_pass         http://127.0.0.1:8000/health;
        proxy_read_timeout 10s;
    }

    # All other traffic → MCP server
    location / {
        proxy_pass             http://127.0.0.1:8000;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
    }
}
NGINX

# Remove the default Nginx site so it doesn't conflict
rm -f /etc/nginx/conf.d/default.conf
systemctl restart nginx
