import { useCallback, useEffect, useId, useMemo, useState } from 'react'

import {
  getEnvironmentRisk,
  getParkingAvailability,
} from '../services/api'
import type {
  Coordinates,
  EnvironmentRiskHour,
  EnvironmentRiskLevel,
  EnvironmentRiskResponse,
  Location,
  ParkingAvailabilityResponse,
  ParkingZone,
} from '../types/api'

interface ResourceState<T> {
  key: string
  status: 'success' | 'error'
  data: T | null
}

type ExternalFetcher<T extends { status: 'success' | 'unavailable' }> = (
  coordinates: Coordinates,
) => Promise<T>

function useExternalResource<T extends { status: 'success' | 'unavailable' }>(
  coordinates: Coordinates | null,
  fetcher: ExternalFetcher<T>,
) {
  const [state, setState] = useState<ResourceState<T> | null>(null)
  const [refreshVersion, setRefreshVersion] = useState(0)
  const key = coordinates
    ? `${coordinates.latitude},${coordinates.longitude}`
    : null

  useEffect(() => {
    if (!coordinates || !key) {
      return
    }

    let active = true
    void fetcher(coordinates)
      .then((response) => {
        if (!active) {
          return
        }
        setState({
          key,
          status: response.status === 'success' ? 'success' : 'error',
          data: response.status === 'success' ? response : null,
        })
      })
      .catch(() => {
        if (active) {
          setState({ key, status: 'error', data: null })
        }
      })
    return () => {
      active = false
    }
  }, [coordinates, fetcher, key, refreshVersion])

  const refresh = useCallback(() => {
    if (coordinates) {
      setState(null)
      setRefreshVersion((current) => current + 1)
    }
  }, [coordinates])
  const currentState = state?.key === key ? state : null

  return {
    status: !coordinates
      ? 'idle'
      : (currentState?.status ?? 'loading'),
    data: currentState?.data ?? null,
    refresh,
  }
}

