# API Contract

Dokumen ini mencatat API yang diimplementasikan untuk empat microservice
Dine-N-Dash. Katalog restoran, jam layanan, waktu tunggu, dan rute legacy
tetap memakai data sample/mock. Pilihan gedung ITB Ganesha serta kandidat
restoran rekomendasi dapat diambil dari OpenStreetMap melalui Overpass.

## Health checks

Semua service memberikan HTTP 200 dari `GET /health`. Bentuk respons:

```json
{
  "status": "ok",
  "service": "campus-mobility-service"
}
```

Nilai `service` adalah `campus-mobility-service`, `food-service`,
`meal-planning-service`, atau `user-service`.

## Campus Mobility Service

| Method | Path | Respons |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/locations` | Gedung bernama ITB Ganesha dari OpenStreetMap |
| GET | `/routes/estimate?origin=...&destination=...` | Rute sample legacy atau estimasi koordinat |

`GET /locations` mencari elemen `building` bernama di area universitas
`Institut Teknologi Bandung` dan memberikan `data_source: "openstreetmap"`,
atribusi, serta array berisi `id` (`node/ID`, `way/ID`, atau `relation/ID`),
`name`, `latitude`, `longitude`, dan `coordinate_source`. Untuk node,
koordinatnya adalah titik node; untuk way/relation, koordinat memakai `center`
Overpass. Hasil sukses disimpan dalam cache memori selama
`OVERPASS_CACHE_TTL_SECONDS` (default 60 detik). Kegagalan Overpass menghasilkan
HTTP 502; service tidak mengganti daftar live dengan data sample.

Daftar gedung dibatasi ke area ITB Ganesha dan menyertakan atribusi
[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

Tanpa parameter koordinat, `/routes/estimate` tetap memakai nama/rute sample
legacy. Untuk estimasi OSM, kirim `origin_lat`, `origin_lon`, `destination_lat`,
dan `destination_lon` bersama `origin` dan `destination`. Keempat koordinat
wajib diberikan bersama. Service menghitung jarak garis lurus Haversine,
mengubahnya menjadi waktu pada kecepatan jalan kaki 4,5 km/jam (pembulatan ke
atas); ini bukan rute jalan. Respons koordinat menggunakan
`data_source: "coordinate_estimate"`, `distance_km`, dan `walking_speed_kmh`.

Contoh rute legacy `GET /routes/estimate?origin=Labtek%20V&destination=Warung%20A`:

```json
{
  "data_source": "sample",
  "origin": "Labtek V",
  "destination": "Warung A",
  "walking_minutes": 7
}
```

Nama lokasi harus cocok persis dan peka huruf besar/kecil. Parameter kosong
atau whitespace ditolak dengan HTTP 422; lokasi yang tidak dikenal dan
pasangan yang tidak memiliki data rute menghasilkan HTTP 404 dengan `detail`
yang menjelaskan kendala pada jalur legacy tanpa koordinat. Lokasi yang sama
menghasilkan 0 menit. Data rute sample antar Labtek dan Warung tersedia;
rute Warung-ke-Warung tidak tersedia. Rute sample dianggap dua arah dengan
durasi sama.

### Endpoint data eksternal (opsional)

Campus Mobility bertindak sebagai adapter untuk layanan eksternal. Format
upstream JamHijau/ParkirIn tidak digunakan untuk menghitung kelayakan jadwal
atau urutan rekomendasi. Frontend meminta keduanya untuk setiap rekomendasi
OSM dan menampilkannya sebagai informasi pendukung; kegagalan salah satu API
tidak menggagalkan rekomendasi maupun informasi dari API lainnya.

| Method | Path | Parameter | Keterangan |
|---|---|---|---|
| GET | `/external/environment-risk` | `lat` (-90..90), `lon` (-180..180) | Mengambil risiko JamHijau; profil dari `JAMHIJAU_DEFAULT_PROFILE` |
| GET | `/external/parking-availability` | `lat` (-90..90), `lng` (-180..180), `radius_km` (>0, default 2) | Mengambil dan memetakan ketersediaan ParkirIn |

Meal Planning menggunakan estimasi koordinat untuk gedung dan restoran OSM;
rute legacy berbasis sample tetap tersedia untuk pemanggil lama.

Permintaan invalid ditolak FastAPI dengan HTTP 422. Untuk kedua endpoint,
kegagalan upstream dikembalikan sebagai respons HTTP 200 dengan
`status: "unavailable"` dan pesan `error`; hal ini membedakan API eksternal
yang gagal dari respons sukses tanpa kandidat. Kegagalan upstream tidak
mengubah endpoint rekomendasi makanan.

#### JamHijau

Upstream: `GET {JAMHIJAU_BASE_URL}/risk?lat=...&lon=...&profile=...`.
Base URL default `https://fah.stei.site/api`, profil default `umum`, dan
timeout default 10 detik. Dokumentasi OpenAPI JamHijau diverifikasi di
`https://fah.stei.site/api/openapi.yaml`. Schema yang didokumentasikan untuk
response risiko mencakup `location`, `profile`, `generatedAt`, `greenWindow`,
`hours`, `basis`, dan `source`; item `hours` mencakup level serta faktor risiko
yang didokumentasikan upstream.

