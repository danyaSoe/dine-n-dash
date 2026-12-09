# Dine-N-Dash

Dine-N-Dash membantu mahasiswa memilih tempat makan yang sesuai dengan waktu
jeda antarkelas dan perkiraan perjalanan kaki di kampus. Implementasi ini
menyediakan empat microservice FastAPI terpisah dan Nginx API Gateway untuk
pengembangan lokal.

## Status proyek

Tahap backend 1–8 selesai dan diuji di lingkungan lokal. Frontend web Meal
Planner React + TypeScript kini tersedia. Jalur rekomendasi lama, restoran
sample, rute legacy, dan waktu tunggu sample tetap tersedia. Alur utama kini
mengambil gedung ITB Ganesha dan kandidat restoran dari OpenStreetMap melalui
Overpass. Endpoint utama `overpass-api.de` dapat penuh; konfigurasi memakai
mirror fallback OpenStreetMap France, yang terverifikasi mengembalikan data
gedung dan restoran Bandung live pada 29 November 2026. Ketersediaan data tetap
mengikuti kelengkapan OpenStreetMap. User Service menyediakan registrasi publik,
login JWT, validasi sesi, pencabutan sesi saat logout, dan provisioning akun
admin lokal. Docker Compose dan gateway sudah divalidasi secara lokal.
Deployment STB, Cloudflare
Tunnel, dan URL publik belum dilakukan. Endpoint JamHijau dan ParkirIn tersedia
melalui Campus Mobility, tetapi koneksi upstream belum diverifikasi langsung.

## Arsitektur

```mermaid
flowchart LR
    Client[Frontend / API client] --> Gateway[Nginx API Gateway :8080]
    Gateway --> Mobility[Campus Mobility :8000]
    Gateway --> Food[Food Service :8000]
    Gateway --> Planning[Meal Planning :8000]
    Gateway --> User[User Service :8000]
    Planning -->|HTTP via service hostname| Mobility
    Planning -->|HTTP via service hostname| Food
    Mobility -->|campus building choices| Overpass[Overpass API / OpenStreetMap]
    Food -->|nearby restaurant candidates| Overpass
    Mobility -->|optional risk request| JamHijau[JamHijau API]
    Mobility -->|optional parking request| ParkirIn[ParkirIn API]
```

Gateway adalah satu-satunya container yang mempublikasikan port ke host.
Komunikasi antarkontainer memakai nama service di jaringan Docker. Di luar
Docker, service dapat dijalankan pada port lokal 8001–8004. JamHijau dan
ParkirIn hanya dipanggil melalui endpoint eksternal Campus Mobility; keduanya
tidak memengaruhi perhitungan atau urutan rekomendasi Meal Planning.

## Struktur

```text
campus-mobility-service/
  app/
    clients/           # adapter HTTP JamHijau, ParkirIn, dan Overpass
    main.py            # API Mobility dan endpoint data eksternal
    data.py            # lokasi/rute sample
    schemas.py
  tests/               # mobility, Overpass, JamHijau, dan ParkirIn
  requirements.txt
  pytest.ini
  Dockerfile
food-service/
  app/
    clients/           # pencarian restoran Overpass
    main.py
    data.py            # katalog sample legacy
    schemas.py
    services.py
  tests/               # health, Food API, dan discovery
  requirements.txt
  Dockerfile
meal-planning-service/
  app/
    clients/           # HTTP clients untuk Food dan Mobility
    services/          # kalkulasi rekomendasi
    schemas.py
    main.py
  tests/               # aturan bisnis, HTTP clients, dan API
  requirements.txt
  Dockerfile
user-service/
  app/                 # main.py dan schema request auth
  tests/               # health, validasi, dan batasan auth
  requirements.txt
  Dockerfile
frontend/
  src/                 # React UI, API client, types, form tests
  README.md            # setup dan checks frontend
nginx/
  nginx.conf
docs/
  api-contract.md
docker-compose.yml
.env.example
.gitignore
```

## API

Semua service menyediakan `GET /health`. Endpoint utama:

