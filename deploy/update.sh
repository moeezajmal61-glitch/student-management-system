#!/usr/bin/env bash
# Update the live site: pull the latest code from GitHub and rebuild the containers.
# The tests run during the Docker build, so a failing test stops the update.
# Also passes host facts (git commit, EC2 instance, region, public IP) to the
# Deployment status page.
#   Usage (on the server):  bash ~/student-management-system/deploy/update.sh
set -euo pipefail
cd "$(dirname "$0")/.."

git pull --ff-only

export GIT_COMMIT="$(git rev-parse --short HEAD)"
# EC2 instance metadata (IMDSv2); empty values when not running on EC2.
TOKEN="$(curl -s -m 2 -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60' || true)"
meta() { curl -s -m 2 -H "X-aws-ec2-metadata-token: $TOKEN" "http://169.254.169.254/latest/meta-data/$1" || true; }
export INSTANCE_ID="$(meta instance-id)" INSTANCE_TYPE="$(meta instance-type)" CLOUD_REGION="$(meta placement/region)" PUBLIC_IP="$(meta public-ipv4)"

sudo --preserve-env=GIT_COMMIT,INSTANCE_ID,INSTANCE_TYPE,CLOUD_REGION,PUBLIC_IP docker compose up -d --build
sudo docker compose ps
echo "Deployed commit $GIT_COMMIT on ${INSTANCE_ID:-this machine}"
