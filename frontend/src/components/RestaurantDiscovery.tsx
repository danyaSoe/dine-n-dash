import { useEffect, useMemo, useRef, useState } from 'react'

import ExternalInformation from './ExternalInformation'
import { ApiError, getRestaurantDiscoveries } from '../services/api'
import type {
  Coordinates,
  Location,
  OSMRestaurant,
  OSMRestaurantsResponse,
} from '../types/api'

const SEARCH_RADIUS_METERS = 2000

type DiscoveryState =
  | { key: string; status: 'loading' }
  | { key: string; status: 'error'; message: string }
  | {
      key: string
      status: 'success'
      response: OSMRestaurantsResponse
    }

function getCoordinates(location: Location | undefined): Coordinates | null {
  const latitude = location?.latitude
  const longitude = location?.longitude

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
    return null
  }

  return { latitude, longitude }
}

function getDiscoveryErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.statusCode === 502) {
      return 'Layanan pencarian OpenStreetMap sedang tidak tersedia.'
    }
    if (typeof error.detail === 'string') {
      return error.detail
    }
  }

  if (error instanceof TypeError) {
    return 'Koneksi ke API Dine-N-Dash gagal. Periksa koneksi, lalu coba lagi.'
  }

  return 'Daftar tempat makan belum dapat dimuat. Coba lagi.'
}

function formatCoordinates(restaurant: OSMRestaurant): string {
  return `${restaurant.lat.toFixed(5)}, ${restaurant.lon.toFixed(5)}`
}

function DiscoveredRestaurantCard({
  restaurant,
  expanded,
  loaded,
  onToggle,
}: {
  restaurant: OSMRestaurant
  expanded: boolean
  loaded: boolean
  onToggle: () => void
}) {
  const restaurantLocation: Location = {
    id: `${restaurant.osm_type}/${restaurant.osm_id}`,
    name: restaurant.name,
    latitude: restaurant.lat,
    longitude: restaurant.lon,
  }

  return (
    <li className="discovered-restaurant">
      <article>
        <div className="discovered-restaurant-heading">
          <div>
            <h3>{restaurant.name}</h3>
            <p className="discovered-restaurant-category">
              {restaurant.amenity.replace('_', ' ')}
              {restaurant.cuisine && ` · ${restaurant.cuisine}`}
            </p>
          </div>
          <span className="discovered-restaurant-source">OpenStreetMap</span>
        </div>

        <dl className="discovered-restaurant-details">
          <div>
            <dt>Koordinat</dt>
            <dd>{formatCoordinates(restaurant)}</dd>
          </div>
          {restaurant.street && (
            <div>
              <dt>Alamat</dt>
              <dd>{restaurant.street}</dd>
            </div>
          )}
          {restaurant.opening_hours && (
            <div>
              <dt>Jam buka dari OSM</dt>
              <dd>{restaurant.opening_hours}</dd>
            </div>
          )}
        </dl>

        <button
          className="discovery-detail-button"
          type="button"
          aria-expanded={expanded}
          onClick={onToggle}
        >
          {expanded
            ? 'Tutup informasi lingkungan dan parkir'
            : 'Lihat informasi lingkungan dan parkir'}
        </button>

        {loaded && (
          <div
            className="discovered-restaurant-external"
            hidden={!expanded}
          >
            <ExternalInformation
              location={restaurantLocation}
              heading={`Informasi sekitar ${restaurant.name}`}
              description="Data pendukung untuk koordinat restoran ini; tidak mengubah rekomendasi makanan."
            />
          </div>
        )}
      </article>
    </li>
  )
}