Contoh request:

```text
GET /api/mobility/external/environment-risk?lat=-6.8915&lon=107.6107
```

Nilai `profile` yang didokumentasikan upstream: `umum`, `asma`, `lansia`,
`ibu_hamil`, dan `anak`.
Adapter mempertahankan payload JSON JamHijau apa adanya di properti `data`;
adapter tidak menghitung ulang risiko atau mengubah field jam hijau. Field
yang ditambahkan upstream juga dapat diteruskan. Respons sukses berbentuk
`source: "JamHijau"`, `status: "success"`, payload risiko mentah pada `data`,
dan `error: null`. Jika upstream timeout, mengembalikan HTTP error, atau JSON
invalid, `status` menjadi `unavailable`, `data` bernilai `null`, dan `error`
menjelaskan kegagalan.

Contoh bentuk response saat upstream gagal:

```json
{
  "source": "JamHijau",
  "status": "unavailable",
  "data": null,
  "error": "JamHijau request timed out."
}
```

OpenAPI JamHijau menyatakan `/risk` dapat diakses tanpa autentikasi dengan
batas 30 request/menit per IP (burst 10). Penggunaan API key partner memiliki
batas 120 request/menit per key (burst 30). Adapter ini tidak mengirim API key
atau token; secret tidak disimpan di source code. Tidak ada retry otomatis.

#### ParkirIn

Upstream: `GET {PARKIRIN_BASE_URL}/public/availability`, dengan `near` dalam
format `lat,lng` dan `radiusKm`. Base URL default
`https://sebatskuy.site/api`, radius default 2 km, dan timeout default 10 detik.
Autentikasi tidak dikirim. Endpoint dokumentasi `/api/docs` pada host tersebut
mengembalikan 404 saat diperiksa; batas request publik belum dapat diverifikasi
dan tidak diasumsikan.

Contoh:

```text
GET /api/mobility/external/parking-availability?lat=-6.8932&lng=107.6106&radius_km=2
```

Respons sukses memetakan camelCase upstream ke schema internal:

```json
{
  "source": "ParkirIn",
  "status": "success",
  "count": 1,
  "data": [
    {
      "zone_id": "Z-ITB",
      "name": "Jl. Ganesha (ITB)",
      "latitude": -6.8932,
      "longitude": 107.6106,
      "total_slots": 8,
      "free_slots": 5,
      "occupancy_rate": 0.38,
      "tariff_per_hour": 2500,
      "currency": "IDR",
      "updated_at": "2026-11-28T14:43:58.231Z",
      "distance_km": 0
    }
  ],
  "error": null
}
```

Contoh nilai di atas berasal dari contoh API ParkirIn dan bukan ketersediaan
parkir terverifikasi. Jika API mengembalikan `data: []` dengan `count: 0`,
endpoint mengembalikan sukses dengan daftar kosong. Jika upstream gagal,
`status` adalah `unavailable`, sementara `count` dan `data` bernilai `null`.
Payload yang tidak sesuai kontrak upstream juga diperlakukan sebagai
unavailable, bukan dikonversi ke data sukses.

Hasil sukses di-cache dalam memori selama `PARKIRIN_CACHE_TTL` detik (default
45; nilai konfigurasi awal berada dalam rentang 30–60 detik). Cache dipisahkan
per instance service dan memakai base URL, koordinat, serta radius sebagai key.
Respons error tidak di-cache dan data kedaluwarsa tidak disajikan sebagai
ketersediaan terkini. ParkirIn adalah data demonstrasi dan nilai slot/tarif
dapat berubah. Dine-N-Dash hanya membaca availability; reservasi dan
pembayaran tidak digunakan.

