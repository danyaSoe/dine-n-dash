import type { Recommendation, RecommendationRequest } from '../types/api'

const TIME_ZONE = 'Asia/Jakarta'
const MINUTES_PER_DAY = 24 * 60

export interface CalendarEvent {
  uid: string
  summary: string
  location: string
  description: string
  start: string
  end: string
  filename: string
}

function invalidCalendarData(message: string): never {
  throw new Error(message)
}

function parseDate(value: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value)
  if (!match) {
    return invalidCalendarData('Pilih tanggal rencana makan yang valid.')
  }

  const year = Number(match[1])
  const month = Number(match[2])
  const day = Number(match[3])
  const leapYear = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0)
  const daysInMonth = [
    31,
    leapYear ? 29 : 28,
    31,
    30,
    31,
    30,
    31,
    31,
    30,
    31,
    30,
    31,
  ]

  if (
    year < 1 ||
    month < 1 ||
    month > 12 ||
    day < 1 ||
    day > daysInMonth[month - 1]
  ) {
    return invalidCalendarData('Pilih tanggal rencana makan yang valid.')
  }

  return value
}

function parseTime(value: string, label: string): number {
  const match = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(value)
  if (!match) {
    return invalidCalendarData(`${label} tidak valid. Gunakan format HH:MM.`)
  }
  return Number(match[1]) * 60 + Number(match[2])
}

function requireNonNegativeInteger(value: number, label: string): number {
  if (!Number.isInteger(value) || value < 0) {
    return invalidCalendarData(`${label} rekomendasi tidak valid.`)
  }
  return value
}

function formatTime(totalMinutes: number): string {
  if (
    !Number.isInteger(totalMinutes) ||
    totalMinutes < 0 ||
    totalMinutes >= MINUTES_PER_DAY
  ) {
    return invalidCalendarData(
      'Waktu rencana melewati tengah malam dan tidak dapat diekspor.',
    )
  }

  const hours = Math.floor(totalMinutes / 60)
  const minutes = totalMinutes % 60
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}`
}

function createUid(): string {
  const randomId =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`
  return `${randomId}@dine-n-dash`
}

function createFilename(restaurantName: string, planDate: string): string {
  const slug = restaurantName
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')

  return `dine-n-dash-${slug || 'restoran'}-${planDate}.ics`
}

export function createMealCalendarEvent(
  request: RecommendationRequest,
  recommendation: Recommendation,
  planDate: string,
): CalendarEvent {
  const date = parseDate(planDate)
  const restaurantName = recommendation.restaurant_name.trim()
  if (!restaurantName) {
    return invalidCalendarData('Nama restoran tidak tersedia.')
  }

  const startMinutes = parseTime(request.ready_time, 'Waktu siap berangkat')
  const classStartMinutes = parseTime(request.class_start, 'Waktu mulai kelas')
  const departureDeadline = parseTime(
    recommendation.departure_deadline,
    'Batas keberangkatan dari restoran',
  )
  const bufferMinutes = requireNonNegativeInteger(
    request.buffer_minutes,
    'Buffer kedatangan',
  )
  const travelToRestaurant = requireNonNegativeInteger(
    recommendation.travel_to_restaurant_minutes,
    'Durasi perjalanan ke restoran',
  )
  const waitingMinutes = requireNonNegativeInteger(
    recommendation.waiting_minutes,
    'Estimasi waktu tunggu',
  )
  const mealDuration = requireNonNegativeInteger(
    recommendation.meal_duration_minutes,
    'Durasi makan',
  )
  const travelToClass = requireNonNegativeInteger(
    recommendation.travel_to_class_minutes,
    'Durasi perjalanan ke kelas',
  )
  const remainingMinutes = requireNonNegativeInteger(
    recommendation.remaining_minutes,
    'Sisa waktu rekomendasi',
  )

  if (
    request.meal_mode === 'dine_in' &&
    mealDuration !== request.meal_duration_minutes
  ) {
    return invalidCalendarData(
      'Durasi makan rekomendasi tidak sesuai dengan rencana. Hitung ulang rekomendasi.',
    )
  }
  if (request.meal_mode === 'takeaway' && mealDuration !== 0) {
    return invalidCalendarData(
      'Durasi makan takeaway pada rekomendasi tidak valid.',
    )
  }

  const restaurantArrival = startMinutes + travelToRestaurant
  const estimatedClassArrival =
    classStartMinutes - bufferMinutes - remainingMinutes
  const actualRestaurantDeparture =
    estimatedClassArrival - travelToClass
  const estimatedServiceComplete =
    restaurantArrival + waitingMinutes + mealDuration
  if (restaurantArrival >= MINUTES_PER_DAY) {
    return invalidCalendarData(
      'Estimasi tiba di restoran melewati tengah malam.',
    )
  }
  if (estimatedServiceComplete >= MINUTES_PER_DAY) {
    return invalidCalendarData(
      'Waktu tunggu atau makan melewati tengah malam.',
    )
  }
  if (
    estimatedClassArrival <= startMinutes ||
    estimatedClassArrival >= MINUTES_PER_DAY
  ) {
    return invalidCalendarData(
      'Estimasi waktu tiba di kelas harus setelah waktu siap berangkat dan pada tanggal yang sama.',
    )
  }
  if (
    actualRestaurantDeparture < estimatedServiceComplete ||
    actualRestaurantDeparture > departureDeadline
  ) {
    return invalidCalendarData(
      'Waktu rekomendasi restoran tidak konsisten. Hitung ulang rekomendasi.',
    )
  }

  const coordinatesPresent =
    typeof recommendation.latitude === 'number' ||
    typeof recommendation.longitude === 'number'
  let location = restaurantName
  if (coordinatesPresent) {
    const { latitude, longitude } = recommendation
    if (
      typeof latitude !== 'number' ||
      typeof longitude !== 'number' ||
      !Number.isFinite(latitude) ||
      !Number.isFinite(longitude) ||
      latitude < -90 ||
      latitude > 90 ||
      longitude < -180 ||
      longitude > 180
    ) {
      return invalidCalendarData('Koordinat restoran pada rekomendasi tidak valid.')
    }
    location = `${restaurantName}, ${latitude}, ${longitude}`
  }

  const modeDescription =
    request.meal_mode === 'dine_in'
      ? `Dine-in; durasi makan ${mealDuration} menit.`
      : 'Takeaway; tidak ada durasi makan di tempat.'
  const coordinateDescription = coordinatesPresent
    ? `\nKoordinat restoran: ${recommendation.latitude}, ${recommendation.longitude}.`
    : ''
  const description = [
    'Rencana makan yang dihasilkan oleh Dine-N-Dash.',
    `Mode makan: ${modeDescription}`,
    `Lokasi keberangkatan: ${request.origin}.`,
    `Siap berangkat: ${request.ready_time} WIB.`,
    `Restoran tujuan: ${restaurantName}.${coordinateDescription}`,
    `Estimasi tiba di restoran: ${formatTime(restaurantArrival)} WIB.`,
    `Perjalanan menuju restoran: ${travelToRestaurant} menit.`,
    `Estimasi waktu tunggu: ${waitingMinutes} menit.`,
    `Durasi makan: ${mealDuration} menit.`,
    `Batas keberangkatan dari restoran: ${recommendation.departure_deadline} WIB.`,
    `Perjalanan menuju kelas: ${travelToClass} menit.`,
    `Estimasi tiba di kelas: ${formatTime(estimatedClassArrival)} WIB.`,
    `Gedung kelas berikutnya: ${request.destination}.`,
    `Waktu mulai kelas: ${request.class_start} WIB.`,
    `Buffer sebelum kelas: ${bufferMinutes} menit.`,
    `Sisa waktu rekomendasi: ${remainingMinutes} menit.`,
  ].join('\n')

  return {
    uid: createUid(),
    summary: `Makan di ${restaurantName} sebelum kelas`,
    location,
    description,
    start: `${date}T${formatTime(startMinutes)}`,
    end: `${date}T${formatTime(estimatedClassArrival)}`,
    filename: createFilename(restaurantName, date),
  }
}

