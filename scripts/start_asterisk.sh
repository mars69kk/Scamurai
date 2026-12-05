#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="/mnt/c/Projects/JustBuildLah"
mkdir -p "${ROOT_DIR}/recordings"

docker rm -f justbuildlah-asterisk >/dev/null 2>&1 || true

docker run -d \
  --name justbuildlah-asterisk \
  --restart unless-stopped \
  --network host \
  -v "${ROOT_DIR}/asterisk/pjsip.conf:/etc/asterisk/pjsip.conf:ro" \
  -v "${ROOT_DIR}/asterisk/extensions.conf:/etc/asterisk/extensions.conf:ro" \
  -v "${ROOT_DIR}/asterisk/rtp.conf:/etc/asterisk/rtp.conf:ro" \
  -v "${ROOT_DIR}/recordings:/var/spool/asterisk/monitor" \
  justbuildlah-asterisk:latest

echo "Asterisk container started. Checking PJSIP endpoints..."
sleep 2
docker exec justbuildlah-asterisk asterisk -rx "pjsip show endpoints"
