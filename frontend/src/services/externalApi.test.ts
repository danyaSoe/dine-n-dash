import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  getEnvironmentRisk,
  getParkingAvailability,
  getRestaurantDiscoveries,
} from './api'

const coordinates = { latitude: -6.8915, longitude: 107.6107 }

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('external information API client', () => {
  it('uses the internal Food Service discovery endpoint with selected coordinates', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          data_source: 'openstreetmap',
          attribution: '© OpenStreetMap contributors',
          center: { lat: -6.8915, lon: 107.6107 },
          radius_m: 2000,
          restaurants: [],
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    await getRestaurantDiscoveries(coordinates)

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/food/restaurants/discover?lat=-6.8915&lon=107.6107&radius_m=2000',
      { signal: undefined },
    )
  })

  it('uses the internal JamHijau endpoint with selected coordinates', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          source: 'JamHijau',
          status: 'success',
          data: { profile: 'umum', hours: [] },
          error: null,
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    await getEnvironmentRisk(coordinates)

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/mobility/external/environment-risk?lat=-6.8915&lon=107.6107',
      { signal: undefined },
    )
  })

  it('coalesces concurrent GETs for the same external data', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          source: 'JamHijau',
          status: 'success',
          data: { profile: 'umum', hours: [] },
          error: null,
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    await Promise.all([
      getEnvironmentRisk(coordinates),
      getEnvironmentRisk(coordinates),
    ])

    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('uses the internal ParkirIn endpoint with radius and selected coordinates', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          source: 'ParkirIn',
          status: 'success',
          count: 0,
          data: [],
          error: null,
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    await getParkingAvailability(coordinates)

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/mobility/external/parking-availability?lat=-6.8915&lng=107.6107&radius_km=2',
      { signal: undefined },
    )
  })
})
