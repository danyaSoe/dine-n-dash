# Dine-N-Dash

Aplikasi web untuk memilih tempat makan di sela kelas ITB Ganesha. Frontend memakai React, TypeScript, dan Vite; backend memakai FastAPI, SQLite, Nginx, dan Docker Compose.

## Fitur

- Home langsung menampilkan pemilihan titik awal dan gedung kelas berikutnya.
- Langkah berikutnya meminta jadwal, buffer kedatangan, cara makan, dan durasi makan. Rekomendasi hanya dihitung setelah input valid dan pengguna mengirim form.
- Restoran dicari melalui OpenStreetMap/Overpass dalam radius 1,5 km dari titik awal. Tiga kandidat terdekat dihitung; hasil layak diurutkan berdasarkan sisa waktu terbesar.
- Informasi area dari JamHijau dan parkir dari ParkirIn ditampilkan sebagai informasi pendukung, bukan faktor ranking.
- Registrasi, login, logout, dan sesi cookie HttpOnly.
- Favorit per akun, penanda sudah dikunjungi, rating 1–5 bintang, serta ulasan pribadi yang dapat diedit/dihapus.
- Halaman Tempatku dengan filter; Profil menampilkan email dan logout.
- Menu hamburger desktop dan navigasi bawah pada HP. Font Outfit, Google Material Icons, dan animasi yang mendukung reduced motion.
- Manifest dan metadata iOS untuk Add to Home Screen. Tidak ada service worker atau dukungan offline.
- Setiap rekomendasi dapat dibuka sebagai draft Google Calendar atau diunduh sebagai file iCalendar (`.ics`).

## Batas data

Waktu perjalanan memakai jarak garis lurus pada kecepatan jalan kaki 4,5 km/jam, bukan navigasi jalan aktual. Waktu tunggu restoran OSM diasumsikan 10 menit. Jam buka dan dukungan cara makan belum diverifikasi. Rating dan ulasan hanya terlihat oleh pemilik akun; tidak memengaruhi rekomendasi. Versi ini adalah web app, bukan APK React Native.

## Menjalankan lokal

Persyaratan: Docker dengan Compose dan Node.js 20.19+ / 22.12+.

```powershell
Copy-Item .env.example .env
Set-Location frontend
npm ci
npm run build
Set-Location ..
docker compose up -d --build
```

Buka http://localhost:8085 dan http://localhost:8085/api/docs/. Untuk hot reload, jalankan `npm run dev` dari folder frontend; Vite mem-proxy `/api` ke port `GATEWAY_PORT` di `.env` (default 8085). `AUTH_COOKIE_SECURE=false` untuk akses HTTP lokal. Gunakan origin yang sama untuk UI dan API agar cookie bekerja.

## API

| Prefix | Layanan |
|---|---|
| `/api/mobility/` | Gedung ITB, estimasi perjalanan, adapter JamHijau/ParkirIn |
| `/api/food/` | Restoran sample dan discovery OSM |
| `/api/meal-planning/` | Rekomendasi |
| `/api/users/` | Akun, sesi, dan tempat pribadi |
| `/api/docs/` | Swagger gabungan |

Endpoint personal: `GET /api/users/auth/places` dan `PUT /api/users/auth/places`. Pemilik data ditentukan oleh sesi cookie, bukan email dari body. Detail: [docs/api-contract.md](docs/api-contract.md).

## Autentikasi dan penyimpanan

Akun, sesi, dan tempat pribadi disimpan pada SQLite di `/data/users.sqlite3`. Password memakai scrypt dengan salt; token sesi disimpan sebagai hash. TTL default 7 hari. Frontend memeriksa sesi pada pembukaan aplikasi dan saat pengguna meminta pemeriksaan ulang; polling 30 detik dan pemeriksaan saat window focus telah dihapus. Backend tetap menolak sesi tidak valid pada endpoint personal dengan HTTP 401.

Login pada UI belum melindungi endpoint rekomendasi. API key per kelompok, otorisasi seluruh endpoint, dan rate limiting belum diterapkan pada gateway repo ini. Jangan mengklaimnya sudah aktif.

## Add to Calendar

Setiap kartu rekomendasi menyediakan dua pilihan:

- **Add to Google Calendar** membuka halaman Google Calendar dengan judul, waktu, lokasi, dan deskripsi yang sudah diisi. Pengguna tetap meninjau dan menyimpan event sendiri; aplikasi tidak memakai OAuth/API Google dan tidak mengklaim event sudah tersimpan.
- **Download Calendar (.ics)** mengunduh file iCalendar RFC 5545 yang dapat dibuka aplikasi kalender yang mendukung format tersebut.

Tanggal diambil dari kolom **Tanggal rencana makan** pada form (default tanggal hari ini di zona `Asia/Jakarta` dan dapat diubah). Tanggal ini hanya untuk ekspor kalender, tidak dikirim ke backend, dan tidak mengubah ranking atau perhitungan rekomendasi. Waktu mulai event adalah waktu siap berangkat. Waktu selesai adalah estimasi tiba di gedung kelas, diturunkan dari waktu mulai kelas, buffer, dan `remaining_minutes` hasil backend. Estimasi tiba di restoran menggunakan durasi perjalanan ke restoran dari response. Durasi perjalanan, waktu tunggu, durasi makan, batas keberangkatan, dan detail rute juga disertakan.

Response rekomendasi tidak memiliki field alamat restoran. Lokasi event memakai nama restoran dan koordinat response jika tersedia; alamat jalan tidak dibuat atau ditebak. Event menggunakan `Asia/Jakarta`/WIB. Export dinonaktifkan dan error ditampilkan bila tanggal atau waktu rekomendasi tidak valid. Untuk takeaway, deskripsi menyebut tidak ada durasi makan di tempat dan tetap memakai waktu tunggu dari rekomendasi.

Uji fitur dengan `cd frontend; npm test` (termasuk `src/utils/calendarExport.test.ts`), lalu `npm run build`.

## STB

ZIP menyertakan `frontend/dist`, jadi Node.js tidak diperlukan untuk menyajikan UI di STB. Baca [docs/STB-DEPLOYMENT.md](docs/STB-DEPLOYMENT.md) sebelum memperbarui server yang sudah berisi akun.

Topologi yang terakhir dibahas: Cloudflare Tunnel mengarah ke Nginx host HTTPS 1122 untuk web dan HTTP 80 untuk `/api`, kemudian diteruskan ke gateway Docker 8085. Konfigurasi host dan sertifikat tidak dikelola Docker. Template tersedia di `deploy/aapanel/`.

Repo ini menggabungkan perubahan yang disiapkan dalam percakapan, bukan hasil sinkronisasi langsung dari filesystem STB. Kondisi terakhir koneksi/tunnel belum terverifikasi pulih.

## Pemeriksaan

```bash
cd frontend
npm test
npm run build
```

Backend: pasang requirements masing-masing service dan pytest, lalu jalankan `python -m pytest` dari folder service terkait. Pengujian mock tidak membuktikan provider eksternal sedang tersedia.

## File yang tidak disertakan

Tidak menyertakan `.env` aktif, database pengguna, cookie, sertifikat/private key, token tunnel, `.git`, atau `node_modules`. Salin `.env.example` dan isi pengaturan lingkungan sendiri. Jangan gunakan `docker compose down -v` jika ingin mempertahankan data.
