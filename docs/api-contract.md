# Dine-N-Dash API Contract

This document describes the API exposed by the gateway and the behavior expected by clients. Interactive combined documentation is available at `/api/docs/`; its OpenAPI document is `/api/docs/openapi.json`.

## Gateway and service map

The default local gateway is `http://localhost:8085`. Nginx removes the public service prefix before forwarding each request.

| Public prefix | Internal service | Core responsibility |
|---|---|---|
| `/api/mobility` | Campus Mobility | ITB buildings, walking estimates, JamHijau and ParkirIn adapters |
| `/api/food` | Food | Sample restaurant data and live OSM restaurant discovery |
| `/api/meal-planning` | Meal Planning | Checks whether nearby options fit the class schedule |
| `/api/users` | User | Registration, sign-in sessions, current user, sign-out |

All four services expose `GET /health`. For example, `GET /api/meal-planning/health` returns `{"status":"ok","service":"meal-planning-service"}`.

## Campus Mobility

| Method | Public path | Purpose |
|---|---|---|
| GET | `/api/mobility/health` | Health check |
| GET | `/api/mobility/locations` | Named buildings around ITB Ganesha from OpenStreetMap |
| GET | `/api/mobility/routes/estimate` | Sample or coordinate-based walking-time estimate |
| GET | `/api/mobility/external/environment-risk` | Optional JamHijau adapter |
| GET | `/api/mobility/external/parking-availability` | Optional ParkirIn adapter |

`/locations` returns building names, coordinates, the source, and OpenStreetMap attribution. Its available records depend on OSM and Overpass.

For coordinate estimates, `/routes/estimate` accepts `origin`, `destination`, `origin_lat`, `origin_lon`, `destination_lat`, and `destination_lon`. All four coordinates must be supplied together. The estimate uses straight-line Haversine distance at 4.5 km/h; it is not a pedestrian route. Requests without coordinates use the legacy sample route data.

JamHijau accepts `lat` and `lon`; ParkirIn accepts `lat`, `lng`, and optional `radius_km` (default 2). These integrations are additional information and do not change recommendation feasibility or ranking. If an upstream is unavailable, the adapter reports an unavailable status so the core meal plan can still be used.

## Food

| Method | Public path | Purpose |
|---|---|---|
| GET | `/api/food/health` | Health check |
| GET | `/api/food/restaurants` | Five legacy sample restaurants |
| GET | `/api/food/restaurants/discover?lat=...&lon=...&radius_m=1500` | OSM places to eat near a coordinate |
| GET | `/api/food/restaurants/{restaurant_id}` | Sample restaurant detail |
| GET | `/api/food/restaurants/{restaurant_id}/availability` | Sample opening/mode/waiting information |

Discovery requires `lat` (-90 to 90) and `lon` (-180 to 180). `radius_m` is optional, defaults to 1500, and accepts 1 through 10000. The recommendation flow always asks for 1500 m and then independently filters candidates by Haversine distance from the selected origin. OSM opening-hours text is raw map data and is not treated as verified availability.

The legacy availability endpoint accepts `arrival_time` as local `HH:MM` and `meal_mode` as `dine_in` or `takeaway`. It returns sample data only; it should not be interpreted as a live check of an OSM restaurant.

## Meal Planning

| Method | Public path | Purpose |
|---|---|---|
| GET | `/api/meal-planning/health` | Health check |
| POST | `/api/meal-planning/recommendations` | Find options that fit the user's schedule |

Example request:

```json
{
  "origin": "Labtek V",
  "destination": "Labtek VIII",
  "origin_lat": -6.8906,
  "origin_lon": 107.6098,
  "destination_lat": -6.8906,
  "destination_lon": 107.611,
  "ready_time": "11:40",
  "class_start": "12:30",
  "buffer_minutes": 5,
  "meal_mode": "dine_in",
  "meal_duration_minutes": 18
}
```

`origin` and `destination` are display names. The four coordinates are required together for the OSM recommendation flow; without them, the service uses its legacy sample catalog and routes. Times are local 24-hour `HH:MM`, and `class_start` must be later than `ready_time` on the same day. `meal_mode` is `dine_in` or `takeaway`; `meal_duration_minutes` is required for dine-in. Invalid inputs return HTTP 422.

The OSM flow searches within 1.5 km of the origin, retains at most the three nearest restaurants, then estimates travel from origin to restaurant and restaurant to class. Feasibility accounts for the ready time, assumed 10-minute wait, meal duration, and the arrival deadline (`class_start - buffer_minutes`). Feasible recommendations are sorted by greatest remaining time first.

