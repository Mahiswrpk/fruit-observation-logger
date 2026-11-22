import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client.js'
import Badge from '../components/Badge.jsx'

const FRUIT_TYPES = ['apple', 'guava', 'banana']

const COLUMNS = [
  { key: 'fruit_id', label: 'Fruit' },
  { key: 'storage_day', label: 'Day' },
  { key: 'session_date', label: 'Date' },
  { key: 'freshness_grade', label: 'Freshness' },
  { key: 'ripeness_stage', label: 'Ripeness' },
  { key: 'spoilage_level', label: 'Spoilage' },
  { key: 'weight_g', label: 'Weight (g)' },
  { key: 'defect_type', label: 'Defect type' },
  { key: 'texture_notes', label: 'Texture notes' },
  { key: 'incident_notes', label: 'Incident notes' },
  { key: 'general_notes', label: 'General notes' },
]

const SEARCH_FIELDS = ['texture_notes', 'incident_notes', 'general_notes', 'defect_type', 'freshness_grade', 'spoilage_level', 'ripeness_stage']

function YnBadge({ label, value }) {
  const kind = value === 'Y' ? 'ok' : value === 'N' ? 'neutral' : 'warn'
  const text = value === 'Y' ? 'yes' : value === 'N' ? 'no' : '—'
  return <Badge kind={kind}>{label}: {text}</Badge>
}

function cmp(a, b) {
  if (a == null && b == null) return 0
  if (a == null) return 1 // nulls sort last regardless of direction
  if (b == null) return -1
  if (typeof a === 'number' && typeof b === 'number') return a - b
  return String(a).localeCompare(String(b))
}