| Service | Method dan path | Fungsi |
|---|---|---|
| Mobility | `GET /locations` | Gedung bernama ITB Ganesha dari OpenStreetMap |
| Mobility | `GET /routes/estimate?...&origin_lat=...&origin_lon=...&destination_lat=...&destination_lon=...` | Estimasi jarak garis lurus pada 4,5 km/jam |
| Mobility | `GET /external/environment-risk?lat=...&lon=...` | Data risiko JamHijau opsional |
| Mobility | `GET /external/parking-availability?lat=...&lng=...&radius_km=2` | Ketersediaan parkir ParkirIn opsional |
| Food | `GET /restaurants` | Daftar restoran sample |
| Food | `GET /restaurants/discover?lat=...&lon=...&radius_m=2000` | Kandidat tempat makan OpenStreetMap |
| Food | `GET /restaurants/{restaurant_id}` | Detail restoran |
| Food | `GET /restaurants/{restaurant_id}/availability?arrival_time=11:40&meal_mode=dine_in` | Status buka, mode layanan, waktu tunggu |
| Meal Planning | `POST /recommendations` | Rekomendasi OSM berdasarkan jadwal dan koordinat gedung |
| User | `POST /auth/register` | Membuat akun user dan sesi cookie |
| User | `POST /auth/login` | Verifikasi akun dan menerbitkan JWT |
| User | `POST /auth/session` | Login web melalui cookie HttpOnly |
| User | `GET /auth/me` | Memvalidasi JWT dan mengembalikan pengguna |
| User | `POST /auth/logout` | Mencabut sesi JWT |

Respons dan aturan API lengkap dijelaskan di [docs/api-contract.md](docs/api-contract.md).
Dokumentasi interaktif FastAPI tersedia di `/docs` pada setiap service.

Contoh request Meal Planning:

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

Dengan data mock saat ini, Warung A menghasilkan `remaining_minutes: 4` dan
`departure_deadline: "12:17"`. Hasil tersebut hanya memverifikasi kalkulasi
terhadap data contoh, bukan kondisi kampus nyata.

## Menjalankan lokal tanpa Docker

Gunakan Python dan PowerShell. Dari root workspace, buat satu virtual
environment bersama, pasang dependency tiap service ke environment tersebut:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r campus-mobility-service\requirements.txt
pip install -r food-service\requirements.txt
pip install -r meal-planning-service\requirements.txt
pip install -r user-service\requirements.txt
```

Buka empat terminal PowerShell pada root workspace dan jalankan satu service
per terminal:

```powershell
Set-Location campus-mobility-service
uvicorn app.main:app --reload --port 8001
```

```powershell
Set-Location food-service
uvicorn app.main:app --reload --port 8002
```

```powershell
Set-Location meal-planning-service
$env:MOBILITY_SERVICE_URL = "http://127.0.0.1:8001"
$env:FOOD_SERVICE_URL = "http://127.0.0.1:8002"
$env:SERVICE_TIMEOUT_SECONDS = "3"
uvicorn app.main:app --reload --port 8003
```

```powershell
Set-Location user-service
$env:JWT_SECRET_KEY = "<secret acak minimal 32 byte>"
$env:AUTH_DATABASE_PATH = ".\data\users.sqlite3"
uvicorn app.main:app --reload --port 8004
```

Generate secret secara lokal menggunakan `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
Pengguna dapat mendaftar dari halaman sign-up frontend. Untuk membuat akun
admin, gunakan `python -m app.provision_user admin@example.com`; perintah
meminta password secara tersembunyi. Untuk Compose, simpan secret di file
`.env` lokal (jangan commit), lalu provision menggunakan
`docker compose exec user-service python -m app.provision_user student@example.com`.
Database akun dan sesi disimpan pada named volume Compose `user-data`.

Periksa `/health` pada port 8001–8004. `POST /recommendations` memerlukan
Mobility dan Food aktif. `.env.example` tidak dimuat otomatis oleh aplikasi
lokal; set environment variable seperti contoh di atas.

## Pengujian

Dengan environment aktif, jalankan tes dari root workspace:

