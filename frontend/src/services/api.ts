import type {
  Coordinates,
  EnvironmentRiskResponse,
  LocationsResponse,
  OSMRestaurantsResponse,
  ParkingAvailabilityResponse,
  RecommendationRequest,
  RecommendationsResponse,
} from '../types/api'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '')

export class ApiError extends Error {
  public readonly statusCode: number
  public readonly detail: unknown

  constructor(statusCode: number, detail: unknown) {
    super(
      typeof detail === 'string'
        ? detail
        : `Permintaan API gagal (HTTP ${statusCode}).`,
    )
    this.statusCode = statusCode
    this.detail = detail
    this.name = 'ApiError'
  }
}

const pendingGetRequests = new Map<string, Promise<unknown>>()

async function requestJsonUncached<T>(
  url: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(url, init)
  let payload: unknown

  try {
    payload = await response.json()
  } catch {
    if (!response.ok) {
      throw new ApiError(
        response.status,
        `API mengembalikan HTTP ${response.status} tanpa detail JSON.`,
      )
    }
    throw new Error('Respons API bukan JSON yang valid.')
  }

  if (!response.ok) {
    const detail =
      typeof payload === 'object' && payload !== null && 'detail' in payload
        ? payload.detail
        : payload
    throw new ApiError(response.status, detail)
  }

  return payload as T
}

function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${path}`
  const method = (init?.method ?? 'GET').toUpperCase()
  if (method !== 'GET' || init?.signal) {
    return requestJsonUncached<T>(url, init)
  }

  const pendingRequest = pendingGetRequests.get(url)
  if (pendingRequest) {
    return pendingRequest as Promise<T>
  }

  const request = requestJsonUncached<T>(url, init)
  pendingGetRequests.set(url, request)
  void request.then(
    () => {
      if (pendingGetRequests.get(url) === request) {
        pendingGetRequests.delete(url)
      }
    },
    () => {
      if (pendingGetRequests.get(url) === request) {
        pendingGetRequests.delete(url)
      }
    },
  )
  return request
}

export function getLocations(): Promise<LocationsResponse> {
  return requestJson<LocationsResponse>('/api/mobility/locations')
}

export function getRecommendations(
  request: RecommendationRequest,
): Promise<RecommendationsResponse> {
  return requestJson<RecommendationsResponse>(
    '/api/meal-planning/recommendations',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(request),
    },
  )
}

export function getRestaurantDiscoveries(
  coordinates: Coordinates,
  radiusMeters = 2000,
  signal?: AbortSignal,
): Promise<OSMRestaurantsResponse> {
  const query = new URLSearchParams({
    lat: String(coordinates.latitude),
    lon: String(coordinates.longitude),
    radius_m: String(radiusMeters),
  })

  return requestJson<OSMRestaurantsResponse>(
    `/api/food/restaurants/discover?${query}`,
    { signal },
  )
}

export function getEnvironmentRisk(
  coordinates: Coordinates,
  signal?: AbortSignal,
): Promise<EnvironmentRiskResponse> {
  const query = new URLSearchParams({
    lat: String(coordinates.latitude),
    lon: String(coordinates.longitude),
  })

  return requestJson<EnvironmentRiskResponse>(
    `/api/mobility/external/environment-risk?${query}`,
    { signal },
  )
}

export function getParkingAvailability(
  coordinates: Coordinates,
  signal?: AbortSignal,
): Promise<ParkingAvailabilityResponse> {
  const query = new URLSearchParams({
    lat: String(coordinates.latitude),
    lng: String(coordinates.longitude),
    radius_km: '2',
  })

  return requestJson<ParkingAvailabilityResponse>(
    `/api/mobility/external/parking-availability?${query}`,
    { signal },
  )
}
