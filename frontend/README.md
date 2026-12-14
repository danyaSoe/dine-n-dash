# Frontend Dine-N-Dash

React + TypeScript + Vite. Instruksi utama ada di [README root](../README.md).

- `src/App.tsx`: Home, langkah rute/jadwal, validasi dan request rekomendasi.
- `src/components/AppNavigation.tsx`: hamburger desktop dan bottom navigation mobile.
- `src/components/PersonalPlaces.tsx`: koleksi, favorit, kunjungan, rating bintang, ulasan pribadi, dan profil.
- `src/auth/AuthContext.tsx`: login/registrasi/logout serta pemeriksaan sesi awal. Tidak ada polling otomatis.
- `src/services/api.ts`: HTTP client dan kontrak data.
- `src/services/mealPlannerForm.ts`: validasi dan penyusunan payload.
- `src/utils/calendarExport.ts`: validasi tanggal/waktu dan ekspor Google Calendar atau iCalendar untuk rekomendasi.
- `public/manifest.webmanifest`: standalone web app; bukan dukungan offline.

```bash
npm ci
npm run dev
npm test
npm run build
```

Proxy Vite menggunakan `GATEWAY_PORT` dari `.env` di root proyek (default 8085); set `VITE_API_PROXY_TARGET` hanya jika ingin override. Biarkan `VITE_API_BASE_URL` kosong untuk penggunaan origin yang sama. Build menghasilkan `dist`, yang disajikan Nginx di STB. Registrasi dan login menggunakan cookie HttpOnly, bukan localStorage atau JWT Bearer.

Add to Calendar menggunakan tanggal yang dipilih pada form dan waktu rekomendasi yang tersedia; tanggal tidak dikirim ke backend. Google Calendar membuka draft untuk ditinjau, sedangkan `.ics` diunduh langsung. Lihat bagian Add to Calendar di [README root](../README.md) untuk batasan alamat restoran dan perhitungan waktu.
