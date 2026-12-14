import { useEffect, useRef, useState } from 'react'
export type AppView = 'home' | 'places' | 'profile'
const destinations = [{ id: 'home', label: 'Home' }, { id: 'places', label: 'Tempatku' }, { id: 'profile', label: 'Profil' }] as const
export function NavigationIcon({ name }: { name: AppView | 'menu' }) {
  const paths = { home: 'M10 20v-6h4v6h5v-8h3L12 3 2 12h3v8z', places: 'M17.5 3c-1.74 0-3.41.81-4.5 2.09C11.41 3.81 9.74 3 8 3 4.92 3 2.5 5.42 2.5 8.5c0 3.78 3.4 6.86 8.55 11.54L12.5 21.35l1.45-1.32C19.1 15.36 22.5 12.28 22.5 8.5 22.5 5.42 20.08 3 17.5 3z', profile: 'M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z', menu: 'M3 6h18v2H3zm0 5h18v2H3zm0 5h18v2H3z' }
  return <svg className="ui-icon" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d={paths[name]} /></svg>
}
export default function AppNavigation({ view, onNavigate, mobile = false }: { view: AppView; onNavigate: (view: AppView) => void; mobile?: boolean }) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const toggle = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (!open) return
    function onKey(event: KeyboardEvent) { if (event.key === 'Escape') { setOpen(false); toggle.current?.focus() } }
    function outside(event: PointerEvent) { if (!ref.current?.contains(event.target as Node)) setOpen(false) }
    document.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', outside)
    return () => { document.removeEventListener('keydown', onKey); document.removeEventListener('pointerdown', outside) }
  }, [open])
  const buttons = destinations.map((item) => <button key={item.id} type="button" aria-current={view === item.id ? 'page' : undefined} onClick={() => { onNavigate(item.id); setOpen(false) }}><NavigationIcon name={item.id} /><span>{item.label}</span></button>)
  if (mobile) return <nav className="mobile-navigation" aria-label="Navigasi utama">{buttons}</nav>
  return <div className="desktop-navigation" ref={ref}>
    <button type="button" ref={toggle} className="nav-toggle" aria-expanded={open} aria-controls="desktop-nav-links" aria-label={open ? 'Tutup navigasi' : 'Buka navigasi'} onClick={() => setOpen(!open)}><NavigationIcon name="menu" /></button>
    {open && <nav id="desktop-nav-links" className="desktop-nav-links" aria-label="Navigasi utama">{buttons}</nav>}
  </div>
}