function googleDateTime(value: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value)
  if (!match) {
    return invalidCalendarData('Tanggal atau waktu event tidak valid.')
  }
  return `${match[1]}${match[2]}${match[3]}T${match[4]}${match[5]}00`
}

export function createGoogleCalendarUrl(event: CalendarEvent): string {
  const parameters = new URLSearchParams({
    action: 'TEMPLATE',
    text: event.summary,
    dates: `${googleDateTime(event.start)}/${googleDateTime(event.end)}`,
    details: event.description,
    location: event.location,
    ctz: TIME_ZONE,
  })

  return `https://calendar.google.com/calendar/render?${parameters.toString()}`
}

function escapeICalendarText(value: string): string {
  return value
    .replace(/\\/g, '\\\\')
    .replace(/\r\n|\r|\n/g, '\\n')
    .replace(/,/g, '\\,')
    .replace(/;/g, '\\;')
}

function toICalendarDateTime(value: string): string {
  return `${googleDateTime(value)}`
}

function foldLine(line: string): string {
  const encoder = new TextEncoder()
  const folded: string[] = []
  let current = ''
  let byteLength = 0

  for (const character of line) {
    const characterLength = encoder.encode(character).length
    if (byteLength + characterLength > 75) {
      folded.push(current)
      current = ` ${character}`
      byteLength = 1 + characterLength
    } else {
      current += character
      byteLength += characterLength
    }
  }

  folded.push(current)
  return folded.join('\r\n')
}

export function createICalendarContent(event: CalendarEvent): string {
  const timestamp = new Date()
    .toISOString()
    .replace(/[-:]/g, '')
    .replace(/\.\d{3}Z$/, 'Z')
  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Dine-N-Dash//Meal Plan//ID',
    'CALSCALE:GREGORIAN',
    'BEGIN:VTIMEZONE',
    `TZID:${TIME_ZONE}`,
    'BEGIN:STANDARD',
    'DTSTART:19700101T000000',
    'TZOFFSETFROM:+0700',
    'TZOFFSETTO:+0700',
    'TZNAME:WIB',
    'END:STANDARD',
    'END:VTIMEZONE',
    'BEGIN:VEVENT',
    `UID:${event.uid}`,
    `DTSTAMP:${timestamp}`,
    `DTSTART;TZID=${TIME_ZONE}:${toICalendarDateTime(event.start)}`,
    `DTEND;TZID=${TIME_ZONE}:${toICalendarDateTime(event.end)}`,
    `SUMMARY:${escapeICalendarText(event.summary)}`,
    `LOCATION:${escapeICalendarText(event.location)}`,
    `DESCRIPTION:${escapeICalendarText(event.description)}`,
    'END:VEVENT',
    'END:VCALENDAR',
  ]

  return `${lines.map(foldLine).join('\r\n')}\r\n`
}

export function downloadICalendarFile(event: CalendarEvent): void {
  const blob = new Blob([createICalendarContent(event)], {
    type: 'text/calendar;charset=utf-8',
  })
  const objectUrl = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = objectUrl
  anchor.download = event.filename
  anchor.hidden = true
  document.body.appendChild(anchor)

  try {
    anchor.click()
  } finally {
    anchor.remove()
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0)
  }
}
