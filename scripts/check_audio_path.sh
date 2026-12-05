#!/usr/bin/env bash
set -euo pipefail

docker exec justbuildlah-asterisk asterisk -rx "module unload chan_sip.so" || true
docker exec justbuildlah-asterisk asterisk -rx "pjsip show transports"

for host in host.docker.internal 172.19.19.145; do
  if docker exec justbuildlah-asterisk bash -c "exec 3<>/dev/tcp/${host}/9092" 2>/dev/null; then
    echo "BRIDGE_OK: ${host}:9092"
  else
    echo "BRIDGE_FAIL: ${host}:9092"
  fi
done
