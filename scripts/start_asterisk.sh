#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="/mnt/c/Projects/JustBuildLah"
mkdir -p "${ROOT_DIR}/recordings"

# Load .env safely if present (strips CRLF)
if [ -f "${ROOT_DIR}/.env" ]; then
  set -a
  # shellcheck disable=SC1090
  source <(sed 's/\r$//' "${ROOT_DIR}/.env")
  set +a
fi

TELNYX_CONF="${ROOT_DIR}/asterisk/pjsip_telnyx.conf"
if [ -n "${TELNYX_SIP_USER:-}" ] && [ -n "${TELNYX_SIP_PASSWORD:-}" ]; then
  TELNYX_DOMAIN="${TELNYX_SIP_DOMAIN:-sip.telnyx.com}"
  cat > "${TELNYX_CONF}" <<EOF
; Auto-generated at runtime from .env (gitignored)
[telnyx-reg]
type=registration
transport=transport-udp-telnyx
outbound_auth=telnyx-auth
server_uri=sip:${TELNYX_DOMAIN}
client_uri=sip:${TELNYX_SIP_USER}@${TELNYX_DOMAIN}
contact_user=1001
line=yes
endpoint=telnyx-endpoint
retry_interval=30
expiration=300
auth_rejection_permanent=no

[telnyx-auth]
type=auth
auth_type=userpass
username=${TELNYX_SIP_USER}
password=${TELNYX_SIP_PASSWORD}

[telnyx-aor]
type=aor
contact=sip:${TELNYX_DOMAIN}:5060
qualify_frequency=30

[telnyx-endpoint]
type=endpoint
transport=transport-udp-telnyx
context=from-pstn
disallow=all
allow=ulaw,alaw
outbound_auth=telnyx-auth
aors=telnyx-aor
from_user=${TELNYX_SIP_USER}
from_domain=${TELNYX_DOMAIN}
dtmf_mode=rfc4733
direct_media=no
rtp_symmetric=yes
force_rport=yes
rewrite_contact=yes

[telnyx-identify]
type=identify
endpoint=telnyx-endpoint
match=${TELNYX_DOMAIN}
EOF
  echo "Generated Telnyx outbound SIP registration config for ${TELNYX_SIP_USER}@${TELNYX_DOMAIN}."
else
  cat > "${TELNYX_CONF}" <<EOF
; Telnyx SIP trunk not configured yet. Set TELNYX_SIP_USER and TELNYX_SIP_PASSWORD in .env.
EOF
  echo "Telnyx SIP credentials not set in .env (running Stage 1 MicroSIP mode)."
fi

docker rm -f justbuildlah-asterisk >/dev/null 2>&1 || true

docker run -d \
  --name justbuildlah-asterisk \
  --restart unless-stopped \
  --add-host=host.docker.internal:host-gateway \
  -p 5060:5060/udp \
  -p 5060:5060/tcp \
  -p 5062:5062/udp \
  -p 10000-10020:10000-10020/udp \
  -v "${ROOT_DIR}/asterisk/pjsip.conf:/etc/asterisk/pjsip.conf:ro" \
  -v "${TELNYX_CONF}:/etc/asterisk/pjsip_telnyx.conf:ro" \
  -v "${ROOT_DIR}/asterisk/extensions.conf:/etc/asterisk/extensions.conf:ro" \
  -v "${ROOT_DIR}/asterisk/rtp.conf:/etc/asterisk/rtp.conf:ro" \
  -v "${ROOT_DIR}/recordings:/var/spool/asterisk/monitor" \
  justbuildlah-asterisk:latest

sleep 5
docker exec justbuildlah-asterisk asterisk -rx "module unload chan_sip.so" >/dev/null 2>&1 || true
docker exec justbuildlah-asterisk asterisk -rx "pjsip show endpoints"
docker exec justbuildlah-asterisk asterisk -rx "pjsip show registrations"
