import { afterEach, describe, expect, it, vi } from 'vitest'

import type { Recommendation, RecommendationRequest } from '../types/api'
import {
  createGoogleCalendarUrl,
  createICalendarContent,
  createMealCalendarEvent,
  downloadICalendarFile,
} from './calendarExport'

const request: RecommendationRequest = {
  origin: 'Labtek V',
  destination: 'Labtek VIII',
  origin_lat: -6.89,
  origin_lon: 107.6,
  destination_lat: -6.88,
  destination_lon: 107.61,
  ready_time: '11:40',
  class_start: '12:30',
  buffer_minutes: 5,
  meal_mode: 'dine_in',
  meal_duration_minutes: 18,
}

const recommendation: Recommendation = {
  restaurant_id: 'node/123',
  restaurant_name: 'Warung A',
  latitude: -6.891,
  longitude: 107.609,
  travel_to_restaurant_minutes: 8,
  waiting_minutes: 10,
  meal_duration_minutes: 18,
  travel_to_class_minutes: 4,
  departure_deadline: '12:21',
  remaining_minutes: 5,
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('calendar export', () => {
  it('builds a complete event from the selected recommendation', () => {
    const event = createMealCalendarEvent(
      request,
      { ...recommendation, restaurant_name: 'Warung Pilihan' },
      '2026-12-14',
    )

    expect(event.summary).toBe('Makan di Warung Pilihan sebelum kelas')
    expect(event.location).toBe('Warung Pilihan, -6.891, 107.609')
    expect(event.start).toBe('2026-12-14T11:40')
    expect(event.end).toBe('2026-12-14T12:20')
    expect(event.description).toContain('Estimasi tiba di restoran: 11:48 WIB.')
    expect(event.description).toContain('Estimasi tiba di kelas: 12:20 WIB.')
    expect(event.description).toContain('Batas keberangkatan dari restoran: 12:21 WIB.')
  })

  it('uses the restaurant name when optional coordinates are absent', () => {
    const event = createMealCalendarEvent(
      request,
      { ...recommendation, latitude: null, longitude: null },
      '2026-12-14',
    )

    expect(event.location).toBe('Warung A')
  })

  it('builds a Google Calendar URL with the correct event title', () => {
    const event = createMealCalendarEvent(request, recommendation, '2026-12-14')
    const url = new URL(createGoogleCalendarUrl(event))

    expect(url.origin).toBe('https://calendar.google.com')
    expect(url.pathname).toBe('/calendar/render')
    expect(url.searchParams.get('action')).toBe('TEMPLATE')
    expect(url.searchParams.get('text')).toBe(
      'Makan di Warung A sebelum kelas',
    )
  })

  it('formats the plan date and event times for Google Calendar', () => {
    const event = createMealCalendarEvent(request, recommendation, '2026-12-14')
    const url = new URL(createGoogleCalendarUrl(event))

    expect(url.searchParams.get('dates')).toBe(
      '20261214T114000/20261214T122000',
    )
  })

  it('uses the Asia/Jakarta timezone for Google Calendar and iCalendar', () => {
    const event = createMealCalendarEvent(request, recommendation, '2026-12-14')
    const url = new URL(createGoogleCalendarUrl(event))
    const content = createICalendarContent(event)

    expect(url.searchParams.get('ctz')).toBe('Asia/Jakarta')
    expect(content).toContain('TZID:Asia/Jakarta\r\n')
    expect(content).toContain('DTSTART;TZID=Asia/Jakarta:20261214T114000')
    expect(content).toContain('DTEND;TZID=Asia/Jakarta:20261214T122000')
  })

  it('produces an RFC 5545 calendar and event structure with CRLF lines', () => {
    const event = createMealCalendarEvent(request, recommendation, '2026-12-14')
    const content = createICalendarContent(event)

    expect(content).toContain('BEGIN:VCALENDAR\r\n')
    expect(content).toContain('VERSION:2.0\r\n')
    expect(content).toContain('PRODID:-//Dine-N-Dash//Meal Plan//ID\r\n')
    expect(content).toContain('BEGIN:VEVENT\r\n')
    expect(content).toContain(`UID:${event.uid}\r\n`)
    expect(content).toMatch(/DTSTAMP:\d{8}T\d{6}Z\r\n/)
    expect(content).toContain('SUMMARY:Makan di Warung A sebelum kelas\r\n')
    expect(content).toContain('LOCATION:Warung A\\, -6.891\\, 107.609\r\n')
    expect(content).toContain('END:VEVENT\r\nEND:VCALENDAR\r\n')
    expect(content.replace(/\r\n/g, '')).not.toContain('\n')
  })

  it('escapes special characters and newlines in iCalendar text', () => {
    const event = createMealCalendarEvent(
      { ...request, origin: 'Labtek, V; \\ say\nnorth' },
      {
        ...recommendation,
        restaurant_name: 'Warung, A; \\ Cabang\nKedua',
      },
      '2026-12-14',
    )
    const content = createICalendarContent(event)
    const unfoldedContent = content.replace(/\r\n[ \t]/g, '')

    expect(unfoldedContent).toContain(
      String.raw`SUMMARY:Makan di Warung\, A\; \\ Cabang\nKedua sebelum kelas`,
    )
    expect(unfoldedContent).toContain(
      String.raw`Lokasi keberangkatan: Labtek\, V\; \\ say\nnorth.`,
    )
  })

  it('rejects invalid event start or end times', () => {
    expect(() =>
      createMealCalendarEvent(
        { ...request, ready_time: '25:60' },
        recommendation,
        '2026-12-14',
      ),
    ).toThrow('Waktu siap berangkat tidak valid')

    expect(() =>
      createMealCalendarEvent(
        { ...request, class_start: '11:30', buffer_minutes: 0 },
        { ...recommendation, remaining_minutes: 0 },
        '2026-12-14',
      ),
    ).toThrow('Estimasi waktu tiba di kelas')
  })

  it('rejects a missing or impossible plan date', () => {
    expect(() =>
      createMealCalendarEvent(request, recommendation, ''),
    ).toThrow('Pilih tanggal rencana makan yang valid')
    expect(() =>
      createMealCalendarEvent(request, recommendation, '2026-02-30'),
    ).toThrow('Pilih tanggal rencana makan yang valid')
  })

  it('keeps special restaurant names encoded safely in calendar output', () => {
    const event = createMealCalendarEvent(
      request,
      { ...recommendation, restaurant_name: 'Kafe "Pagi", & Sore' },
      '2026-12-14',
    )
    const url = new URL(createGoogleCalendarUrl(event))
    const content = createICalendarContent(event)

    expect(url.searchParams.get('text')).toBe(
      'Makan di Kafe "Pagi", & Sore sebelum kelas',
    )
    expect(content).toContain(
      String.raw`SUMMARY:Makan di Kafe "Pagi"\, & Sore sebelum kelas`,
    )
  })

  it('assigns a unique UID to each exported event', () => {
    const first = createMealCalendarEvent(request, recommendation, '2026-12-14')
    const second = createMealCalendarEvent(request, recommendation, '2026-12-14')

    expect(first.uid).not.toBe(second.uid)
  })

  it('downloads an iCalendar Blob and revokes its object URL', () => {
    const anchor = {
      click: vi.fn(),
      remove: vi.fn(),
      href: '',
      download: '',
      hidden: false,
    }
    const appendChild = vi.fn()
    const revokeObjectURL = vi.spyOn(URL, 'revokeObjectURL')
    const createObjectURL = vi
      .spyOn(URL, 'createObjectURL')
      .mockReturnValue('blob:calendar')
    const scheduledCallbacks: Array<() => void> = []
    vi.stubGlobal('document', {
      createElement: vi.fn(() => anchor),
      body: { appendChild },
    })
    vi.stubGlobal('window', {
      setTimeout: (callback: () => void) => {
        scheduledCallbacks.push(callback)
        return 0
      },
    })
    const event = createMealCalendarEvent(request, recommendation, '2026-12-14')

    downloadICalendarFile(event)

    const blob = createObjectURL.mock.calls[0][0]
    expect(blob).toBeInstanceOf(Blob)
    if (blob instanceof Blob) {
      expect(blob.type).toBe('text/calendar;charset=utf-8')
    }
    expect(anchor.download).toBe('dine-n-dash-warung-a-2026-12-14.ics')
    expect(appendChild).toHaveBeenCalledWith(anchor)
    expect(anchor.click).toHaveBeenCalledOnce()
    expect(anchor.remove).toHaveBeenCalledOnce()
    expect(revokeObjectURL).not.toHaveBeenCalled()

    scheduledCallbacks.forEach((callback) => callback())
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:calendar')
  })

  it('describes takeaway without adding an on-site meal duration', () => {
    const takeawayRequest: RecommendationRequest = {
      origin: request.origin,
      destination: request.destination,
      origin_lat: request.origin_lat,
      origin_lon: request.origin_lon,
      destination_lat: request.destination_lat,
      destination_lon: request.destination_lon,
      ready_time: request.ready_time,
      class_start: request.class_start,
      buffer_minutes: request.buffer_minutes,
      meal_mode: 'takeaway',
    }
    const event = createMealCalendarEvent(
      takeawayRequest,
      { ...recommendation, meal_duration_minutes: 0 },
      '2026-12-14',
    )

    expect(event.description).toContain(
      'Mode makan: Takeaway; tidak ada durasi makan di tempat.',
    )
    expect(event.description).toContain('Durasi makan: 0 menit.')
  })
})