```powershell
Push-Location campus-mobility-service
pytest -q
if ($LASTEXITCODE -ne 0) { throw "Campus Mobility tests failed" }
Pop-Location

Push-Location food-service
pytest -q
if ($LASTEXITCODE -ne 0) { throw "Food Service tests failed" }
Pop-Location

Push-Location meal-planning-service
pytest -q
if ($LASTEXITCODE -ne 0) { throw "Meal Planning tests failed" }
Pop-Location

Push-Location user-service
pytest -q
if ($LASTEXITCODE -ne 0) { throw "User Service tests failed" }
Pop-Location
```

Tes mencakup validasi/error API, kalkulasi rekomendasi, request dependency
HTTP, parser dan API discovery OSM, estimasi koordinat, hashing password,
login JWT, sesi, logout, serta health check. Tes frontend tersedia melalui `npm run lint`, `npm test`, dan
`npm run build` di direktori `frontend`; semua request API pada tes UI memakai
mock.

## Docker Compose dan Nginx

Prasyarat: Docker Desktop berjalan. Compose membangun empat FastAPI service dan
menjalankan Nginx API Gateway pada port host 8080 secara default.

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
# Simpan hasil generator sebagai JWT_SECRET_KEY di .env lokal.
docker compose build
docker compose up -d
docker compose ps
docker compose logs
```

Endpoint melalui gateway:

- `http://127.0.0.1:8080/api/mobility/health`
- `http://127.0.0.1:8080/api/food/restaurants`
- `http://127.0.0.1:8080/api/meal-planning/health`
- `http://127.0.0.1:8080/api/users/health`

Registrasi tersedia di `POST /api/users/auth/register`, dan login di
`POST /api/users/auth/session`; keduanya membuat sesi cookie HttpOnly melalui
frontend. Untuk membuat admin pertama, jalankan
`docker compose exec user-service python -m app.provision_user admin@example.com`.
Detail kontrak ada pada
[docs/api-contract.md](docs/api-contract.md).

Untuk rekomendasi, kirim request contoh di atas ke
`http://127.0.0.1:8080/api/meal-planning/recommendations`. Nginx menghapus
prefix gateway sebelum meneruskan path. Port internal service tidak
dipublikasikan. Setiap container memiliki health check, restart policy, dan
batas awal CPU/memori yang dapat disesuaikan di [docker-compose.yml](docker-compose.yml).
Gunakan `docker compose down` untuk menghentikan stack lokal.

## Integrasi data eksternal (opsional)

Campus Mobility menyediakan endpoint internal adapter JamHijau dan ParkirIn.
Frontend meminta kedua endpoint untuk setiap kartu rekomendasi OSM melalui
Gateway, bukan langsung ke API eksternal. Kegagalan data ditangani terpisah.
Contoh request internal melalui gateway:

```powershell
curl.exe "http://127.0.0.1:8080/api/mobility/external/environment-risk?lat=-6.8915&lon=107.6107"
curl.exe "http://127.0.0.1:8080/api/mobility/external/parking-availability?lat=-6.8932&lng=107.6106&radius_km=2"
```

Pilihan lokasi keberangkatan dan gedung kelas dimuat dari Overpass untuk ITB
Ganesha. Meal Planning memakai koordinat kedua gedung untuk meminta kandidat
restoran OSM dalam radius 2 km dari lokasi keberangkatan. JamHijau dan ParkirIn
ditampilkan pada setiap kartu rekomendasi berdasarkan koordinat restoran;
kegagalan salah satu API eksternal tidak menghalangi hasil rekomendasi atau
data dari API lainnya. UI hanya menampilkan kandidat yang sudah dinilai
terhadap jadwal pengguna, bukan daftar restoran terdekat tanpa konsiderasi waktu.

JamHijau menyediakan prakiraan risiko lingkungan 24 jam dan rentang waktu
hijau. Implementasi memakai profil `umum` secara default, meneruskan response
risiko upstream tanpa mengubah schema, dan menggunakan timeout 10 detik. OpenAPI
JamHijau mengizinkan request `/risk` tanpa autentikasi dengan batas 30
request/menit/IP (burst 10); API key partner memiliki batas 120 request/menit
per key (burst 30). Client ini tidak mengirim API key dan tidak menyimpan
credential.

