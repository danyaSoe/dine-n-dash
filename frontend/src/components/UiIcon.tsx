type IconName = 'pin' | 'clock' | 'meal' | 'search' | 'bag' | 'bolt'

const paths: Record<IconName, string> = {
  pin: 'M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
  clock: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 6v6l4 2',
  meal: 'M4 3v6m4-6v6M2 3v5a4 4 0 0 0 8 0V3M6 12v9M18 3c-3 3-4 7-4 10h5M19 3v18',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0Zm-2 5 6 6',
  bag: 'M5 7h14l2 14H3L5 7Zm3 0V5a4 4 0 0 1 8 0v2M9 12h.01M15 12h.01',
  bolt: 'M14 2 4 14h7l-1 8L20 10h-7l1-8Z',
}

export default function UiIcon({ name }: { name: IconName }) {
  return (
    <svg className="ui-icon" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  )
}
