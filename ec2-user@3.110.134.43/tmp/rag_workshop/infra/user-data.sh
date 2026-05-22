#!/bin/bash
# EC2 first-boot: Docker, data volume, clone repo placeholder.
# Complete app setup via steps.md (clone repo, .env, compose up).
set -euxo pipefail

REGION="ap-south-1"
APP_DIR="/opt/rag-workshop"
DATA_DIR="/var/lib/rag"

dnf update -y
dnf install -y docker git
systemctl enable docker
systemctl start docker
usermod -aG docker ec2-user

mkdir -p "${DATA_DIR}/chroma" "${DATA_DIR}/app"
chown -R ec2-user:ec2-user "${DATA_DIR}"

# Docker Compose v2 plugin
mkdir -p /usr/local/lib/docker/cli-plugins
curl -SL "https://github.com/docker/compose/releases/download/v2.32.4/docker-compose-linux-$(uname -m)" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
chmod +x /usr/local/lib/docker/cli-plugins/docker-compose

echo "Bootstrap complete. SSH in, clone repo to ${APP_DIR}, follow steps.md"
