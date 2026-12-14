# Deployment STB

## Sebelum memperbarui

Folder aktif terakhir: `/root/dine-n-dash`. Project Docker: `dine-n-dash`. Gateway: 8085. Jangan mengganti `.env`, sertifikat, konfigurasi aaPanel, atau token tunnel dengan file dari ZIP.

Backup sebelumnya yang pernah dikonfirmasi: `/root/dine-n-dash-before-final-20261210-043247`. Instalasi personal membuat backup tambahan dengan timestamp. Keberadaan backup di STB sekarang belum diperiksa.

```bash
cd /root/dine-n-dash
df -h /
docker compose -p dine-n-dash ps
docker inspect dine-n-dash-user-service-1 --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}'
```

Pastikan database di-mount ke `/data`. Simpan backup kode, konfigurasi, dan backup SQLite konsisten memakai `sqlite3.Connection.backup()` sebelum mengganti container. Jangan menyalin hanya file SQLite mentah saat WAL masih aktif.

## Volume akun existing

Script instalasi personal sebelumnya menggunakan physical volume `dine-n-dash-final-auth-data`, sedangkan Compose lokal memakai logical volume `user-data`. Untuk menjaga data yang sama, pakai override `deploy/docker-compose.stb.yml` setelah memastikan nama volume dengan perintah inspect di atas. Jika nama berbeda, sesuaikan terlebih dahulu. Memakai volume berbeda dapat membuat aplikasi terlihat kehilangan akun meskipun data lama masih ada.

Untuk deployment yang memakai konfigurasi repo ini:

```bash
docker compose -p dine-n-dash -f docker-compose.yml -f deploy/docker-compose.stb.yml config -q
docker compose -p dine-n-dash -f docker-compose.yml -f deploy/docker-compose.stb.yml build user-service
docker compose -p dine-n-dash -f docker-compose.yml -f deploy/docker-compose.stb.yml up -d
```

Perintah dengan `-f` eksplisit tidak otomatis memuat `docker-compose.override.yml` lama. Gabungkan dulu perubahan yang masih diperlukan. Service lain perlu dibangun jika imagenya belum ada atau source backendnya ikut berubah. Repo juga memuat API Docs service yang dapat berbeda dari deployment live lama.

Untuk perubahan hanya UI, salin aset baru terlebih dahulu, lalu `dist/index.html` serta manifest. Pertahankan source frontend yang sama di repo agar build berikutnya tidak mengembalikan bug lama. File dist harus readable dan direktori harus traversable oleh Nginx.

## Tunnel dan Nginx host

Routing terakhir yang diketahui:

- `/api/...` → `http://localhost:80` → gateway Docker 8085.
- Path lain → `https://localhost:1122` → gateway Docker 8085.

Kedua listener host perlu aktif, termasuk IPv6 loopback karena cloudflared pernah mengarah ke `[::1]`. Template di `deploy/aapanel/` perlu disesuaikan dengan vhost host yang sudah ada; bukan konfigurasi yang otomatis dipasang Compose.

Jika Docker 8085 sehat tetapi origin tunnel menolak koneksi, validasi/start Nginx host:

```bash
/www/server/nginx/sbin/nginx -t -c /www/server/nginx/conf/nginx.conf
```

Jika proses host memang belum berjalan dan konfigurasi valid:

```bash
/www/server/nginx/sbin/nginx -c /www/server/nginx/conf/nginx.conf
```

Start manual belum menjamin autostart setelah reboot. Gunakan mekanisme service aaPanel yang benar untuk mesin tersebut; jangan enable service Nginx lain tanpa memeriksa binary/config-nya.

## Cek sesudah deploy

```bash
curl -I --max-time 5 http://127.0.0.1:8085/
curl -kI --max-time 5 https://localhost:1122/
curl -i --max-time 5 -H 'Host: tandaihadir.stei.site' http://localhost/api/users/auth/me
```

401 pada auth/me tanpa cookie adalah normal. Uji login, satu rekomendasi, favorit, kunjungan, ulasan, dan login ulang melalui domain HTTPS. Health 200 belum membuktikan endpoint rekomendasi dan dependency eksternal berfungsi. Gangguan SSH intermiten terakhir belum memiliki diagnosis akhir.

## Web app iPhone

Buka HTTPS melalui Safari → Share → Add to Home Screen. Metadata iOS dan manifest disertakan. Ikon Home Screen tetap memerlukan backend aktif; tidak ada service worker/offline mode.