const wibDateTime = new Intl.DateTimeFormat('id-ID', {
  timeZone: 'Asia/Jakarta',
  day: '2-digit',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

const wibTime = new Intl.DateTimeFormat('id-ID', {
  timeZone: 'Asia/Jakarta',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

const integerFormat = new Intl.NumberFormat('id-ID', {
  maximumFractionDigits: 0,
})

const decimalFormat = new Intl.NumberFormat('id-ID', {
  maximumFractionDigits: 2,
})

const percentFormat = new Intl.NumberFormat('id-ID', {
  style: 'percent',
  maximumFractionDigits: 0,
})

const rupiahFormat = new Intl.NumberFormat('id-ID', {
  style: 'currency',
  currency: 'IDR',
  maximumFractionDigits: 0,
})

function formatWibDateTime(value: string | null | undefined): string | null {
  if (!value) {
    return null
  }

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return null
  }

  return `${wibDateTime.format(date)} WIB`
}

function formatWibTime(value: string | undefined): string | null {
  if (!value) {
    return null
  }

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return null
  }

  return `${wibTime.format(date)} WIB`
}

function getCoordinates(
  latitude: number | undefined,
  longitude: number | undefined,
): Coordinates | null {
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

function getRiskPresentation(level: EnvironmentRiskLevel | undefined) {
  switch (level) {
    case 'HIJAU':
      return { label: 'HIJAU', description: 'Risiko rendah', className: 'green' }
    case 'KUNING':
      return {
        label: 'KUNING',
        description: 'Risiko sedang, perlu perhatian',
        className: 'yellow',
      }
    case 'MERAH':
      return { label: 'MERAH', description: 'Risiko tinggi', className: 'red' }
    default:
      return {
        label: 'Tidak tersedia',
        description: 'Belum ada data risiko untuk jam ini.',
        className: 'unknown',
      }
  }
}

function getCurrentForecastHour(
  hours: EnvironmentRiskHour[],
): EnvironmentRiskHour | null {
  const validHours = hours.filter(
    (hour) => hour.time && !Number.isNaN(Date.parse(hour.time)),
  )
  return validHours[0] ?? null
}

function formatTariff(zone: ParkingZone): string {
  if (zone.currency === 'IDR') {
    return `${rupiahFormat.format(zone.tariff_per_hour)}/jam`
  }
  return `${integerFormat.format(zone.tariff_per_hour)} ${zone.currency}/jam`
}

function EnvironmentCard({
  coordinates,
  idPrefix,
}: {
  coordinates: Coordinates | null
  idPrefix: string
}) {
  const resource = useExternalResource<EnvironmentRiskResponse>(
    coordinates,
    getEnvironmentRisk,
  )
  const data = resource.data?.data
  const hours = data?.hours ?? []
  const currentHour = getCurrentForecastHour(hours)
  const risk = getRiskPresentation(currentHour?.level)
  const greenWindow = data?.greenWindow
  const windowStart = formatWibTime(greenWindow?.start)
  const windowEnd = formatWibTime(greenWindow?.end)
  const timeline = hours.filter(
    (hour) => hour.time && !Number.isNaN(Date.parse(hour.time)),
  )

  return (
    <article
      className="external-card"
      aria-labelledby={`${idPrefix}-environment-title`}
    >
      <div className="external-card-heading">
        <div>
          <p className="eyebrow">Prakiraan pendukung</p>
          <h5 id={`${idPrefix}-environment-title`}>Kondisi Lingkungan</h5>
        </div>
        {coordinates && (
          <button
            className="external-refresh"
            type="button"
            disabled={resource.status === 'loading'}
            onClick={resource.refresh}
          >
            {resource.status === 'loading' ? 'Memuat…' : 'Refresh'}
          </button>
        )}
      </div>

      {coordinates && resource.status === 'loading' && (
        <div className="external-state" role="status" aria-live="polite">
          <span className="external-spinner" aria-hidden="true" />
          Memuat informasi kondisi lingkungan...
        </div>
      )}

      {!coordinates && (
        <p className="external-state">
          Koordinat tempat makan belum tersedia, sehingga informasi kondisi
          lingkungan belum dapat dimuat.
        </p>
      )}

      {coordinates && resource.status === 'error' && (
        <div className="external-error" role="alert">
          <p>Informasi kondisi lingkungan tidak dapat dimuat.</p>
          <button
            className="retry-button"
            type="button"
            onClick={resource.refresh}
          >
            Coba lagi
          </button>
        </div>
      )}

      {coordinates && resource.status === 'success' && data && (
        <>
          {timeline.length === 0 && !greenWindow ? (
            <p className="external-state">
              Belum ada informasi kondisi lingkungan yang tersedia.
            </p>
          ) : (
            <>
              <div className="environment-summary">
                <div>
                  <span className="external-label">
                    Status risiko saat ini
                  </span>
                  <span className={`risk-badge risk-${risk.className}`}>
                    {risk.label}
                  </span>
                  <p>{risk.description}</p>
                </div>
                <div className="green-window">
                  <span className="external-label">Rentang jam hijau</span>
                  <strong>
                    {windowStart && windowEnd
                      ? `${windowStart} – ${windowEnd}`
                      : 'Belum tersedia'}
                  </strong>
                  {typeof greenWindow?.hours === 'number' && (
                    <span>{integerFormat.format(greenWindow.hours)} jam</span>
                  )}
                </div>
              </div>

              {timeline.length > 0 && (
                <div className="risk-timeline">
                  <h6>Prakiraan risiko per jam</h6>
                  <ul>
                    {timeline.map((hour, index) => {
                      const presentation = getRiskPresentation(hour.level)
                      return (
                        <li key={`${hour.time}-${index}`}>
                          <span>{formatWibTime(hour.time)}</span>
                          <span
                            className={`risk-dot risk-dot-${presentation.className}`}
                            aria-hidden="true"
                          />
                          <span>{presentation.label}</span>
                        </li>
                      )
                    })}
                  </ul>
                </div>
              )}
            </>
          )}

          <dl className="external-metadata">
            <div>
              <dt>Profil</dt>
              <dd>{data.profile || 'Tidak tersedia'}</dd>
            </div>
            <div>
              <dt>Koordinat</dt>
              <dd>
                {coordinates
                  ? `${coordinates.latitude}, ${coordinates.longitude}`
                  : 'Tidak tersedia'}
              </dd>
            </div>
            {data.generatedAt && (
              <div>
                <dt>Diperbarui</dt>
                <dd>{formatWibDateTime(data.generatedAt) ?? 'Tidak tersedia'}</dd>
              </div>
            )}
          </dl>
        </>
      )}

      <p className="external-source">Sumber: JamHijau API</p>
    </article>
  )
}

function ParkingCard({
  coordinates,
  idPrefix,
}: {
  coordinates: Coordinates | null
  idPrefix: string
}) {
  const resource = useExternalResource<ParkingAvailabilityResponse>(
    coordinates,
    getParkingAvailability,
  )
  const zones = resource.data?.data ?? []

  return (
    <article
      className="external-card"
      aria-labelledby={`${idPrefix}-parking-title`}
    >
      <div className="external-card-heading">
        <div>
          <p className="eyebrow">Informasi pendukung</p>
          <h5 id={`${idPrefix}-parking-title`}>
            Ketersediaan Parkir Terdekat
          </h5>
        </div>
        {coordinates && (
          <button
            className="external-refresh"
            type="button"
            disabled={resource.status === 'loading'}
            onClick={resource.refresh}
          >
            {resource.status === 'loading' ? 'Memuat…' : 'Refresh'}
          </button>
        )}
      </div>

      {coordinates && resource.status === 'loading' && (
        <div className="external-state" role="status" aria-live="polite">
          <span className="external-spinner" aria-hidden="true" />
          Memuat informasi parkir...
        </div>
      )}

      {!coordinates && (
        <p className="external-state">
          Koordinat tempat makan belum tersedia, sehingga informasi parkir
          belum dapat dimuat.
        </p>
      )}

      {coordinates && resource.status === 'error' && (
        <div className="external-error" role="alert">
          <p>Informasi parkir tidak tersedia saat ini.</p>
          <button
            className="retry-button"
            type="button"
            onClick={resource.refresh}
          >
            Coba lagi
          </button>
        </div>
      )}

      {coordinates && resource.status === 'success' && (
        <>
          {zones.length === 0 ? (
            <p className="external-state">
              Belum ada zona parkir yang ditemukan.
            </p>
          ) : (
            <ul className="parking-zone-list">
              {zones.map((zone) => (
                <li className="parking-zone" key={zone.zone_id}>
                  <div className="parking-zone-heading">
                    <h6>{zone.name}</h6>
                    <span
                      className={`parking-slots${zone.free_slots > 0 ? ' available' : ''}`}
                    >
                      {zone.free_slots > 0 ? 'Slot tersedia' : 'Penuh'}
                    </span>
                  </div>
                  <dl className="parking-details">
                    <div>
                      <dt>Slot tersedia</dt>
                      <dd>
                        {integerFormat.format(zone.free_slots)} /{' '}
                        {integerFormat.format(zone.total_slots)}
                      </dd>
                    </div>
                    <div>
                      <dt>Okupansi</dt>
                      <dd>{percentFormat.format(zone.occupancy_rate)}</dd>
                    </div>
                    <div>
                      <dt>Tarif</dt>
                      <dd>{formatTariff(zone)}</dd>
                    </div>
                    <div>
                      <dt>Jarak</dt>
                      <dd>{decimalFormat.format(zone.distance_km)} km</dd>
                    </div>
                    <div>
                      <dt>Terakhir diperbarui</dt>
                      <dd>
                        {formatWibDateTime(zone.updated_at) ??
                          'Waktu pembaruan tidak tersedia'}
                      </dd>
                    </div>
                  </dl>
                </li>
              ))}
            </ul>
          )}
        </>
      )}

      <p className="parking-disclaimer">
        Informasi parkir berasal dari data demonstrasi ParkirIn dan belum tentu
        mencerminkan kondisi aktual.
      </p>
      <p className="external-source">Sumber: ParkirIn</p>
    </article>
  )
}

export default function ExternalInformation({
  location,
  heading = 'Kondisi lokasi pilihan',
  description = 'Data lingkungan dan parkir membantu perencanaan, tanpa mengubah rekomendasi tempat makan.',
}: {
  location: Location | undefined
  heading?: string
  description?: string
}) {
  const latitude = location?.latitude
  const longitude = location?.longitude
  const coordinates = useMemo(
    () => getCoordinates(latitude, longitude),
    [latitude, longitude],
  )
  const idPrefix = useId()

  return (
    <section
      className="external-section"
      aria-labelledby={`${idPrefix}-external-title`}
    >
      <div className="external-section-heading">
        <p className="eyebrow">Informasi pendukung</p>
        <h4 id={`${idPrefix}-external-title`}>{heading}</h4>
        <p>{description}</p>
      </div>
      <div className="external-card-grid">
        <EnvironmentCard coordinates={coordinates} idPrefix={idPrefix} />
        <ParkingCard coordinates={coordinates} idPrefix={idPrefix} />
      </div>
    </section>
  )
}
