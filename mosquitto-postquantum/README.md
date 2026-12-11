# mqtt-pqc

Broker MQTT Mosquitto di Docker dengan TLS 1.3, mutual TLS, key exchange hybrid ML-KEM (`X25519MLKEM768`), dan sertifikat ML-DSA-65. Disusun dari praktik langsung di lab. Bagian yang belum diuji ditandai di tabel status.

## Cara kerja

Mosquitto tidak punya kode post-quantum. Ia hanya meneruskan konfigurasi TLS ke OpenSSL, dan **OpenSSL 3.5 ke atas** yang menjalankan algoritmanya.

```
Klien (OpenSSL 3.5+) <==== TLS 1.3 ====> Mosquitto
                                             |
                                         libssl = OpenSSL 3.5 (di dalam image Docker)
                                             +-- ML-KEM-768 + X25519  -> key exchange
                                             +-- ML-DSA-65            -> tanda tangan sertifikat
```

| Fungsi | Algoritma | Berbentuk file? |
|---|---|---|
| Key exchange | `X25519MLKEM768` (hybrid ML-KEM-768 + X25519), hanya di TLS 1.3 | Tidak. Dinegosiasikan di tiap koneksi, aktif otomatis di OpenSSL 3.5 |
| Autentikasi broker dan klien | ML-DSA-65 | Ya: `ca.crt`, `server.crt/.key`, `client.crt/.key` |
| Enkripsi data | AES-256-GCM | Tidak |

- **ML-KEM** menyepakati kunci rahasia antara klien dan broker. Digabung dengan X25519 (hybrid), jadi tetap aman selama salah satunya belum terpecahkan. Ini melindungi dari penyadap yang merekam trafik hari ini untuk dibuka kelak (*harvest now, decrypt later*).
- **ML-DSA** adalah tanda tangan digital pada sertifikat dan handshake, untuk membuktikan identitas. Ini melindungi dari pemalsuan identitas oleh komputer kuantum.
- **Mutual TLS**: klien wajib punya sertifikat. CN sertifikat menjadi username dan dasar ACL, jadi tidak ada username dan password.
- **ACL** (hak akses topik) terpisah dari TLS dan dicek di tingkat MQTT.

