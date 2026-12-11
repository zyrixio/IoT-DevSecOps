# Mengatur hak akses (ACL)

| | |
|---|---|
| Sertifikat | Menjawab "siapa kamu?" (dicek saat TLS) |
| ACL | Menjawab "topik apa yang boleh kamu pakai?" (dicek tiap publish dan subscribe) |

File ACL ada di `config/acl`.

## Format

- `pattern <read|write|readwrite> <topik>`: berlaku untuk **semua** identitas. `%u` diganti CN sertifikat, `%c` diganti client ID.
- `user <CN>`: aturan `topic` di bawahnya berlaku untuk identitas itu saja.
- `topic <read|write|readwrite> <topik>`: `#` mencakup semua level di bawahnya. Topik `$SYS/#` (statistik broker) tidak ikut dalam `#` dan harus ditulis terpisah.

Jebakan:

1. Baris `topic` yang ditulis **sebelum** baris `user` pertama hanya berlaku untuk klien **anonim**. Karena `allow_anonymous false`, baris itu tidak berefek. Untuk aturan yang berlaku bagi semua identitas, pakai `pattern`.
2. Baris `topic` menempel ke `user` yang ada di atasnya. Kalau menambah baris di akhir file, pastikan `user` terakhirnya memang yang dimaksud.
3. Mosquitto tidak punya konsep "role" di file ACL. Untuk meniru peran, beri aturan yang sama ke beberapa `user`. Plugin *Dynamic Security* menyediakan peran dan grup, tapi belum diuji di lab ini.

## Contoh konfigurasi

**A. Ketat per identitas** (default). Tiap klien hanya di topik miliknya:

```
pattern readwrite plant/%u/#
```

**B. Per user: pemantau baca-saja dan izin tulis terbatas**

```
pattern readwrite plant/%u/#

user pemantau
topic read #
topic read $SYS/#

user operator
topic readwrite plant/#
topic write perintah/#
```

**C. Bebas untuk semua identitas** (praktis untuk lab, supaya tidak perlu mengatur tiap topik baru):

```
pattern readwrite #
pattern read $SYS/#
```

**D. Satu awalan bebas untuk semua**, sisanya tetap ketat:

```
pattern readwrite plant/%u/#
pattern readwrite PM/#
```

Opsi C berarti semua pemegang sertifikat bisa mengirim data atas nama klien mana pun dan menimpa pesan retained. Klien tanpa sertifikat sah tetap ditolak di tahap TLS. Untuk produksi, pilih A atau B.

## Menerapkan perubahan

Tulis ulang seluruh file dengan `tee`, supaya pemilik dan izin file tetap benar. `sed -i` mengganti file sehingga pemiliknya jadi root dan Mosquitto tidak bisa membacanya. Contoh untuk opsi C:

```bash
sudo tee config/acl >/dev/null <<'EOF'
pattern readwrite #
pattern read $SYS/#
EOF
sudo docker kill -s HUP mqtt-pqc
```

`kill -s HUP` membuat Mosquitto membaca ulang ACL tanpa restart, tapi hanya berhasil kalau container sedang jalan. Kalau ragu, `sudo docker restart mqtt-pqc`.

## Menguji hak akses

Publish yang ditolak ACL **tidak menghasilkan error** di MQTT 3.1.1 atau QoS 0. Pakai QoS 1 dan MQTT 5 supaya terlihat:

```bash
mosquitto_pub -d -V mqttv5 -q 1 -h IP-BROKER -p 8883 \
  --cafile ca.crt --cert client.crt --key client.key --tls-version tlsv1.3 \
  -t topik/uji -m "tes"
```

| Hasil | Arti |
|---|---|
| `PUBACK ... RC:0` | Diterima |
| `PUBACK ... RC:135` dan `Not authorized` | Ditolak ACL |

Penolakan juga tercatat di server:

```bash
sudo docker logs --since 10m mqtt-pqc | grep -i denied
```

## Mencabut akses

Menghapus blok `user` dari ACL hanya mengurangi hak (kembali ke aturan `pattern`), tidak memutus klien. Sertifikat tetap valid sampai kedaluwarsa. Pencabutan penuh butuh daftar pencabutan sertifikat (opsi `crlfile` di Mosquitto) atau mengganti CA. Keduanya belum dikonfigurasi dan belum diuji di lab ini.