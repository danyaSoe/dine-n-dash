import type { Location, RecommendationRequest } from '../types/api'

export interface MealPlannerFormValues {
  origin: string
  destination: string
  plan_date: string
  ready_time: string
  class_start: string
  buffer_minutes: string
  meal_mode: 'dine_in' | 'takeaway'
  meal_duration_minutes: string
}

export type MealPlannerFormErrors = Partial<
  Record<keyof MealPlannerFormValues, string>
>

const isValidTime = (value: string): boolean =>
  /^([01]\d|2[0-3]):[0-5]\d$/.test(value)

const isValidDate = (value: string): boolean => {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value)
  if (!match) return false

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

  return (
    year >= 1 &&
    month >= 1 &&
    month <= 12 &&
    day >= 1 &&
    day <= daysInMonth[month - 1]
  )
}

const isNonNegativeInteger = (value: string): boolean =>
  /^\d+$/.test(value)

function hasValidCoordinates(
  location: Location | undefined,
): location is Location & { latitude: number; longitude: number } {
  return (
    typeof location?.latitude === 'number' &&
    typeof location.longitude === 'number' &&
    Number.isFinite(location.latitude) &&
    Number.isFinite(location.longitude) &&
    location.latitude >= -90 &&
    location.latitude <= 90 &&
    location.longitude >= -180 &&
    location.longitude <= 180
  )
}

export function validateMealPlannerForm(
  values: MealPlannerFormValues,
  locations: Location[],
): MealPlannerFormErrors {
  const errors: MealPlannerFormErrors = {}
  const locationsById = new Map(
    locations.map((location) => [location.id, location]),
  )

  if (!values.origin) {
    errors.origin = 'Pilih lokasi keberangkatan.'
  } else if (!locationsById.has(values.origin)) {
    errors.origin = 'Pilih lokasi dari daftar yang tersedia.'
  } else if (!hasValidCoordinates(locationsById.get(values.origin))) {
    errors.origin = 'Koordinat lokasi keberangkatan belum tersedia.'
  }

  if (!values.destination) {
    errors.destination = 'Pilih gedung kelas berikutnya.'
  } else if (!locationsById.has(values.destination)) {
    errors.destination = 'Pilih lokasi dari daftar yang tersedia.'
  } else if (!hasValidCoordinates(locationsById.get(values.destination))) {
    errors.destination = 'Koordinat gedung kelas belum tersedia.'
  }

  if (!isValidDate(values.plan_date)) {
    errors.plan_date = 'Pilih tanggal rencana makan yang valid.'
  }

  if (!isValidTime(values.ready_time)) {
    errors.ready_time = 'Masukkan waktu siap berangkat yang valid.'
  }

  if (!isValidTime(values.class_start)) {
    errors.class_start = 'Masukkan waktu mulai kelas yang valid.'
  } else if (
    isValidTime(values.ready_time) &&
    values.class_start <= values.ready_time
  ) {
    errors.class_start = 'Kelas harus dimulai setelah waktu siap berangkat.'
  }

  if (!isNonNegativeInteger(values.buffer_minutes)) {
    errors.buffer_minutes = 'Masukkan bilangan bulat minimal 0 menit.'
  }

  if (
    values.meal_mode === 'dine_in' &&
    !isNonNegativeInteger(values.meal_duration_minutes)
  ) {
    errors.meal_duration_minutes = 'Masukkan durasi makan minimal 0 menit.'
  }

  return errors
}

export function buildRecommendationRequest(
  values: MealPlannerFormValues,
  locations: Location[],
): RecommendationRequest {
  const originLocation = locations.find(
    (location) => location.id === values.origin,
  )
  const destinationLocation = locations.find(
    (location) => location.id === values.destination,
  )
  if (
    !hasValidCoordinates(originLocation) ||
    !hasValidCoordinates(destinationLocation)
  ) {
    throw new Error(
      'Pilih gedung ITB dengan koordinat OpenStreetMap sebelum membuat rekomendasi.',
    )
  }

  const commonFields = {
    origin: originLocation.name,
    destination: destinationLocation.name,
    origin_lat: originLocation.latitude,
    origin_lon: originLocation.longitude,
    destination_lat: destinationLocation.latitude,
    destination_lon: destinationLocation.longitude,
    ready_time: values.ready_time,
    class_start: values.class_start,
    buffer_minutes: Number(values.buffer_minutes),
  }

  if (values.meal_mode === 'dine_in') {
    return {
      ...commonFields,
      meal_mode: 'dine_in',
      meal_duration_minutes: Number(values.meal_duration_minutes),
    }
  }

  return {
    ...commonFields,
    meal_mode: 'takeaway',
  }
}
