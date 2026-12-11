#!/usr/bin/env bash
# Membuktikan handshake memakai ML-KEM (X25519MLKEM768) dan ML-DSA.
#   scripts/verify.sh <nama-klien> <IP-atau-domain-broker>
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
name="${1:?pakai: verify.sh <nama-klien> <IP-atau-domain-broker>}"
addr="${2:?pakai: verify.sh <nama-klien> <IP-atau-domain-broker>}"
if [[ "$addr" =~ ^[0-9.]+$ ]]; then check=(-verify_ip "$addr"); else check=(-verify_hostname "$addr"); fi

sudo docker run --rm --network host -v "$ROOT:/work" -w /work --entrypoint openssl mqtt-pqc \
  s_client -connect "$addr:8883" -tls1_3 -groups X25519MLKEM768 \
  -CAfile certs/ca.crt -cert "clients/$name/client.crt" -key "clients/$name/client.key" \
  "${check[@]}" -verify_return_error -brief </dev/null 2>&1 \
  | grep -E "Protocol version|Ciphersuite|Signature type|Verification|Negotiated|rror" || true

echo
echo "Yang diharapkan: TLSv1.3, Signature type: mldsa65, Verification: OK,"
echo "Negotiated TLS1.3 group: X25519MLKEM768"