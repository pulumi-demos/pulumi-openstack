#!/usr/bin/env bash
set -euo pipefail

KEYSTONE_URL="http://127.0.0.1:80/identity/v3"

echo "=== Building and starting DevStack container ==="
echo "    (First run builds the image and runs stack.sh — this takes 20-50 min)"
docker compose up -d --build

echo ""
echo "=== Waiting for Keystone to become ready ==="
echo "    Polling $KEYSTONE_URL ..."

attempts=0
max_attempts=120  # 120 * 30s = 60 min max
while ! curl -sf "$KEYSTONE_URL" > /dev/null 2>&1; do
    attempts=$((attempts + 1))
    if [ "$attempts" -ge "$max_attempts" ]; then
        echo "ERROR: Keystone did not become ready after $((max_attempts * 30))s"
        echo "Check logs: docker logs devstack"
        exit 1
    fi
    echo "    Attempt $attempts/$max_attempts — not ready yet, waiting 30s..."
    sleep 30
done

echo "    Keystone is up!"

echo ""
echo "=== Installing Python dependencies ==="
uv sync

echo ""
echo "=== Configuring Pulumi stack ==="
pulumi stack init dev 2>/dev/null || pulumi stack select dev

pulumi config set openstack:authUrl "$KEYSTONE_URL"
pulumi config set openstack:userName admin
pulumi config set openstack:password superuser --secret
pulumi config set openstack:tenantName admin
pulumi config set openstack:region RegionOne
pulumi config set openstack:insecure true

echo ""
echo "=== Running Pulumi preview ==="
pulumi preview

echo ""
echo "=== Setup complete! ==="
echo "Run 'pulumi up --yes' to deploy."
echo "Horizon dashboard: http://localhost:80 (admin / superuser)"