Example response shape:

```json
{
  "success": true,
  "data_source": "openstreetmap",
  "recommendations": [
    {
      "restaurant_id": "node/123",
      "restaurant_name": "Example Cafe",
      "travel_to_restaurant_minutes": 4,
      "waiting_minutes": 10,
      "meal_duration_minutes": 18,
      "travel_to_class_minutes": 5,
      "departure_deadline": "12:07",
      "remaining_minutes": 8
    }
  ],
  "unavailable_reasons": [],
  "attribution": "© OpenStreetMap contributors"
}
```

The walking-time values use straight-line distance at 4.5 km/h. OSM operating hours and supported meal modes are unverified; waiting time is assumed. If no option is feasible, the API returns HTTP 200 with `success: false`, an empty recommendations list, and explanatory reasons. A failed required internal service may return HTTP 503. Food discovery has a longer timeout (`FOOD_DISCOVERY_TIMEOUT_SECONDS`, default 65 seconds) because Overpass can respond slowly.

## User accounts and sessions

| Method | Public path | Result |
|---|---|---|
| POST | `/api/users/auth/register` | Create account and start a session (201) |
| POST | `/api/users/auth/session` | Sign in and start a session (200) |
| GET | `/api/users/auth/me` | Return the current session user (200, or 401) |
| POST | `/api/users/auth/logout` | Revoke the current session and clear cookie (204) |

Registration and sign-in request body:

```json
{
  "email": "student@example.com",
  "password": "at-least-12-characters"
}
```

Email is normalized to lowercase. Passwords are hashed with Scrypt before they are stored in SQLite. Raw session tokens are sent only in an HttpOnly, SameSite=Lax cookie; the database stores a SHA-256 hash of the token. The cookie name is `dnd_session`. The account database is persisted by the Compose `user-data` volume.

Registration rejects a duplicate email with HTTP 409. Invalid request data returns HTTP 422. Incorrect credentials and missing/expired sessions return HTTP 401. New registrations receive the `user` role. Email verification, password reset, role administration, and login rate limiting are not implemented.

Set `AUTH_COOKIE_SECURE=true` when the app is accessed over HTTPS. For a local HTTP preview, keep it `false`. Use HTTPS for real deployments and protect the SQLite volume and host accordingly.

## Errors, timeouts, and integration notes

- HTTP 422: invalid request fields.
- HTTP 401: missing/invalid user session or wrong credentials.
- HTTP 404: unknown sample restaurant or legacy route.
- HTTP 409: email already registered.
- HTTP 502/503: an upstream required by the current operation is unavailable or returned an invalid response.
- JamHijau/ParkirIn failures are reported separately and should not prevent recommendations.

Relevant environment variables include `GATEWAY_PORT` (8085), `FOOD_DISCOVERY_TIMEOUT_SECONDS` (65), `OVERPASS_TIMEOUT_SECONDS` (30), `OVERPASS_BASE_URL`, `OVERPASS_BASE_URLS`, `AUTH_COOKIE_SECURE` (false by default), and `SESSION_TTL_SECONDS` (604800). The root `.env.example` documents the full configuration.


## Personal places (authenticated)

- `GET /api/users/auth/places`: daftar tempat pribadi akun saat ini, `[]` untuk akun tanpa koleksi.
- `PUT /api/users/auth/places`: membuat/memperbarui catatan restoran milik akun dari sesi cookie.
- Tanpa sesi aktif: 401. Input tidak valid: 422.

```json
{
  "restaurant_id": "node/123",
  "restaurant_name": "Contoh tempat",
  "favorite": true,
  "visited": true,
  "rating": 4,
  "review": "Catatan pribadi saya."
}
```

ID dan nama wajib (maksimal 200 karakter). Rating berupa integer 1–5 atau null; review maksimal 1000 karakter. Favorite dan visited dapat diubah terpisah oleh UI, tetapi endpoint menerima satu record lengkap. Catatan dengan favorite=false, visited=false, rating=null dan review kosong dihapus. Ulasan hanya untuk pemilik akun; tidak ada agregasi rating publik. Klien tidak memilih email pemilik melalui request body.

Frontend memeriksa sesi ketika dibuka. Polling 30 detik dan window-focus recheck telah dihapus. Hal ini tidak menonaktifkan masa berlaku atau validasi sesi pada backend.
