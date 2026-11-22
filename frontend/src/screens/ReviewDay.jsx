import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client.js'
import Badge from '../components/Badge.jsx'
import FruitTileGrid from '../components/FruitTileGrid.jsx'

export default function ReviewDay() {
  const { sessionDate } = useParams()
  const navigate = useNavigate()
  const [grid, setGrid] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    setGrid(null)
    setError(null)
    api.sessionGrid(sessionDate).then(setGrid).catch((e) => setError(e.message))
  }, [sessionDate])

  const notConfigured = grid && !grid.excel_root_configured

  return (
    <div>
      <div className="page-header">
        <div>
          <Link to="/editor" className="sub">← back to calendar</Link>
          <h2 style={{ marginTop: 4 }}>Editor · {sessionDate}{grid?.fruits?.[0] ? ` · day ${grid.fruits[0].storage_day ?? '—'}` : ''}</h2>
        </div>
        <div className="field" style={{ maxWidth: 200 }}>
          <label>Jump to date</label>
          <input type="date" value={sessionDate} onChange={(e) => navigate(`/editor/${e.target.value}`)} />
        </div>
      </div>
      {error && <div className="error-banner">{error}</div>}

      {notConfigured && (
        <div className="card">
          <p>The Excel folder isn't configured yet. <Link to="/settings">Set it up in Settings</Link>.</p>
        </div>
      )}

      {grid && !notConfigured && (
        <>
          <div className="status-row">
            <Badge kind="neutral">
              {grid.workbook_exists ? `${sessionDate}.xlsx exists` : `${sessionDate}.xlsx has no rows yet`}
            </Badge>
          </div>
          <FruitTileGrid fruits={grid.fruits} linkTo={(fruitId) => `/editor/${sessionDate}/${fruitId}`} />
        </>
      )}
    </div>
  )
}
