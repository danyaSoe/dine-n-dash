import { createContext, useContext, useEffect, useId, useRef, useState } from 'react'
import type { PropsWithChildren } from 'react'
import { getPersonalPlaces, putPersonalPlace } from '../services/api'
import type { PersonalPlace } from '../services/api'
import { useAuth } from '../auth/useAuth'
import { NavigationIcon } from './AppNavigation'

type PlaceIdentity = { restaurant_id: string; restaurant_name: string }
type PlacesState = {
  places: PersonalPlace[]
  loading: boolean
  error: string
  reload: () => void
  save: (place: PersonalPlace) => Promise<void>
  saving: string[]
}
const PlacesContext = createContext<PlacesState | null>(null)

export function PersonalPlacesProvider({ children }: PropsWithChildren) {
  const [places, setPlaces] = useState<PersonalPlace[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)
  const [saving, setSaving] = useState<string[]>([])
  const inFlight = useRef(new Set<string>())
  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    void getPersonalPlaces().then((values) => {
      if (active) setPlaces(values)
    }).catch(() => {
      if (active) setError('Belum bisa memuat tempatmu. Coba lagi.')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [version])

  async function save(value: PersonalPlace) {
    if (inFlight.current.has(value.restaurant_id)) throw new Error('Sedang menyimpan.')
    inFlight.current.add(value.restaurant_id)
    setSaving([...inFlight.current])
    try {
      const saved = await putPersonalPlace(value)
      setPlaces((current) => {
        const rest = current.filter((item) => item.restaurant_id !== saved.restaurant_id)
        return saved.favorite || saved.visited || saved.review || saved.rating !== null ? [saved, ...rest] : rest
      })
    } finally {
      inFlight.current.delete(value.restaurant_id)
      setSaving([...inFlight.current])
    }
  }
  return <PlacesContext.Provider value={{ places, loading, error, saving, save, reload: () => setVersion((n) => n + 1) }}>{children}</PlacesContext.Provider>
}

function usePlaces() {
  const context = useContext(PlacesContext)
  if (!context) throw new Error('Personal places provider missing')
  return context
}

function ActionIcon({ kind }: { kind: 'heart' | 'check' | 'review' }) {
  return <svg viewBox="0 0 24 24" className="ui-icon" fill="currentColor" aria-hidden="true">
    <path d={kind === 'heart' ? 'M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.59 3.81 15.26 3 17 3c3.08 0 5.5 2.42 5.5 5.5 0 3.78-3.4 6.86-8.55 11.54L12 21.35z' : kind === 'check' ? 'M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z' : 'M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zM20.71 7.04a.996.996 0 000-1.41l-2.34-2.34a.996.996 0 00-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z'} />
  </svg>
}

export function PlaceActions({ place }: { place: PlaceIdentity }) {
  const { places, loading, error, saving, save } = usePlaces()
  const ratingGroupId = useId()
  const stored = places.find((item) => item.restaurant_id === place.restaurant_id)
  const value: PersonalPlace = stored ?? { ...place, favorite: false, visited: false, rating: null, review: '' }
  const [editing, setEditing] = useState(false)
  const [draftReview, setDraftReview] = useState('')
  const [draftRating, setDraftRating] = useState('')
  const [notice, setNotice] = useState('')
  const busy = saving.includes(place.restaurant_id)
  const disabled = loading || Boolean(error) || busy
  async function update(patch: Partial<PersonalPlace>, success: string) {
    setNotice('')
    try {
      await save({ ...value, ...patch })
      setNotice(success)
      if ('review' in patch) setEditing(false)
    } catch { setNotice('Belum tersimpan. Coba lagi; jika sesi berakhir, masuk kembali.') }
  }
  function openReview() {
    if (!editing) { setDraftReview(value.review); setDraftRating(value.rating === null ? '' : String(value.rating)) }
    setEditing(!editing)
  }
  return <div className="place-actions">
    <div className="place-actions-row">
      <button type="button" className={`place-action favorite-heart${value.favorite ? ' is-favorite' : ''}`} title={value.favorite ? 'Hapus dari favorit' : 'Simpan ke favorit'} aria-label={`${value.favorite ? 'Hapus dari favorit' : 'Simpan ke favorit'}: ${value.restaurant_name}`} aria-pressed={value.favorite} disabled={disabled} onClick={() => void update({ favorite: !value.favorite }, value.favorite ? 'Dihapus dari favorit.' : 'Ditambahkan ke favorit.')}><ActionIcon kind="heart" /></button>
      <button type="button" className={`place-action${value.visited ? ' is-selected' : ''}`} aria-pressed={value.visited} disabled={disabled} onClick={() => void update({ visited: !value.visited }, value.visited ? 'Tanda kunjungan dihapus.' : 'Ditandai sudah dikunjungi.')}><ActionIcon kind="check" />{value.visited ? 'Sudah dikunjungi' : 'Pernah ke sini?'}</button>
      <button type="button" className="place-action" aria-expanded={editing} disabled={disabled} onClick={openReview}><ActionIcon kind="review" />{value.review || value.rating !== null ? 'Edit ulasan' : 'Tulis ulasan'}</button>
    </div>
    {!editing && (value.review || value.rating !== null) && <div className="saved-review">{value.rating !== null && <span className="saved-stars" role="img" aria-label={`Ratingmu ${value.rating} dari 5`}>{[1,2,3,4,5].map((n) => <StarIcon key={n} filled={n <= value.rating!} />)}</span>}{value.review && <p>{value.review}</p>}<span>Pribadi</span></div>}
    {editing && <div className="review-editor">
      <fieldset className="star-rating"><legend>Ratingmu</legend><div className="star-rating-options">{[1,2,3,4,5].map((n) => <label key={n} className="star-choice"><input type="radio" name={ratingGroupId} value={n} checked={draftRating === String(n)} disabled={busy} aria-label={`${n} dari 5 bintang`} onChange={() => setDraftRating(String(n))} /><StarIcon filled={n <= Number(draftRating)} /></label>)}</div>{draftRating && <button type="button" className="clear-rating" disabled={busy} onClick={() => setDraftRating('')}>Hapus rating</button>}</fieldset>
      <label>Ulasan pribadi<textarea maxLength={1000} rows={3} placeholder="Apa yang ingin kamu ingat dari tempat ini?" value={draftReview} disabled={busy} onChange={(event) => setDraftReview(event.target.value)} /></label>
      <p>Pribadi · {draftReview.length}/1000</p>
      <div className="place-actions-row"><button type="button" className="submit-button" disabled={busy} onClick={() => void update({ review: draftReview, rating: draftRating ? Number(draftRating) : null }, 'Ulasan tersimpan.')}>{busy ? 'Menyimpan…' : 'Simpan ulasan'}</button><button type="button" className="back-button" disabled={busy} onClick={() => setEditing(false)}>Batal</button>{(value.review || value.rating !== null) && <button type="button" className="back-button" disabled={busy} onClick={() => void update({ review: '', rating: null }, 'Ulasan dihapus.')}>Hapus ulasan</button>}</div>
    </div>}
    {notice && <p role="status" className="place-notice">{notice}</p>}
    {error && <p className="place-notice" role="status">Tempat pribadi belum bisa dimuat. Buka “Tempatku” untuk mencoba lagi.</p>}
  </div>
}

export function PersonalPlacesPage({ onBack }: { onBack: () => void }) {
  const { places, loading, error, reload } = usePlaces()
  const [filter, setFilter] = useState<'all' | 'favorites' | 'visited' | 'reviews'>('all')
  const filtered = places.filter((item) => filter === 'all' || (filter === 'favorites' && item.favorite) || (filter === 'visited' && item.visited) || (filter === 'reviews' && Boolean(item.review || item.rating !== null)))
  return <section className="personal-page" aria-labelledby="personal-title">
    <button type="button" className="back-button" onClick={onBack}>← Kembali ke rencana</button>
    <h1 id="personal-title">Tempatku</h1>
    <div className="place-filters" role="group" aria-label="Filter tempat">{([['all','Semua'],['favorites','Favorit'],['visited','Dikunjungi'],['reviews','Ulasanku']] as const).map(([key,label]) => <button type="button" key={key} aria-pressed={filter === key} onClick={() => setFilter(key)}>{label}</button>)}</div>
    {loading ? <p role="status">Memuat tempatmu…</p> : error ? <div role="alert"><p>{error}</p><button type="button" className="retry-button" onClick={reload}>Coba lagi</button></div> : filtered.length === 0 ? <div className="no-results"><h3>Belum ada tempat tersimpan.</h3><button type="button" className="retry-button" onClick={onBack}>Cari tempat makan</button></div> : <div className="recommendation-list">{filtered.map((place) => <article className="recommendation-card" key={place.restaurant_id}><h2 className="personal-place-name">{place.restaurant_name}</h2><PlaceActions place={place} /></article>)}</div>}
  </section>
}


function StarIcon({ filled }: { filled: boolean }) {
  return <svg viewBox="0 0 24 24" className={`star-icon${filled ? ' is-filled' : ''}`} aria-hidden="true"><path d="m12 3 2.78 5.63L21 9.54l-4.5 4.38 1.06 6.2L12 17.19l-5.56 2.93 1.06-6.2L3 9.54l6.22-.91L12 3Z" /></svg>
}

export function ProfilePage({ onLogout, isLoggingOut, logoutError }: { onLogout: () => void; isLoggingOut: boolean; logoutError: string }) {
  const { user } = useAuth()
  return <section className="profile-page" aria-labelledby="profile-title">
    <p className="eyebrow">AKUN PRIBADI</p><h1 id="profile-title">Profil</h1>
    <div className="profile-identity"><span className="profile-avatar" aria-hidden="true"><NavigationIcon name="profile" /></span><div><span className="profile-label">Email akun</span><p>{user?.email}</p></div></div>

    <button type="button" className="profile-logout retry-button" onClick={onLogout} disabled={isLoggingOut}>{isLoggingOut ? 'Keluar…' : 'Keluar dari akun'}</button>
    {logoutError && <p role="alert" className="logout-error">{logoutError}</p>}
  </section>
}
