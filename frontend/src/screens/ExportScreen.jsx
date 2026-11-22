import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client.js'

export default function ExportScreen() {
  const [days, setDays] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => { api.exportDays().then(setDays).catch((e) => setError(e.message)) }, [])

  return (
    <div>
      <div className="page-header"><h2>Export</h2></div>
      <p className="sub">
        There's no separate export pipeline — every save writes directly into the real workbook at
        your configured Excel folder, on disk, immediately. Nothing here is a download or a copy —
        this list is just a status view of which dates already have a file.
      </p>
      {error && <div className="error-banner">{error}</div>}
      {days && !days.configured && (
        <div className="card"><p>Excel folder isn't configured yet. <Link to="/settings">Set it up in Settings</Link>.</p></div>
      )}
      {days?.configured && (
        <div className="card">
          <table>
            <thead><tr><th>Date</th><th></th></tr></thead>
            <tbody>
              {days.dates.map((d) => (
                <tr key={d}>
                  <td>{d}</td>
                  <td><Link to={`/day/${d}`}>open</Link></td>
                </tr>
              ))}
              {days.dates.length === 0 && <tr><td colSpan={2} className="sub">No day files exist yet.</td></tr>}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
