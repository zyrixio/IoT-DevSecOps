# IoT-DevSecOps

Kumpulan percobaan, dokumentasi, dan skrip DevOps/DevSecOps untuk sistem IoT:
platform, database, backup, update perangkat (OTA), simulasi, dan hal terkait lainnya.

Setiap percobaan punya folder sendiri dengan README yang menjelaskan tujuan,
langkah, dan hasilnya.

## Struktur repo

| Folder | Isi |
|---|---|
| `citus-thingsboard` | ThingsBoard dengan Citus |
| `device-simulator` | Simulator perangkat |
| `mender` | Percobaan Mender (OTA) |
| `Documentation` | Dokumentasi umum (backup, dll.) |
| `yugabyte-thingsboard` | Thingsboard dengan YugabyteDB 
| `patroni-thingsboard` | Thingsboard dengan Patroni |



> Tambahkan baris baru setiap ada folder baru.

## Cara membaca repo

1. Buka folder yang dibutuhkan.
2. Baca `README.md` di folder itu.
3. Untuk file konfigurasi yang berisi rahasia, salin `.env.example` menjadi `.env`
   lalu isi nilainya sendiri.

## Menambah percobaan baru

- Buat satu folder per kasus, dengan nama huruf kecil dan tanda hubung
  (contoh: `nama-kasus`).
- Sertakan `README.md` berisi tujuan, prasyarat, langkah, dan hasil.
- Sertakan `.env.example` bila ada konfigurasi rahasia.
- Tambahkan folder itu ke tabel di atas.

## Keamanan

- Jangan commit `.env`, password, token, atau sertifikat.
- Pakai placeholder untuk IP, token, dan data sensitif pada contoh.
