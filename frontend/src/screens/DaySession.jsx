import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client.js'
import Badge from '../components/Badge.jsx'
import FruitTileGrid from '../components/FruitTileGrid.jsx'

// Day-wide setters for the handful of flags that are usually true/false for
// every fruit at once (did we run the HSI camera today at all, did we run
// thermal today at all) rather than fruit-by-fruit. Each click is its own
// immediate, independent action — no separate "Apply" step to forget, and
// no checked/unchecked state that can only ever go one way: clicking "All →
// N" undoes an earlier "All → Y" (or any wrong hand-typed value) exactly as
// easily as it was set, any time. Only the field you click is touched —
// everything else on every row is left exactly as it is.
function BulkSetRow({ sessionDate, field, label, onApplied }) {
  const [pending, setPending] = useState(null) // 'Y' | 'N' | null
  const [error, setError] = useState(null)
  const [done, setDone] = useState(null)

  const apply = async (value) => {
    setPending(value)
    setError(null)
    setDone(null)
    try {
      const res = await api.bulkSet(sessionDate, { [field]: value })
      setDone(`${label} → ${value} for all ${res.updated_fruit_ids.length} fruits.`)
      onApplied?.()
    } catch (e) {
      setError(e.message)
    } finally {
      setPending(null)
    }
  }

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
      <span style={{ fontSize: 13, minWidth: 140 }}>{label}:</span>
      <button className="primary" disabled={!!pending} onClick={() => apply('Y')}>
        {pending === 'Y' ? '…' : 'All → Y'}
      </button>
      <button disabled={!!pending} onClick={() => apply('N')}>
        {pending === 'N' ? '…' : 'All → N'}
      </button>
      {error && <span style={{ color: 'var(--danger)', fontSize: 12 }}>{error}</span>}
      {done && <span className="sub">{done}</span>}
    </div>
  )
}

function BulkApplyPanel({ sessionDate, onApplied }) {
  return (
    <div className="card">
      <div className="sub" style={{ marginBottom: 10 }}>
        Set for all 12 fruits this day — only the field you click is touched, and clicking again (either
        way) always overrides whatever was there before, including a previous mistaken click:
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        <BulkSetRow sessionDate={sessionDate} field="has_hsi" label="HSI captured today" onApplied={onApplied} />
        <BulkSetRow sessionDate={sessionDate} field="has_thermal" label="Thermal captured today" onApplied={onApplied} />
      </div>
    </div>
  )
}

export default function DaySession() {
  const { sessionDate } = useParams()
  const navigate = useNavigate()
  const [grid, setGrid] = useState(null)
  const [error, setError] = useState(null)

  const load = () => {
    setError(null)
    api.sessionGrid(sessionDate).then(setGrid).catch((e) => setError(e.message))
  }

  useEffect(() => {
    setGrid(null)
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionDate])

  const notConfigured = grid && !grid.excel_root_configured

  return (
    <div>
      <div className="page-header">
        <div>
          <Link to="/" className="sub">← back to calendar</Link>
          <h2 style={{ marginTop: 4 }}>{sessionDate}{grid?.fruits?.[0] ? ` · day ${grid.fruits[0].storage_day ?? '—'}` : ''}</h2>
        </div>
        <div className="field" style={{ maxWidth: 200 }}>
          <label>Jump to date</label>
          <input type="date" value={sessionDate} onChange={(e) => navigate(`/day/${e.target.value}`)} />
        </div>
      </div>
      {error && <div className="error-banner">{error}</div>}

      {notConfigured && (
        <div className="card">
          <p>
            The Excel folder isn't configured yet. <Link to="/settings">Set it up in Settings</Link> before
            logging observations.
          </p>
        </div>
      )}

      {grid && !notConfigured && (
        <>
          <div className="status-row">
            <Badge kind="neutral">
              {grid.workbook_exists ? `${sessionDate}.xlsx exists` : `${sessionDate}.xlsx will be created on first save`}
            </Badge>
          </div>

          <BulkApplyPanel sessionDate={sessionDate} onApplied={load} />

          <FruitTileGrid fruits={grid.fruits} linkTo={(fruitId) => `/entry/${sessionDate}/${fruitId}`} />
        </>
      )}
    </div>
  )
}
