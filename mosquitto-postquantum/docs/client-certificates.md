# Membuat sertifikat klien baru

Satu sertifikat dan kunci **per perangkat atau per orang**. `ca.crt` sama untuk semua klien. Broker tidak perlu diubah: selama ditandatangani CA yang sama, sertifikat baru langsung diterima.

## 1. Buat di server

```bash
scripts/pki.sh client nama-klien
```

`nama-klien` hanya boleh huruf kecil, angka, dan tanda minus. Nama itu menjadi CN, yaitu username yang dipakai ACL. Hasilnya `clients/nama-klien/client.crt` dan `client.key`. Skrip menutup dengan verifikasi, yang harus mencetak `...client.crt: OK`.

Untuk akses sementara, ubah `-days 825` di `scripts/pki.sh` menjadi angka yang lebih kecil.

## 2. Apa yang diberikan ke pemilik klien

| File | Sama untuk semua klien? | Rahasia? |
|---|---|---|
| `certs/ca.crt` | Ya | Tidak |
| `clients/<nama>/client.crt` | Tidak, satu per klien | Tidak, tapi menentukan identitas |
| `clients/<nama>/client.key` | Tidak, satu per klien | **Ya. Jangan dibagikan ke siapa pun selain pemilik klien** |

## 3. Salin dari server ke komputer klien

Jalankan di komputer klien:

```bash
mkdir klien-pqc && cd klien-pqc
scp user@IP-BROKER:~/mqtt-pqc/certs/ca.crt .
scp user@IP-BROKER:~/mqtt-pqc/clients/nama-klien/client.crt .
scp user@IP-BROKER:~/mqtt-pqc/clients/nama-klien/client.key .
```

Kalau meneruskan ke orang lain, pakai jalur aman, misalnya ZIP dengan password, dengan password dikirim lewat jalur lain. Hapus salinan yang tidak dipakai, termasuk di folder yang disinkronkan ke cloud.

## 4. Tes dari klien

```bash
mosquitto_pub -d -V mqttv5 -q 1 -h IP-BROKER -p 8883 \
  --cafile ca.crt --cert client.crt --key client.key --tls-version tlsv1.3 \
  -t plant/nama-klien/test -m "halo"
```

Yang dicari: `received PUBACK (Mid: 1, RC:0)`. Kode `RC:135` berarti ditolak ACL (lihat [acl.md](acl.md)).

## Catatan

- **Satu sertifikat bisa dipakai beberapa koneksi, tapi client ID tiap koneksi harus berbeda.** Client ID yang sama saling menendang. Satu sertifikat per perangkat tetap lebih aman: bisa dilacak dan dicabut satu per satu.
- **Klien harus memakai OpenSSL 3.5 atau lebih baru**, kalau tidak, ia tidak bisa memuat kunci ML-DSA.
- **Kunci privat sebaiknya dibuat di perangkat klien sendiri**, lalu hanya CSR yang dikirim untuk ditandatangani. Cara di atas (buat di server, lalu salin) lebih sederhana tapi membuat kunci berpindah tempat.
- **Menghapus akses tidak sama dengan mencabut sertifikat.** Lihat bagian pencabutan di [acl.md](acl.md).