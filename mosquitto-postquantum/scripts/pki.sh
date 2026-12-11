#!/usr/bin/env bash
# Pembuat PKI post-quantum (ML-DSA) memakai OpenSSL di dalam image Docker mqtt-pqc.
#
#   scripts/pki.sh ca                       # sekali saja
#   scripts/pki.sh server <IP-atau-domain>  # sertifikat broker
#   scripts/pki.sh client <nama>            # sertifikat klien
#
# Variabel opsional: ALG (default ML-DSA-65), IMAGE (default mqtt-pqc),
# DOCKER (default "sudo docker")
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
ALG="${ALG:-ML-DSA-65}"
IMAGE="${IMAGE:-mqtt-pqc}"
DOCKER="${DOCKER:-sudo docker}"
EXT=".pki-ext.$$"
trap 'rm -f "$ROOT/$EXT"' EXIT

pq()   { $DOCKER run --rm -v "$ROOT:/work" -w /work --entrypoint openssl "$IMAGE" "$@"; }
own()  { sudo chown -R "$(id -u):$(id -g)" "$@"; }
sign() {  # sign <csr> <crt>
  pq x509 -req -in "$1" -CA certs/ca.crt -CAkey ca-private/ca.key \
    -CAserial ca-private/ca.srl -CAcreateserial -days 825 -extfile "$EXT" -out "$2"
}

case "${1:-}" in
  ca)
    mkdir -p certs ca-private
    pq genpkey -algorithm "$ALG" -out ca-private/ca.key
    pq req -new -x509 -key ca-private/ca.key -subj "/CN=Industrial MQTT PQC CA" -days 3650 \
      -addext "basicConstraints=critical,CA:TRUE" \
      -addext "keyUsage=critical,keyCertSign,cRLSign" \
      -out certs/ca.crt
    own certs/ca.crt ca-private
    echo "CA siap. Pindahkan ca-private/ca.key ke tempat offline setelah semua sertifikat dibuat."
    ;;
  server)
    addr="${2:?pakai: pki.sh server <IP-atau-domain>}"
    if [[ "$addr" =~ ^[0-9.]+$ ]]; then san="IP:$addr"; else san="DNS:$addr"; fi
    printf 'basicConstraints=CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\nsubjectAltName=%s\n' "$san" > "$EXT"
    pq genpkey -algorithm "$ALG" -out certs/server.key
    pq req -new -key certs/server.key -subj "/CN=$addr" -out certs/server.csr
    sign certs/server.csr certs/server.crt
    pq verify -CAfile certs/ca.crt certs/server.crt
    rm -f certs/server.csr
    own certs/server.crt certs/server.key
    echo "Sertifikat broker siap. Jalankan scripts/fix-perms.sh sebelum menyalakan broker."
    ;;
  client)
    name="${2:?pakai: pki.sh client <nama>}"
    [[ "$name" =~ ^[a-z0-9-]+$ ]] || { echo "Nama hanya huruf kecil, angka, dan tanda minus." >&2; exit 1; }
    mkdir -p "clients/$name"
    printf 'basicConstraints=CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=clientAuth\n' > "$EXT"
    pq genpkey -algorithm "$ALG" -out "clients/$name/client.key"
    pq req -new -key "clients/$name/client.key" -subj "/CN=$name" -out "clients/$name/client.csr"
    sign "clients/$name/client.csr" "clients/$name/client.crt"
    pq verify -CAfile certs/ca.crt "clients/$name/client.crt"
    rm -f "clients/$name/client.csr"
    own "clients/$name"
    echo "Siap: clients/$name/client.crt, clients/$name/client.key, dan certs/ca.crt"
    ;;
  *)
    sed -n '2,9p' "$0"
    exit 1
    ;;
esac