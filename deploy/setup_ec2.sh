#!/usr/bin/env bash
# Prepare a new Ubuntu server. Run once: sudo bash setup_ec2.sh
set -euo pipefail

apt-get update
apt-get install -y ca-certificates curl
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
. /etc/os-release
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $VERSION_CODENAME stable" \
  > /etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
usermod -aG docker ubuntu

# Swap keeps a small server alive when memory runs short for a moment.
if [ ! -f /swapfile ]; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo "/swapfile none swap sw 0 0" >> /etc/fstab
fi

install -d -o ubuntu -g ubuntu /opt/studypilot /opt/studypilot/backups

# Back up every night at 03:00.
echo "0 3 * * * ubuntu bash /opt/studypilot/deploy/backup.sh >> /opt/studypilot/backups/backup.log 2>&1" \
  > /etc/cron.d/studypilot-backup

echo "Done. Next: put .env in /opt/studypilot (see docs/runbook.md)."