### Konfigurasi integrasi

| Variable | Default | Fungsi |
|---|---|---|
| `JAMHIJAU_BASE_URL` | `https://fah.stei.site/api` | Base URL adapter risiko |
| `JAMHIJAU_DEFAULT_PROFILE` | `umum` | Profil risiko untuk request internal |
| `JAMHIJAU_TIMEOUT` | `10` | Timeout HTTP JamHijau dalam detik |
| `PARKIRIN_BASE_URL` | `https://sebatskuy.site/api` | Base URL adapter parkir |
| `PARKIRIN_TIMEOUT` | `10` | Timeout HTTP ParkirIn dalam detik |
| `PARKIRIN_CACHE_TTL` | `45` | Lama cache sukses ParkirIn dalam detik |

Docker Compose meneruskan variabel tersebut ke Campus Mobility. Untuk
pengembangan lokal tanpa Docker, variabel opsional dapat diset di environment
sebelum menjalankan `uvicorn app.main:app --reload --port 8001`; default URL
publik digunakan jika variabel tidak diset. Tes unit kedua adapter memakai
HTTP mock dan tidak memerlukan koneksi ke API eksternal. Cara menjalankan
seluruh service dan tes tersedia di README root.

## Food Service

| Method | Path | Respons |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/restaurants` | Daftar restoran sample |
| GET | `/restaurants/discover?lat=...&lon=...&radius_m=2000` | Restoran sekitar dari OpenStreetMap |
| GET | `/restaurants/{restaurant_id}` | Detail restoran sample |
| GET | `/restaurants/{restaurant_id}/availability?arrival_time=HH:MM&meal_mode=dine_in\|takeaway` | Jam buka, mode, waktu tunggu |

Daftar merespons `data_source: "sample"` dan `restaurants`. Setiap restoran
berisi `id`, `name`, `opening_hours` (`opens_at`, `closes_at`), daftar
`supported_meal_modes`, dan `waiting_time_estimates` (`start_time`, `end_time`,
`minutes`). Detail restoran membungkus objek restoran dalam properti
`restaurant`, juga dengan `data_source: "sample"`. ID sample adalah `R001`
sampai `R005` dan nama sample Warung A sampai Warung E.

Contoh respons availability:

```json
{
  "data_source": "sample",
  "restaurant_id": "R001",
  "arrival_time": "11:40:00",
  "is_open": true,
  "meal_mode": "dine_in",
  "supports_meal_mode": true,
  "waiting_minutes": 8
}
```

`arrival_time` harus waktu lokal valid tanpa offset zona waktu. `meal_mode`
hanya menerima `dine_in` atau `takeaway`. Input invalid menghasilkan HTTP 422;
ID restoran tidak dikenal menghasilkan HTTP 404. Jam buka inklusif di awal dan
eksklusif di akhir (`opens_at <= arrival_time < closes_at`). Saat tutup,
`waiting_minutes` bernilai `null`. Status dukungan mode terpisah dari status
buka: restoran dapat merespons 200 dengan `supports_meal_mode: false`.
Rentang waktu tunggu memiliki batas awal inklusif dan akhir eksklusif.

Data jam, mode, dan perkiraan tunggu adalah mock yang diasumsikan berlaku setiap
hari. Endpoint memeriksa waktu kedatangan, bukan durasi layanan sampai tutup.

### Restaurant discovery

`GET /restaurants/discover` mencari restoran, kafe, fast food, dan food court
di sekitar koordinat yang diberikan. Meal Planning memanggil endpoint ini
untuk membentuk kandidat ketika request rekomendasi menyertakan koordinat
gedung. `lat` harus berada pada rentang -90..90,
`lon` pada rentang -180..180, dan `radius_m` pada rentang 1..10.000 meter
(default 2.000). Parameter invalid menghasilkan HTTP 422; kegagalan Overpass
menghasilkan HTTP 502. Hasil berasal dari Overpass/OpenStreetMap dan terpisah
dari lima restoran sample pada endpoint `/restaurants`.

Respons menyertakan `center`, `radius_m`, `restaurants`, serta atribusi OSM.
Setiap restoran mempunyai `osm_id`, `osm_type`, `name`, koordinat, dan `amenity`;
tag `cuisine`, `opening_hours`, `website`, `phone`, dan `street` dapat bernilai
`null`. Nilai `opening_hours` adalah teks mentah dari OSM, bukan jadwal yang
divalidasi. Node memakai koordinat node; way/relation memakai `center` dari
Overpass. Hasil sukses disimpan dalam cache memori Food Service selama
`OVERPASS_CACHE_TTL_SECONDS` (default 60 detik). Data jam buka dan dukungan
mode makan dari OSM tidak dianggap terverifikasi.

| Variable | Default | Fungsi |
|---|---|---|
| `OVERPASS_BASE_URL` | `https://overpass-api.de/api/interpreter` | Endpoint query lokasi dan restoran Overpass |
| `OVERPASS_BASE_URLS` | `https://overpass.openstreetmap.fr/api/interpreter` | Fallback endpoint dipisah koma |
| `OVERPASS_TIMEOUT_SECONDS` | `30` | Timeout request Overpass |
| `OVERPASS_CACHE_TTL_SECONDS` | `60` | Lama cache discovery dalam detik |

