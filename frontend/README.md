# Dine-N-Dash Frontend

Frontend React + TypeScript built with Vite. The current stage provides the
Meal Planner form, Mobility-backed location choices, client-side validation,
typed API foundations, recommendation results, optional OpenStreetMap
restaurant discovery, and supporting JamHijau and ParkirIn information cards.

## Local development

Requirements: Node.js 20.19+ and npm.

From the repository root, start the backend API Gateway:

```powershell
docker compose up -d
Set-Location frontend
npm ci
npm run dev
```

Vite prints the local URL when the development server starts. No `.env` file
is needed for the default setup: `/api` requests are proxied to
`http://localhost:8080`. To use another gateway, set
`VITE_API_PROXY_TARGET`. Set `VITE_API_BASE_URL` only if requests should bypass
the Vite proxy and use a different API base URL.

The main recommendation flow uses OpenStreetMap buildings and restaurant
candidates. The legacy curated restaurant catalogue and name-based walking
routes remain sample data. Authentication, booking, and a managed restaurant
catalog are not implemented.

## Lokasi dan rekomendasi OpenStreetMap

Pilihan lokasi keberangkatan dan gedung kelas dimuat dari endpoint internal
Mobility:

- `GET /api/mobility/locations`

Service mengembalikan gedung bernama di area ITB Ganesha dengan koordinat dan
atribusi OpenStreetMap. Saat pengguna meminta rekomendasi, frontend mengirim
nama serta koordinat asal/tujuan ke Meal Planning. Meal Planning lalu memakai
endpoint internal Food:

- `GET /api/food/restaurants/discover?lat=...&lon=...&radius_m=2000`

Kandidat restoran OSM dipakai dalam perhitungan jadwal. Estimasi perjalanan
menggunakan jarak garis lurus Haversine pada 4,5 km/jam, bukan rute jalan
aktual. Waktu tunggu yang tidak tersedia diasumsikan 10 menit; durasi makan
mengikuti input pengguna. Jam buka dan dukungan mode makan OSM ditandai belum
terverifikasi dan tidak digunakan untuk mengecualikan kandidat. UI juga
menampilkan catatan asumsi serta atribusi sumber. Daftar **Restoran Terdekat**
tanpa pemeriksaan jadwal tidak ditampilkan di UI.

## Informasi lingkungan dan parkir

Setiap kartu rekomendasi OSM menampilkan informasi lingkungan dan parkir dari
endpoint internal berikut, bukan URL layanan eksternal:

- `GET /api/mobility/external/environment-risk?lat=...&lon=...` untuk status
  risiko dan prakiraan JamHijau 24 jam.
- `GET /api/mobility/external/parking-availability?lat=...&lng=...&radius_km=2`
  untuk zona ParkirIn di sekitar restoran.

Kedua request menggunakan koordinat restoran pada rekomendasi. JamHijau memakai
profil backend (default `umum`); prakiraan dan waktu pembaruan ditampilkan
dalam WIB. Loading, error/retry, dan empty state ditangani per informasi,
sehingga kegagalan satu layanan tidak menyembunyikan yang lain atau hasil Meal
Planning. Request dimulai setelah hasil rekomendasi ditampilkan. Tidak ada
polling; tombol refresh mengirim request melalui endpoint internal dan bisa
menerima data cache backend.

ParkirIn adalah data demonstrasi, bukan ketersediaan aktual atau real-time.
Frontend menampilkan disclaimer: “Informasi parkir berasal dari data
demonstrasi ParkirIn dan belum tentu mencerminkan kondisi aktual.” Endpoint
backend menyimpan hasil sukses ParkirIn di cache selama 45 detik (konfigurasi
backend dapat mengubah TTL).

## Checks

```powershell
Set-Location frontend
npm run lint
npm test
npm run build
```

`npm test` memverifikasi API client, termasuk URL internal serta parameter
koordinat gedung dan form lokasi. Pengujian memakai mock response. Konektivitas
live Overpass juga telah diuji langsung pada mirror fallback France, tetapi
hasil browser dan unit test tetap tidak boleh dianggap bukti JamHijau atau
ParkirIn live.
