#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 24.04 EC2 instance: installs Docker and starts the app.
#   Usage:  bash ec2-setup.sh https://github.com/<user>/student-management-system.git
set -euo pipefail
REPO_URL="${1:?Usage: bash ec2-setup.sh <github-repo-url>}"
APP_DIR="$HOME/student-management-system"

echo "==> 1/5 Swap (2 GB) so the Docker build fits on a small instance"
if ! sudo swapon --show | grep -q /swapfile; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab > /dev/null
fi

echo "==> 2/5 Docker Engine + Compose plugin"
if ! command -v docker > /dev/null; then
  curl -fsSL https://get.docker.com | sudo sh
fi
sudo usermod -aG docker "$USER"

echo "==> 3/5 Get the code from GitHub"
[ -d "$APP_DIR/.git" ] || git clone "$REPO_URL" "$APP_DIR"
cd "$APP_DIR"
git pull --ff-only

echo "==> 4/5 Server secrets in .env (not in GitHub)"
if [ ! -f .env ]; then
  cat > .env <<ENVEOF
SECRET_KEY=$(openssl rand -hex 32)
ADMIN_USERNAME=admin
ADMIN_PASSWORD=admin-$(openssl rand -hex 3)
DB_PASSWORD=$(openssl rand -hex 16)
APP_PORT=80
ENVEOF
  chmod 600 .env
fi

echo "==> 5/5 Build the image and start the containers"
sudo docker compose up -d --build
sudo docker compose ps

PUBLIC_IP=$(curl -s https://checkip.amazonaws.com || echo "<EC2-PUBLIC-IP>")
echo
echo "  Website : http://$PUBLIC_IP"
echo "  Login   : admin / $(grep ADMIN_PASSWORD .env | cut -d= -f2)"
echo
echo "Sample data (optional): sudo docker compose exec web python seed.py"