export default function RestaurantDiscovery({
  location,
}: {
  location: Location | undefined
}) {
  const coordinates = useMemo(() => getCoordinates(location), [location])
  const locationKey = coordinates
    ? `${location?.id}:${coordinates.latitude},${coordinates.longitude}`
    : null
  const [state, setState] = useState<DiscoveryState | null>(null)
  const [expandedRestaurant, setExpandedRestaurant] = useState<{
    locationKey: string
    restaurantKey: string
  } | null>(null)
  const [openedRestaurantKeys, setOpenedRestaurantKeys] = useState<Set<string>>(
    () => new Set(),
  )
  const requestController = useRef<AbortController | null>(null)
  const currentState = state?.key === locationKey ? state : null

  useEffect(() => {
    requestController.current?.abort()
  }, [locationKey])

  useEffect(
    () => () => {
      requestController.current?.abort()
    },
    [],
  )

  async function searchRestaurants() {
    if (!coordinates || !locationKey) {
      return
    }

    requestController.current?.abort()
    const controller = new AbortController()
    requestController.current = controller
    setExpandedRestaurant(null)
    setOpenedRestaurantKeys(new Set())
    setState({ key: locationKey, status: 'loading' })

    try {
      const response = await getRestaurantDiscoveries(
        coordinates,
        SEARCH_RADIUS_METERS,
        controller.signal,
      )
      if (!controller.signal.aborted) {
        setState({ key: locationKey, status: 'success', response })
      }
    } catch (error: unknown) {
      if (!controller.signal.aborted) {
        setState({
          key: locationKey,
          status: 'error',
          message: getDiscoveryErrorMessage(error),
        })
      }
    }
  }

  const restaurants =
    currentState?.status === 'success'
      ? currentState.response.restaurants
      : []

  return (
    <section
      className="restaurant-discovery"
      aria-labelledby="restaurant-discovery-title"
    >
      <div className="restaurant-discovery-heading">
        <div>
          <p className="eyebrow">Jelajahi tempat di sekitar</p>
          <h2 id="restaurant-discovery-title">Restoran Terdekat</h2>
          <p>
            Cari data OpenStreetMap dalam radius 2 km dari lokasi keberangkatan.
            Tempat yang sesuai jadwal juga dapat muncul pada rekomendasi utama.
          </p>
        </div>
        <button
          className="discovery-search-button"
          type="button"
          disabled={!coordinates || currentState?.status === 'loading'}
          onClick={() => void searchRestaurants()}
        >
          {currentState?.status === 'loading'
            ? 'Mencari restoran…'
            : currentState?.status === 'success'
              ? 'Perbarui daftar'
              : currentState?.status === 'error'
                ? 'Coba lagi'
                : 'Cari restoran'}
        </button>
      </div>

      {!coordinates && (
        <p className="discovery-message">
          Koordinat lokasi keberangkatan belum tersedia. Pilih lokasi kampus
          yang memiliki koordinat untuk mencari restoran.
        </p>
      )}

      {coordinates && currentState?.status === 'loading' && (
        <p className="discovery-message" role="status" aria-live="polite">
          <span className="external-spinner" aria-hidden="true" />
          Memuat daftar restoran dari OpenStreetMap…
        </p>
      )}

      {coordinates && currentState?.status === 'error' && (
        <p className="discovery-error" role="alert">
          {currentState.message}
        </p>
      )}

      {coordinates &&
        currentState?.status === 'success' &&
        restaurants.length === 0 && (
          <p className="discovery-message">
            Belum ada restoran yang ditemukan di area pencarian ini.
          </p>
        )}

      {restaurants.length > 0 && (
        <ul className="discovered-restaurant-list">
          {restaurants.map((restaurant) => {
            const restaurantKey = `${restaurant.osm_type}/${restaurant.osm_id}`
            const isExpanded =
              expandedRestaurant?.locationKey === locationKey &&
              expandedRestaurant.restaurantKey === restaurantKey

            return (
              <DiscoveredRestaurantCard
                key={restaurantKey}
                restaurant={restaurant}
                expanded={isExpanded}
                loaded={openedRestaurantKeys.has(restaurantKey)}
                onToggle={() => {
                  if (isExpanded) {
                    setExpandedRestaurant(null)
                    return
                  }
                  setOpenedRestaurantKeys((current) =>
                    current.has(restaurantKey)
                      ? current
                      : new Set(current).add(restaurantKey),
                  )
                  setExpandedRestaurant({
                    locationKey: locationKey ?? '',
                    restaurantKey,
                  })
                }}
              />
            )
          })}
        </ul>
      )}

      {currentState?.status === 'success' && (
        <p className="discovery-attribution">
          {currentState.response.attribution}.{' '}
          <a
            href="https://www.openstreetmap.org/copyright"
            target="_blank"
            rel="noreferrer"
          >
            Lisensi dan atribusi
          </a>
        </p>
      )}
    </section>
  )
}