ParkirIn menyediakan informasi lokasi, slot, tarif, dan jarak dari endpoint
public availability. Data ParkirIn adalah demonstrasi, bukan jaminan
ketersediaan real-time. Client memakai timeout 10 detik dan cache in-memory
selama 45 detik (dapat diatur); cache tidak dibagi antar-container. Dokumentasi
publik serta batas request ParkirIn belum dapat diverifikasi, sehingga tidak
diasumsikan memiliki kuota tertentu. Dine-N-Dash tidak menggunakan fitur
reservasi atau pembayaran ParkirIn.

Campus Mobility mencari gedung bernama pada area universitas ITB Ganesha;
Food Service mencari restoran, kafe, fast food, dan food court dalam radius
yang diminta. Kedua client menggunakan Overpass POST dengan fallback endpoint,
cache in-memory default 60 detik, serta menyertakan atribusi OpenStreetMap.
Endpoint utama default tetap `overpass-api.de`; bila tidak tersedia atau
penuh, client mencoba endpoint fallback yang dikonfigurasi. Konfigurasi
default mengaktifkan `overpass.openstreetmap.fr/api/interpreter`, yang pada
pengujian 29 November 2026 berhasil mengembalikan gedung ITB dan restoran
Bandung secara live. Untuk kandidat OSM,
estimasi waktu jalan menggunakan jarak garis lurus pada 4,5 km/jam; waktu
tunggu diasumsikan 10 menit. Jam buka dan dukungan mode makan berstatus belum
terverifikasi dan tidak digunakan untuk menyingkirkan kandidat. Hasil bukan
jaminan jam operasional, ketersediaan tempat, atau kondisi real-time.

## Frontend web

Frontend React + TypeScript memakai Vite dan API Gateway lokal. Jalankan
backend terlebih dahulu, lalu dari root repository:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Vite mem-proxy request `/api` ke `http://localhost:8080`; pengaturan lain dan
perintah lint/test/build serta detail card JamHijau dan ParkirIn tersedia di
[frontend/README.md](frontend/README.md).
Rekomendasi utama memakai kandidat OSM dengan catatan estimasi; jalur legacy,
katalog Warung, dan rute sample tetap tersedia. Login, pemesanan, dan data
restoran operasional terverifikasi belum tersedia.

## Environment dan keamanan

| Variable | Penggunaan | Default/contoh |
|---|---|---|
| `GATEWAY_PORT` | Port host Nginx di Docker Compose | `8080` |
| `JWT_SECRET_KEY` | Kunci signing JWT User Service, minimal 32 byte | wajib; jangan commit |
| `JWT_ACCESS_TOKEN_TTL_MINUTES` | Masa berlaku access token | `15` |
| `AUTH_COOKIE_SECURE` | Wajibkan HTTPS untuk cookie sesi web | `false` lokal; `true` production |
| `AUTH_DATABASE_PATH` | Lokasi database SQLite User Service | `./data/users.sqlite3` lokal; `/data/users.sqlite3` Compose |
| `MOBILITY_SERVICE_URL` | URL Mobility untuk Meal Planning lokal | `http://127.0.0.1:8001` |
| `FOOD_SERVICE_URL` | URL Food untuk Meal Planning lokal | `http://127.0.0.1:8002` |
| `SERVICE_TIMEOUT_SECONDS` | Timeout request dependency Meal Planning | `3` |
| `JAMHIJAU_BASE_URL` | Base URL JamHijau untuk Mobility | `https://fah.stei.site/api` |
| `JAMHIJAU_DEFAULT_PROFILE` | Profil risiko default | `umum` |
| `JAMHIJAU_TIMEOUT` | Timeout request JamHijau, dalam detik | `10` |
| `PARKIRIN_BASE_URL` | Base URL ParkirIn untuk Mobility | `https://sebatskuy.site/api` |
| `PARKIRIN_TIMEOUT` | Timeout request ParkirIn, dalam detik | `10` |
| `PARKIRIN_CACHE_TTL` | TTL cache ketersediaan ParkirIn, dalam detik | `45` |
| `OVERPASS_BASE_URL` | Endpoint Overpass untuk lokasi dan restoran | `https://overpass-api.de/api/interpreter` |
| `OVERPASS_BASE_URLS` | Daftar fallback Overpass dipisah koma | `https://overpass.openstreetmap.fr/api/interpreter` |
| `OVERPASS_TIMEOUT_SECONDS` | Timeout request Overpass, dalam detik | `30` |
| `OVERPASS_CACHE_TTL_SECONDS` | TTL cache data OSM, dalam detik | `60` |
| `FOOD_DISCOVERY_TIMEOUT_SECONDS` | Timeout pencarian restoran dari Meal Planning | `70` |

