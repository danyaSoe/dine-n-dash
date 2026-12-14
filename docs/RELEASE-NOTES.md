# Catatan versi gabungan

## Perubahan yang disertakan

- Pembaruan UI dengan font Outfit, ikon Google Material, hamburger desktop, navigasi bawah HP, dan tampilan Tempatku/Profil.
- Form dua langkah: pilih lokasi, lalu isi jadwal, buffer, dan durasi makan sebelum menghitung rekomendasi.
- Discovery restoran radius 1,5 km dari titik awal, tiga kandidat terdekat, dan catatan asumsi estimasi.
- Client HTTP backend yang diperbaiki, konfigurasi timeout discovery/gateway, serta adaptor JamHijau dan ParkirIn.
- Registrasi/login memakai SQLite dan cookie HttpOnly, dengan penyimpanan persisten.
- Favorit, pernah dikunjungi, rating bintang 1–5, serta ulasan pribadi per akun.
- Penghapusan pemeriksaan sesi otomatis tiap 30 detik dan saat window focus. Sesi tetap memiliki masa berlaku dan validasi server.
- Manifest dan metadata iOS untuk Add to Home Screen; membutuhkan koneksi internet.
- Dokumentasi Swagger gabungan, template Nginx host port 80/1122, dan panduan mempertahankan volume akun STB.

## Hasil pemeriksaan paket

- Frontend: 13 pengujian lulus; TypeScript dan Vite production build berhasil.
- User Service: 16 pengujian lulus, termasuk isolasi tempat pribadi antar akun dan validasi rating/ulasan.
- Food Service: 38 pengujian lulus.
- Campus Mobility Service: 48 pengujian lulus.
- Meal Planning Service: 27 pengujian lulus.
- Syntax 46 file Python, parsing YAML Compose, manifest, dan referensi aset build diperiksa.
- Docker runtime, provider API eksternal secara live, dan deployment STB tidak diuji dari lingkungan ini.

Ini gabungan source yang tersedia dan perubahan yang disiapkan selama percakapan, bukan hasil penarikan filesystem STB atau commit GitHub terbaru. Simpan konfigurasi dan data server sendiri saat memperbarui. Lihat STB-DEPLOYMENT.md sebelum melakukan deployment.