export default function BrowseScreen() {
  const navigate = useNavigate()
  const [rows, setRows] = useState(null)
  const [error, setError] = useState(null)

  const [fruitType, setFruitType] = useState('')
  const [fruitIds, setFruitIds] = useState(new Set())
  const [flaggedOnly, setFlaggedOnly] = useState(false)
  const [search, setSearch] = useState('')
  const [sortKey, setSortKey] = useState('fruit_id')
  const [sortDir, setSortDir] = useState('asc')

  useEffect(() => {
    api.datasetRows().then((res) => setRows(res.rows)).catch((e) => setError(e.message))
  }, [])

  const availableFruitIds = useMemo(() => {
    if (!rows) return []
    const ids = [...new Set(rows.filter((r) => !fruitType || r.fruit_type === fruitType).map((r) => r.fruit_id))]
    return ids.sort()
  }, [rows, fruitType])

  const toggleFruitId = (id) => {
    setFruitIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const setType = (type) => {
    setFruitType(type)
    setFruitIds(new Set()) // switching type clears the (now stale) id selection
  }

  const filtered = useMemo(() => {
    if (!rows) return []
    const q = search.trim().toLowerCase()
    return rows.filter((r) => {
      if (fruitType && r.fruit_type !== fruitType) return false
      if (fruitIds.size > 0 && !fruitIds.has(r.fruit_id)) return false
      if (flaggedOnly && r.flags.length === 0) return false
      if (q && !SEARCH_FIELDS.some((f) => (r[f] || '').toLowerCase().includes(q))) return false
      return true
    })
  }, [rows, fruitType, fruitIds, flaggedOnly, search])

  const sorted = useMemo(() => {
    const list = [...filtered]
    list.sort((a, b) => (sortDir === 'asc' ? 1 : -1) * cmp(a[sortKey], b[sortKey]))
    return list
  }, [filtered, sortKey, sortDir])

  const sortBy = (key) => {
    if (key === sortKey) setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))
    else { setSortKey(key); setSortDir('asc') }
  }

  const flaggedCount = rows ? rows.filter((r) => r.flags.length > 0).length : 0

  return (
    <div>
      <div className="page-header">
        <h2>Browse</h2>
        <div className="sub">Every fruit, every day, in one sortable/filterable table — for spotting inconsistencies, not fixing them here.</div>
      </div>
      {error && <div className="error-banner">{error}</div>}

      {rows && (
        <>
          <div className="card">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
                <span className="sub" style={{ minWidth: 70 }}>Fruit type:</span>
                <button className={fruitType === '' ? 'primary' : undefined} onClick={() => setType('')}>All</button>
                {FRUIT_TYPES.map((t) => (
                  <button key={t} className={fruitType === t ? 'primary' : undefined} onClick={() => setType(t)}>
                    {t}
                  </button>
                ))}
              </div>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
                <span className="sub" style={{ minWidth: 70 }}>Fruit:</span>
                {availableFruitIds.map((id) => (
                  <button key={id} className={fruitIds.has(id) ? 'primary' : undefined} onClick={() => toggleFruitId(id)}>
                    {id}
                  </button>
                ))}
                {fruitIds.size > 0 && <button onClick={() => setFruitIds(new Set())}>clear</button>}
              </div>
              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
                <button className={flaggedOnly ? 'primary' : undefined} onClick={() => setFlaggedOnly((v) => !v)}>
                  {flaggedOnly ? `Showing flagged only (${flaggedCount})` : `Show flagged only (${flaggedCount} of ${rows.length})`}
                </button>
                <input
                  style={{ flex: '1 1 240px', minWidth: 200 }}
                  placeholder="search notes / defect type…"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
            </div>
          </div>

          <div className="card" style={{ overflowX: 'auto' }}>
            <table style={{ fontSize: 13 }}>
              <thead>
                <tr>
                  {COLUMNS.map((c) => (
                    <th key={c.key} style={{ cursor: 'pointer', whiteSpace: 'nowrap' }} onClick={() => sortBy(c.key)}>
                      {c.label}{sortKey === c.key ? (sortDir === 'asc' ? ' ▲' : ' ▼') : ''}
                    </th>
                  ))}
                  <th>Files</th>
                  <th>Flags</th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((r) => (
                  <tr key={`${r.fruit_id}-${r.session_date}`}
                    onClick={() => navigate(`/editor/${r.session_date}/${r.fruit_id}`)}
                    className={`row-clickable${r.flags.length > 0 ? ' flagged' : ''}`}>
                    <td><strong>{r.fruit_id}</strong> <span className="sub">{r.fruit_type}</span></td>
                    <td>{r.storage_day ?? '—'}</td>
                    <td>{r.session_date}</td>
                    <td style={{ whiteSpace: 'nowrap' }}>{r.freshness_grade || '—'}</td>
                    <td style={{ whiteSpace: 'nowrap' }}>{r.ripeness_stage || '—'}</td>
                    <td style={{ whiteSpace: 'nowrap' }}>{r.spoilage_level || '—'}</td>
                    <td style={{ whiteSpace: 'nowrap' }}>{r.weight_g ?? '—'}</td>
                    <td style={{ maxWidth: 160, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={r.defect_type || ''}>
                      {r.defect_type || '—'}
                    </td>
                    <td style={{ maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={r.texture_notes || ''}>
                      {r.texture_notes || '—'}
                    </td>
                    <td style={{ maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={r.incident_notes || ''}>
                      {r.incident_notes || '—'}
                    </td>
                    <td style={{ maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={r.general_notes || ''}>
                      {r.general_notes || '—'}
                    </td>
                    <td style={{ whiteSpace: 'nowrap' }}>
                      <YnBadge label="R" value={r.has_rgb} /> <YnBadge label="T" value={r.has_thermal} /> <YnBadge label="H" value={r.has_hsi} />
                    </td>
                    <td style={{ whiteSpace: 'nowrap' }}>
                      {r.flags.length > 0 && (
                        <span title={r.flags.join(' · ')}><Badge kind="warn">⚠ {r.flags.length}</Badge></span>
                      )}
                    </td>
                  </tr>
                ))}
                {sorted.length === 0 && (
                  <tr><td colSpan={COLUMNS.length + 2} className="sub">No rows match the current filters.</td></tr>
                )}
              </tbody>
            </table>
          </div>
          <p className="sub">
            {sorted.length} of {rows.length} rows shown. "Flags" are a mechanical check only (a value that reads as better
            than the fruit's own previous recorded day) — always confirm against the actual notes and photos before changing
            anything; click any row to open that fruit/day in the Editor.
          </p>
        </>
      )}
    </div>
  )
}
