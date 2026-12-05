FROM ubuntu:24.04

RUN apt-get update && \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      asterisk \
      asterisk-core-sounds-en-wav \
      ca-certificates && \
    rm -rf /var/lib/apt/lists/* && \
    mkdir -p /var/spool/asterisk/monitor && \
    chown -R asterisk:asterisk /var/spool/asterisk/monitor

EXPOSE 5060/udp 5060/tcp 10000-10100/udp

CMD ["/usr/sbin/asterisk", "-f", "-U", "asterisk", "-vvv"]