`MOBILITY_PORT`, `FOOD_PORT`, `MEAL_PLANNING_PORT`, dan `USER_PORT` di
`.env.example` adalah referensi port untuk perintah Uvicorn lokal; saat ini
port lokal diberikan secara eksplisit pada perintah Uvicorn dan Compose tidak
membaca variabel tersebut.

`.env.example` hanya memberi tempat kosong untuk secret, bukan nilai secret.
Generate `JWT_SECRET_KEY` dan isi hanya pada `.env` lokal sebelum menjalankan
Compose; `.env` diabaikan Git. Compose meneruskan konfigurasi
JamHijau/ParkirIn ke Campus Mobility, Overpass ke Campus Mobility dan Food
Service, serta timeout discovery ke Meal Planning.
Untuk menjalankan Uvicorn tanpa Docker, variabel opsional ini dapat diset di
environment; default URL publik digunakan bila tidak diset. URL dependency
internal Meal Planning tetap memakai hostname `campus-mobility-service` dan
`food-service`. Jangan menyimpan password, token, API key, atau credential di
source code/Git.
Brief AI `Dine_N_Dash_Copilot_Project_Brief.md` juga dikecualikan Git sesuai
permintaan.

## Data mock dan asumsi

- Pilihan gedung ITB Ganesha dan restoran rekomendasi berasal dari Overpass;
  hasil dapat berubah sesuai kelengkapan data OSM dan layanan Overpass.
- Estimasi perjalanan untuk alur OSM memakai jarak garis lurus Haversine pada
  4,5 km/jam; waktu tunggu diasumsikan 10 menit. Jam buka dan dukungan mode
  makan belum diverifikasi.
- Estimasi rute legacy dan katalog Warung A–E tetap berupa data sample.
- Food menyediakan lima restoran sample dengan jam, mode layanan, dan waktu
  tunggu berbasis rentang jam.
- Jam operasional mock dianggap sama setiap hari. Jam buka inklusif, jam
  tutup eksklusif.
- Waktu meal planning adalah waktu lokal tanpa zona waktu, dalam satu hari.
  Jadwal lintas tengah malam tidak didukung dan kandidat semacam itu tidak
  direkomendasikan.
- Untuk `takeaway`, durasi makan di lokasi adalah nol. `dine_in` memerlukan
  `meal_duration_minutes`.
- Akun pengguna dapat dibuat melalui registrasi publik; akun admin diprovisikan
  administrator melalui perintah lokal.
- User Service menyimpan hash password PBKDF2-HMAC-SHA256, bukan password.
- Frontend React web memakai cookie HttpOnly untuk sesi login; integrasi
  React Native/Expo dan SecureStore belum tersedia di repository ini.

## TODO setelah STB tersedia

- Menyiapkan akses/jaringan STB dan environment variable di perangkat.
- Menjalankan serta memverifikasi Docker Compose pada STB.
- Mengonfigurasi Nginx dan Cloudflare Tunnel dengan credential yang dikelola
  di luar source code.
- Menguji deployment dari jaringan luar dan mencatat URL publik yang benar-benar
  terverifikasi.
- Mengintegrasikan aplikasi React Native dan API kelompok lain.

Tidak ada deployment STB, konfigurasi Cloudflare Tunnel, atau URL publik pada
tahap lokal ini.
