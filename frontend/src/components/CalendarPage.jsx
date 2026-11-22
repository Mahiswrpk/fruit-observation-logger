import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client.js'
import Badge from './Badge.jsx'

function ProgressBar({ done, total }) {
  const pct = total > 0 ? Math.round((done / total) * 100) : 0
  return (
    <div className="progress-track">
      <div className="progress-fill" style={{ width: `${pct}%` }} />
    </div>
  )
}

function DayCard({ day, linkTo }) {
  const allDone = day.recorded_count === day.fruit_count && day.fruit_count > 0
  const noneDone = day.recorded_count === 0
  const kind = allDone ? 'captured' : noneDone ? 'pending' : 'partial'

  return (
    <Link to={linkTo(day.session_date)} className={`day-card ${kind}`}>
      <div className="day-card-head">
        <div className="day-card-num">Day {day.storage_day}</div>
        <div className="sub">{day.session_date}</div>
      </div>
      <ProgressBar done={day.recorded_count} total={day.fruit_count} />
      <div className="sub" style={{ margin: '4px 0 8px' }}>{day.recorded_count} / {day.fruit_count} fruits recorded</div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
        <Badge kind={day.has_rgb_count > 0 ? 'ok' : 'neutral'}>RGB {day.has_rgb_count}/{day.fruit_count}</Badge>
        <Badge kind={day.has_thermal_count > 0 ? 'ok' : 'neutral'}>TH {day.has_thermal_count}/{day.fruit_count}</Badge>
        <Badge kind={day.has_hsi_count > 0 ? 'ok' : 'neutral'}>HSI {day.has_hsi_count}/{day.fruit_count}</Badge>
        <Badge kind={day.has_iot_count > 0 ? 'ok' : 'neutral'}>IoT {day.has_iot_count}/{day.fruit_count}</Badge>
      </div>
      {!day.workbook_exists && <div className="sub" style={{ marginTop: 8 }}>no file yet — created on first save</div>}
    </Link>
  )
}

// The calendar-of-cards, one per study day — shared by the Dashboard
// (capture) and the Editor (review). Only the heading text and where a
// card links to differ between the two.
export default function CalendarPage({ title, subtitle, linkTo }) {
  const [summary, setSummary] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.calendarSummary().then(setSummary).catch((e) => setError(e.message))
  }, [])

  const notConfigured = summary && !summary.study_start_date

  return (
    <div>
      <div className="page-header">
        <h2>{title}</h2>
        <div className="sub">{subtitle}</div>
      </div>
      {error && <div className="error-banner">{error}</div>}

      {notConfigured && (
        <div className="card">
          <p>
            <code>study_start_date</code> isn't set yet, so the calendar can't be built.{' '}
            <Link to="/settings">Set it up in Settings</Link>.
          </p>
        </div>
      )}

      {summary?.study_start_date && !summary.excel_root_configured && (
        <div className="card">
          <p>The Excel folder isn't configured yet. <Link to="/settings">Set it up in Settings</Link>.</p>
        </div>
      )}

      {summary?.study_start_date && (
        <div className="day-grid">
          {summary.days.map((day) => <DayCard key={day.session_date} day={day} linkTo={linkTo} />)}
        </div>
      )}
    </div>
  )
}