Konsekuensinya: klien harus memakai pustaka TLS yang mendukung ML-DSA. Lihat [docs/troubleshooting.md](docs/troubleshooting.md#kompatibilitas-klien).

## Prasyarat

- Server Linux dengan Docker (dan `docker compose`, kalau mau memakai compose) serta akses `sudo`
- Port TCP 8883 terjangkau oleh klien
- Klien dengan OpenSSL 3.5 atau lebih baru

## Instalasi

Jalankan semua perintah dari folder ini, di server. Ganti `192.168.1.10` dengan IP atau domain broker.

```bash
chmod +x scripts/*.sh

# 1. Build image, lalu pastikan OpenSSL-nya mendukung ML-KEM dan ML-DSA
sudo docker build -t mqtt-pqc .
sudo docker run --rm --entrypoint openssl mqtt-pqc version
sudo docker run --rm --entrypoint openssl mqtt-pqc list -kem-algorithms | grep -i ml-kem
sudo docker run --rm --entrypoint openssl mqtt-pqc list -signature-algorithms | grep -i ml-dsa

# 2. PKI: CA, sertifikat broker, sertifikat klien pertama
scripts/pki.sh ca
scripts/pki.sh server 192.168.1.10
scripts/pki.sh client gw-001

# 3. Atur pemilik server.key dan acl (user "mosquitto" di dalam container)
scripts/fix-perms.sh

# 4. Jalankan broker
sudo docker compose up -d
sudo docker ps --filter name=mqtt-pqc
sudo docker logs mqtt-pqc

# 5. Buktikan PQC benar-benar terpakai
scripts/verify.sh gw-001 192.168.1.10
```

Langkah 1 harus menunjukkan OpenSSL 3.5 atau lebih baru, dengan `ML-KEM-512/768/1024` dan `ML-DSA-44/65/87` di daftar. Kalau tidak, berhenti di situ.

Tanpa `docker compose`, jalankan dengan:

```bash
sudo docker run -d --name mqtt-pqc --restart always -p 8883:8883 \
  -v $PWD/config/mosquitto.conf:/mosquitto/config/mosquitto.conf:ro \
  -v $PWD/config/acl:/mosquitto/config/acl:ro \
  -v $PWD/certs:/mosquitto/certs:ro \
  -v mqtt-data:/mosquitto/data \
  mqtt-pqc
```

Hasil `verify.sh` yang benar:

```
Protocol version: TLSv1.3
Ciphersuite: TLS_AES_256_GCM_SHA384
Signature type: mldsa65
Verification: OK
Negotiated TLS1.3 group: X25519MLKEM768
```

### Tes publish dan subscribe

Dua terminal, memakai OpenSSL di dalam image:

```bash
# Terminal 1: subscribe
sudo docker run --rm --network host -v "$PWD:/work" -w /work --entrypoint mosquitto_sub mqtt-pqc \
  -h 192.168.1.10 -p 8883 --cafile certs/ca.crt \
  --cert clients/gw-001/client.crt --key clients/gw-001/client.key \
  --tls-version tlsv1.3 -t 'plant/gw-001/#' -v

# Terminal 2: publish
sudo docker run --rm --network host -v "$PWD:/work" -w /work --entrypoint mosquitto_pub mqtt-pqc \
  -h 192.168.1.10 -p 8883 --cafile certs/ca.crt \
  --cert clients/gw-001/client.crt --key clients/gw-001/client.key \
  --tls-version tlsv1.3 -t plant/gw-001/test -m "halo pqc"
```

Terminal 1 harus menampilkan `plant/gw-001/test halo pqc`.

## Dokumentasi lanjutan

- [docs/client-certificates.md](docs/client-certificates.md): membuat dan membagikan sertifikat klien baru
- [docs/acl.md](docs/acl.md): mengatur hak akses topik, termasuk membuka akses ke semua topik
- [docs/troubleshooting.md](docs/troubleshooting.md): masalah yang pernah ditemui dan kompatibilitas klien

## Catatan keamanan

- `ca-private/ca.key` disimpan offline dan tidak di-mount ke container.
- `client.key` hanya berada di perangkat pemiliknya.
- Jangan commit kunci, sertifikat asli, atau CA ke Git (lihat `.gitignore`). Kalau kunci sempat ter-commit, anggap bocor dan buat ulang CA dan sertifikatnya.
- Buka hanya port 8883, dan jangan membukanya ke internet tanpa pertimbangan.
- Sertifikat broker dan klien berlaku 825 hari, CA 10 tahun. Catat tanggal kedaluwarsanya.

## Status pengujian

| Item | Status |
|---|---|
| Image dengan OpenSSL 3.5 mendukung ML-KEM dan ML-DSA | Diuji |
| TLS 1.3 dengan `X25519MLKEM768`, tanda tangan `mldsa65`, `Verification: OK` | Diuji (`s_client`) |
| Mutual TLS dan CN sebagai username | Diuji |
| Publish dan subscribe dengan sertifikat ML-DSA | Diuji |
| ACL menolak (`RC:135`) dan menerima | Diuji |
| Klien `mosquitto_pub/sub`, Python paho (OpenSSL 3.5+) | Diuji |
| MQTT Explorer | Diuji: **tidak kompatibel** |
| ESP32 dan gateway industri | Belum diuji |
| Opsi `ecdh_curve` untuk memaksa grup PQC | Belum diuji |
| Pencabutan sertifikat (`crlfile`) | Belum diuji |
| Plugin Dynamic Security (peran dan grup) | Belum diuji |