Docker Compose meneruskan variabel Overpass ke Campus Mobility dan Food
Service. `OVERPASS_BASE_URLS` dapat berisi beberapa fallback dipisah koma;
client mencoba URL secara berurutan setelah kegagalan timeout atau HTTP.
Konfigurasi default menggunakan mirror
`https://overpass.openstreetmap.fr/api/interpreter` setelah endpoint utama
`overpass-api.de`. Mirror tersebut berhasil diuji pada 29 November 2026
mengembalikan 79 gedung bernama di area ITB Ganesha dan kandidat restoran
Bandung melalui data OpenStreetMap live.

## Meal Planning Service

| Method | Path | Respons |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/recommendations` | Rekomendasi berdasarkan jadwal dan estimasi perjalanan |

Request lama tanpa koordinat tetap memakai katalog dan rute sample:

```json
{
  "origin": "Labtek V",
  "destination": "Labtek VIII",
  "ready_time": "11:40",
  "class_start": "12:30",
  "buffer_minutes": 5,
  "meal_mode": "dine_in",
  "meal_duration_minutes": 18
}
```

Untuk jalur OSM, tambahkan ke request tersebut empat koordinat gedung yang
dipilih, misalnya:

```json
{
  "origin_lat": -6.8906,
  "origin_lon": 107.6098,
  "destination_lat": -6.8906,
  "destination_lon": 107.6110
}
```

`origin`/`destination` harus berupa nama non-whitespace (maksimum 100
karakter). Untuk rekomendasi OSM, tambahkan `origin_lat`, `origin_lon`,
`destination_lat`, dan `destination_lon` dari gedung pilihan. Keempat
koordinat harus diberikan bersama dan divalidasi dalam rentang lintang/bujur.
Tanpa koordinat, request tetap memakai katalog restoran serta rute sample.
Waktu berupa waktu lokal tanpa zona waktu dan presisi menit
(`HH:MM`); `class_start` harus setelah `ready_time` dalam hari yang sama.
`buffer_minutes` dan `meal_duration_minutes` (jika disediakan) berupa integer
non-negatif. `meal_mode` hanya `dine_in` atau `takeaway`; durasi makan wajib
untuk `dine_in`, sedangkan `takeaway` tidak menambahkan durasi makan di lokasi.
Input tidak valid menghasilkan HTTP 422.

Bentuk respons:

```json
{
  "success": true,
  "recommendations": [
    {
      "restaurant_id": "R001",
      "restaurant_name": "Warung A",
      "travel_to_restaurant_minutes": 7,
      "waiting_minutes": 8,
      "meal_duration_minutes": 18,
      "travel_to_class_minutes": 8,
      "departure_deadline": "12:17",
      "remaining_minutes": 4
    }
  ],
  "unavailable_reasons": []
}
```

Angka response tersebut merupakan contoh dari data sample, bukan estimasi
operasional. `success` bernilai true jika ada rekomendasi; jika tidak ada,
respons HTTP 200 berisi `success: false` dan array rekomendasi kosong.
Kandidat diurutkan dengan sisa waktu terbesar terlebih dahulu.

Jika request menyertakan koordinat lokasi, Meal Planning mengambil kandidat
restoran dari Food Service `/restaurants/discover` dalam radius 2 km dari
keberangkatan, kemudian meminta estimasi koordinat ke Mobility untuk kedua
segmen perjalanan. Hasil memuat `data_source: "openstreetmap"`, `attribution`,
`estimation_notes`, serta koordinat dan `opening_hours` mentah pada tiap
rekomendasi. Waktu tunggu memakai asumsi 10 menit; durasi makan memakai input
pengguna. Jam buka dan dukungan mode makan berstatus `unverified` dan tidak
digunakan untuk mengecualikan kandidat, sehingga rekomendasi bukan jaminan
tempat sedang buka atau mendukung mode pilihan.

Estimasi waktu perjalanan memakai jarak garis lurus Haversine dan kecepatan
jalan kaki 4,5 km/jam; bukan navigasi atau rute pedestrian aktual. Catatan
asumsi ini dikirim bersama respons OSM dan ditampilkan pada UI.

Meal Planning memanggil Food (`/restaurants`, `/availability`,
`/restaurants/discover`) dan Mobility (`/routes/estimate`) melalui HTTP.
`FOOD_DISCOVERY_TIMEOUT_SECONDS` mengatur timeout untuk endpoint discovery
(default 70 detik di Docker Compose), terpisah dari
`SERVICE_TIMEOUT_SECONDS` untuk dependency lain (default 3 detik). Timeout
gateway untuk Meal Planning adalah 90 detik agar discovery dapat mencoba
endpoint Overpass utama dan fallback secara berurutan. `FOOD_SERVICE_URL` dan
`MOBILITY_SERVICE_URL` menentukan base URL. Default lokal masing-masing
`http://127.0.0.1:8002` dan `http://127.0.0.1:8001`; Docker Compose
menggantinya dengan hostname service Docker. `SERVICE_TIMEOUT_SECONDS`
menentukan timeout positif, default 3 detik. Dependency yang tidak tersedia,
memberikan status error selain route 404 Mobility, atau mengembalikan response
di luar kontrak menghasilkan HTTP 503. Route 404 Mobility diperlakukan sebagai
kendala kandidat dan dijelaskan dalam `unavailable_reasons`.

