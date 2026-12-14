import { useMemo, useState } from 'react'

import type { Recommendation, RecommendationRequest } from '../types/api'
import {
  createGoogleCalendarUrl,
  createMealCalendarEvent,
  downloadICalendarFile,
} from '../utils/calendarExport'
import UiIcon from './UiIcon'

interface CalendarActionsProps {
  request: RecommendationRequest
  recommendation: Recommendation
  planDate: string
}

function CalendarActions({
  request,
  recommendation,
  planDate,
}: CalendarActionsProps) {
  const [feedback, setFeedback] = useState('')
  const calendarResult = useMemo(() => {
    try {
      return {
        event: createMealCalendarEvent(request, recommendation, planDate),
        error: '',
      }
    } catch (error: unknown) {
      return {
        event: null,
        error:
          error instanceof Error
            ? error.message
            : 'Data waktu kalender tidak valid.',
      }
    }
  }, [planDate, recommendation, request])
  const event = calendarResult.event
  const googleCalendarUrl = event
    ? createGoogleCalendarUrl(event)
    : undefined

  function downloadCalendar() {
    if (!event) return
    setFeedback('')

    try {
      downloadICalendarFile(event)
      setFeedback('Unduhan file kalender dimulai.')
    } catch {
      setFeedback('File kalender tidak dapat diunduh. Coba lagi.')
    }
  }

  return (
    <div className="calendar-actions" aria-label="Tambahkan rencana ke kalender">
      {googleCalendarUrl ? (
        <a
          className="calendar-action calendar-action-primary"
          href={googleCalendarUrl}
          target="_blank"
          rel="noopener noreferrer"
          onClick={() =>
            setFeedback(
              'Google Calendar dibuka untuk meninjau dan menyimpan event.',
            )
          }
        >
          <UiIcon name="calendar" />
          Add to Google Calendar
        </a>
      ) : (
        <button
          className="calendar-action calendar-action-primary"
          type="button"
          disabled
        >
          <UiIcon name="calendar" />
          Add to Google Calendar
        </button>
      )}

      <button
        className="calendar-action calendar-action-secondary"
        type="button"
        disabled={!event}
        onClick={downloadCalendar}
      >
        <UiIcon name="download" />
        Download Calendar (.ics)
      </button>

      {calendarResult.error && (
        <p className="calendar-feedback calendar-error" role="alert">
          Kalender tidak tersedia: {calendarResult.error}
        </p>
      )}
      {feedback && (
        <p className="calendar-feedback" role="status">
          {feedback}
        </p>
      )}
    </div>
  )
}

export default CalendarActions
