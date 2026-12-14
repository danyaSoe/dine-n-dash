export type MealMode = 'dine_in' | 'takeaway'

export interface LoginCredentials {
  email: string
  password: string
}

export type RegistrationCredentials = LoginCredentials

export interface AuthUser {
  email: string
  role: 'user' | 'admin'
}

export interface Location {
  id: string
  name: string
  latitude?: number
  longitude?: number
  coordinate_source?: 'OpenStreetMap'
}

export interface Coordinates {
  latitude: number
  longitude: number
}

export type EnvironmentRiskLevel = 'HIJAU' | 'KUNING' | 'MERAH' | null

export interface EnvironmentRiskHour {
  time?: string
  level?: EnvironmentRiskLevel
}

export interface EnvironmentRiskData {
  location?: {
    lat?: number
    lon?: number
    timezone?: string
  }
  profile?: string
  generatedAt?: string
  greenWindow?: {
    start?: string
    end?: string
    hours?: number
  } | null
  hours?: EnvironmentRiskHour[]
  basis?: string[]
  source?: string
}

export interface EnvironmentRiskResponse {
  source: 'JamHijau'
  status: 'success' | 'unavailable'
  data: EnvironmentRiskData | null
  error: string | null
}

export interface ParkingZone {
  zone_id: string
  name: string
  latitude: number
  longitude: number
  total_slots: number
  free_slots: number
  occupancy_rate: number
  tariff_per_hour: number
  currency: string
  updated_at: string | null
  distance_km: number
}

export interface ParkingAvailabilityResponse {
  source: 'ParkirIn'
  status: 'success' | 'unavailable'
  count: number | null
  data: ParkingZone[] | null
  error: string | null
}

export interface LocationsResponse {
  data_source: 'openstreetmap'
  attribution: string
  locations: Location[]
}

export interface OSMRestaurant {
  osm_id: number
  osm_type: 'node' | 'way' | 'relation'
  name: string
  lat: number
  lon: number
  amenity: 'restaurant' | 'cafe' | 'fast_food' | 'food_court'
  cuisine: string | null
  opening_hours: string | null
  website: string | null
  phone: string | null
  street: string | null
}

export interface OSMRestaurantsResponse {
  data_source: 'openstreetmap'
  attribution: string
  center: {
    lat: number
    lon: number
  }
  radius_m: number
  restaurants: OSMRestaurant[]
}

interface RecommendationRequestBase {
  origin: string
  destination: string
  origin_lat: number
  origin_lon: number
  destination_lat: number
  destination_lon: number
  ready_time: string
  class_start: string
  buffer_minutes: number
}

export type RecommendationRequest = RecommendationRequestBase &
  (
    | {
        meal_mode: 'dine_in'
        meal_duration_minutes: number
      }
    | {
        meal_mode: 'takeaway'
        meal_duration_minutes?: never
      }
  )

export interface Recommendation {
  restaurant_id: string
  restaurant_name: string
  data_source?: 'sample' | 'openstreetmap'
  latitude?: number | null
  longitude?: number | null
  opening_hours?: string | null
  operational_data_status?: 'verified' | 'unverified'
  travel_to_restaurant_minutes: number
  waiting_minutes: number
  meal_duration_minutes: number
  travel_to_class_minutes: number
  departure_deadline: string
  remaining_minutes: number
}

export interface RecommendationsResponse {
  data_source?: 'sample' | 'openstreetmap'
  attribution?: string
  estimation_notes?: string[]
  success: boolean
  recommendations: Recommendation[]
  unavailable_reasons: string[]
}
