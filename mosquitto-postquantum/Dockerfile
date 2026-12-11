FROM debian:trixie-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends mosquitto mosquitto-clients openssl ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && mkdir -p /mosquitto/config /mosquitto/data /mosquitto/certs \
 && chown -R mosquitto:mosquitto /mosquitto/data
CMD ["mosquitto", "-c", "/mosquitto/config/mosquitto.conf"]