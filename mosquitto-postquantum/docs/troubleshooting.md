# Troubleshooting

## Masalah yang pernah ditemui

| Gejala | Penyebab dan solusi |
|---|---|
| `Unable to load server key file ... Permission denied` | `server.key` milik root. Jalankan `scripts/fix-perms.sh` |
| Warning `acl has world readable permissions` atau `owner is not mosquitto` | Sama: `scripts/fix-perms.sh` |
| Koneksi berhasil, publish tidak muncul | ACL menolak. Cek dengan `-q 1 -V mqttv5` (`RC:135`) dan `docker logs ... \| grep -i denied` |
| `peer did not return a certificate` di log broker | Klien tidak mengirim sertifikat. Isi `ca.crt`, `client.crt`, `client.key` di klien |
| `certificate verify failed` atau `hostname mismatch` di klien | SAN sertifikat broker tidak cocok dengan alamat yang dipakai. Buat ulang dengan `scripts/pki.sh server <alamat>` (IP memakai `IP:`, domain memakai `DNS:`) |
| `UNSUPPORTED_ALGORITHM` atau `handshake_failure` di klien | Pustaka TLS klien tidak mengenal ML-DSA (lihat bagian kompatibilitas) |
| `unexpected eof while reading` berulang di log | Klien memutus sendiri di tengah handshake, biasanya karena menolak sertifikat broker. Cek klien yang tercatat di baris `New connection from` |
| Container mati setelah server restart | Pakai `restart: always`. Cek `uptime` dan `sudo journalctl -b -1 -n 40`. Di lab ini penyebabnya VM yang mati mendadak dari luar |
| Perubahan ACL tidak berlaku | `sudo docker kill -s HUP mqtt-pqc` atau `sudo docker restart mqtt-pqc`, dan pastikan file ditulis dengan `tee`, bukan `sed -i` |
| Log tidak menampilkan klien yang konek | Level log default hanya notice ke atas. Tambahkan `log_type information` di `config/mosquitto.conf`, lalu restart |

Perintah diagnosis:

```bash
sudo docker ps -a --filter name=mqtt-pqc
sudo docker logs --since 10m mqtt-pqc
sudo docker logs -f mqtt-pqc
```

## Kompatibilitas klien

Klien harus bisa memuat sertifikat dan kunci ML-DSA, jadi pustaka TLS-nya harus OpenSSL 3.5 atau lebih baru.

| Klien | Hasil |
|---|---|
| `mosquitto_pub/sub` di dalam container (OpenSSL 3.5) | Berhasil |
| `mosquitto_pub` Windows (versi yang diuji di lab) | Berhasil |
| Python + `paho-mqtt` dengan OpenSSL 3.5 atau lebih baru | Berhasil |
| MQTT Explorer | **Gagal.** Memakai BoringSSL bawaan Electron, yang tidak mengenal ML-DSA: `UNSUPPORTED_ALGORITHM` bila sertifikat diisi, `handshake_failure` bila tidak |
| ESP32 (mbedTLS) | **Belum diuji.** Perkiraan: tidak didukung |
| Gateway industri | **Belum diuji.** Tergantung pustaka TLS firmware |

Cek versi OpenSSL pada Python: `python -c "import ssl; print(ssl.OPENSSL_VERSION)"` harus 3.5 atau lebih baru.

## Klien yang tidak mendukung ML-DSA

1. **Perantara PQC di jaringan lokal**, misalnya proxy atau Mosquitto *bridge* berbasis OpenSSL 3.5. Klien bicara ke perantara dengan TLS biasa, perantara bicara PQC ke broker.
2. **Listener kedua di broker dengan sertifikat klasik (ECDSA)** di port lain. Praktis, tapi jalur itu tidak PQC.
3. **Aplikasi klien sendiri** berbasis Python (paho) dengan tampilan buatan sendiri.