Batas kedatangan adalah `class_start - buffer_minutes`.
`remaining_minutes` adalah batas kedatangan dikurangi estimasi waktu tiba di
kelas. `departure_deadline` adalah batas kedatangan dikurangi perjalanan dari
restoran ke gedung kelas. Jalur sample tetap mengecualikan kandidat yang tutup,
tidak mendukung mode, selesai dilayani setelah tutup, terlambat, atau melewati
tengah malam. Jalur OSM memakai asumsi yang dijelaskan dalam
`estimation_notes`; status buka dan dukungan mode tidak diverifikasi.
JamHijau/ParkirIn hanya ditampilkan sebagai informasi pendukung per
rekomendasi dan tidak mengubah hasil perhitungan.

## User Service

| Method | Path | Respons |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/auth/register` | Membuat akun role `user`, membuat sesi cookie; HTTP 201 |
| POST | `/auth/login` | Verifikasi kredensial dan menerbitkan access JWT |
| POST | `/auth/session` | Login web dan membuat cookie sesi HttpOnly |
| GET | `/auth/me` | Validasi token dan data pengguna |
| POST | `/auth/logout` | Mencabut sesi aktif; HTTP 204 |

`POST /auth/login` menerima email dan password (12–128 karakter):

```json
{
  "email": "student@example.com",
  "password": "LongEnoughPassword123"
}
```

Frontend web mendaftar melalui `POST /auth/register` atau login melalui
`POST /auth/session`, dengan payload email dan password yang sama. Registrasi
mengembalikan HTTP 201 dan langsung membuat sesi; kedua endpoint mengembalikan
data pengguna tanpa access token di body, dan mengirim JWT sebagai cookie
`dine_n_dash_session` dengan flag `HttpOnly`, `SameSite=Lax`, dan
`Path=/api/users/auth`. `AUTH_COOKIE_SECURE=true` menambahkan flag `Secure` dan
wajib digunakan saat deployment melalui HTTPS; default `false` hanya untuk
pengembangan lokal HTTP.

Email yang tidak dikenal dan password yang salah memberikan HTTP 401 dengan
pesan generik. Email yang sudah terdaftar menghasilkan HTTP 409. Input tidak
valid menghasilkan HTTP 422; password tidak dipantulkan dalam detail validasi.
Registrasi publik hanya dapat membuat role `user`; akun `admin` tetap dibuat
operator. `POST /auth/login` sukses mengembalikan:

```json
{
  "access_token": "<JWT>",
  "token_type": "bearer",
  "expires_in": 900,
  "user": {
    "email": "student@example.com",
    "role": "user"
  }
}
```

Endpoint `/auth/me` dan `/auth/logout` menerima
`Authorization: Bearer <access_token>` untuk client native atau cookie sesi
untuk frontend web. `/auth/me` mengembalikan HTTP 401 jika kredensial tidak
ada, token invalid/kedaluwarsa, atau sesi telah dicabut. Logout mencatat
pencabutan `jti` di database dan menghapus cookie web. Access token
ditandatangani dengan HS256 dan default masa berlaku 15 menit. Session registry
SQLite menyimpan waktu kedaluwarsa dan status pencabutan.

Akun admin dibuat operator di luar API menggunakan perintah provisioning
interaktif yang meminta password secara tersembunyi:

```powershell
Set-Location user-service
python -m app.provision_user student@example.com
```

Jalankan `python -m app.provision_user --help` untuk melihat pilihan role
`user`/`admin`. Semua password di-hash memakai PBKDF2-HMAC-SHA256 dengan salt
acak; password plaintext tidak disimpan. Database default adalah
`./data/users.sqlite3`; Compose menyimpannya pada named volume `user-data`.

User Service wajib dikonfigurasi dengan `JWT_SECRET_KEY` minimal 32 byte dan
tidak memakai nilai default. Generate key dengan
`python -c "import secrets; print(secrets.token_urlsafe(48))"` dan simpan di
environment deployment, bukan source control. `JWT_ACCESS_TOKEN_TTL_MINUTES`
mengatur masa berlaku (default 15).

Endpoint Meal Planning, Food, dan Mobility tetap publik seperti kontrak
sebelumnya; middleware JWT belum diterapkan di service-service tersebut agar
tidak mengubah fitur dan kontrak yang sudah berjalan. Login cookie/Bearer
melindungi endpoint sesi User Service. Role disertakan pada respons/token
tetapi belum membatasi resource bisnis. Tidak ada API Key antarkelompok yang
dikelola oleh repository ini; mekanisme tersebut berbeda dari JWT pengguna
dan belum tersedia.

## API Gateway lokal (Docker Compose)

Nginx adalah pintu masuk host pada `GATEWAY_PORT` (default 8080). Prefix
dihapus sebelum request diteruskan ke service internal:

| Prefix gateway | Service |
|---|---|
| `/api/mobility/` | Campus Mobility |
| `/api/food/` | Food |
| `/api/meal-planning/` | Meal Planning |
| `/api/users/` | User |

Contoh: `GET /api/mobility/health` diteruskan ke `GET /health`.
Port service internal tidak dipublikasikan langsung ke host.

## Asumsi dan batasan

- Data lokasi, restoran, rute, jam operasional, mode layanan, dan waktu tunggu
  merupakan sample/mock, bukan data nyata yang sudah diverifikasi.
- Estimasi rute dua arah dianggap sama. Tidak ada peta atau data jalur nyata.
- Jam restoran dianggap berlaku setiap hari; aturan hari libur tidak tersedia.
- Waktu diperlakukan lokal tanpa zona waktu. Jadwal lintas tengah malam tidak
  didukung.
- Meal Planning memastikan restoran buka saat tiba dan waktu selesai layanan
  tidak melewati jam tutup.
- Health check hanya memastikan aplikasi merespons, tidak memeriksa semua
  dependency.
- Pengguna dapat mendaftar sendiri dengan role `user`; provisioning operator
  tetap diperlukan untuk membuat akun `admin`.
- Login frontend menggunakan cookie sesi User Service; login Expo dan
  SecureStore belum tersedia di repository ini.
- Docker/Nginx hanya untuk penggunaan lokal. STB, Cloudflare Tunnel, dan URL
  publik belum dikonfigurasi atau diuji.
