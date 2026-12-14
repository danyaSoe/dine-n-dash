import { describe, expect, it } from 'vitest'

import {
  buildRecommendationRequest,
  validateMealPlannerForm,
  type MealPlannerFormValues,
} from './mealPlannerForm'
import type { Location } from '../types/api'

const locations: Location[] = [
  {
    id: 'way/119419735',
    name: 'Labtek V',
    latitude: -6.8905889,
    longitude: 107.6097841,
  },
  {
    id: 'way/119422837',
    name: 'Labtek VIII',
    latitude: -6.8905802,
    longitude: 107.6109551,
  },
]

const validValues: MealPlannerFormValues = {
  origin: 'way/119419735',
  destination: 'way/119422837',
  plan_date: '2026-12-14',
  ready_time: '11:40',
  class_start: '12:30',
  buffer_minutes: '5',
  meal_mode: 'dine_in',
  meal_duration_minutes: '18',
}

describe('meal planner form', () => {
  it('builds the dine-in request with a numeric meal duration', () => {
    expect(buildRecommendationRequest(validValues, locations)).toEqual({
      origin: 'Labtek V',
      destination: 'Labtek VIII',
      origin_lat: -6.8905889,
      origin_lon: 107.6097841,
      destination_lat: -6.8905802,
      destination_lon: 107.6109551,
      ready_time: '11:40',
      class_start: '12:30',
      buffer_minutes: 5,
      meal_mode: 'dine_in',
      meal_duration_minutes: 18,
    })
  })

  it('omits meal duration from takeaway requests', () => {
    expect(
      buildRecommendationRequest(
        { ...validValues, meal_mode: 'takeaway' },
        locations,
      ),
    ).toEqual({
      origin: 'Labtek V',
      destination: 'Labtek VIII',
      origin_lat: -6.8905889,
      origin_lon: 107.6097841,
      destination_lat: -6.8905802,
      destination_lon: 107.6109551,
      ready_time: '11:40',
      class_start: '12:30',
      buffer_minutes: 5,
      meal_mode: 'takeaway',
    })
  })

  it('rejects invalid time order, fractional minutes, and unknown locations', () => {
    const errors = validateMealPlannerForm(
      {
        ...validValues,
        origin: 'Unknown location',
        class_start: '11:40',
        buffer_minutes: '2.5',
      },
      locations,
    )

    expect(errors.origin).toBe('Pilih lokasi dari daftar yang tersedia.')
    expect(errors.class_start).toBe(
      'Kelas harus dimulai setelah waktu siap berangkat.',
    )
    expect(errors.buffer_minutes).toBe('Masukkan bilangan bulat minimal 0 menit.')
  })

  it('requires meal duration only for dine-in', () => {
    const dineInErrors = validateMealPlannerForm(
      { ...validValues, meal_duration_minutes: '' },
      locations,
    )
    const takeawayErrors = validateMealPlannerForm(
      {
        ...validValues,
        meal_mode: 'takeaway',
        meal_duration_minutes: '',
      },
      locations,
    )

    expect(dineInErrors.meal_duration_minutes).toBe(
      'Masukkan durasi makan minimal 0 menit.',
    )
    expect(takeawayErrors.meal_duration_minutes).toBeUndefined()
  })

  it('rejects selected locations without coordinates', () => {
    const errors = validateMealPlannerForm(
      { ...validValues, origin: 'missing-coordinates' },
      [{ id: 'missing-coordinates', name: 'Gedung tanpa koordinat' }, locations[1]],
    )

    expect(errors.origin).toBe(
      'Koordinat lokasi keberangkatan belum tersedia.',
    )
  })

  it('requires a valid calendar planning date without adding it to the API payload', () => {
    const invalidErrors = validateMealPlannerForm(
      { ...validValues, plan_date: '2026-02-30' },
      locations,
    )

    expect(invalidErrors.plan_date).toBe(
      'Pilih tanggal rencana makan yang valid.',
    )
    expect(buildRecommendationRequest(validValues, locations)).not.toHaveProperty(
      'plan_date',
    )
  })
})
