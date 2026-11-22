import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client.js'
import Badge from '../components/Badge.jsx'
import { ButtonGroup, StageButtons, SingleThumb } from '../components/FormControls.jsx'
import {
  SPOILAGE_OPTIONS, YN_OPTIONS, RIPENESS_STAGES, FRESHNESS_GRADE_OPTIONS, FRESHNESS_GRADE_LEGEND,
  MODALITIES, VIEWS_BY_MODALITY, classifyPath, parseFilesColumn,
} from '../lib/observationConstants.js'

// The Editor — recheck an already-saved fruit/day: the exact photos that
// were chosen for it (read straight off the rgb_files/thermal_files/
// hsi_files columns, not by re-browsing raw folders) sitting next to every
// field that was typed in, all editable. This is the "did we get this
// right" pass, not the capture workflow — EntryScreen (Files tab) is still
// where you go to pick a different source photo.
export default function ReviewEntry() {
  const { sessionDate, fruitId } = useParams()
  const navigate = useNavigate()

  const [fruits, setFruits] = useState([])
  const [days, setDays] = useState([]) // every study day, date+storage_day, for same-fruit day paging
  const [fields, setFields] = useState(null)
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)

  const fruit = useMemo(() => fruits.find((f) => f.fruit_id === fruitId), [fruits, fruitId])

  useEffect(() => {
    // Paging quickly through a fruit's days (the whole point of the day
    // buttons below) means one route param can change before the previous
    // fetch has settled — without this guard, an older, slower request can
    // resolve AFTER a newer one and silently overwrite it with stale data
    // (verified this actually happens: rapid day-to-day clicks showed the
    // previous day's fields on the new day's URL). `cancelled` makes a
    // resolving promise a no-op once its own effect run is no longer current.
    let cancelled = false
    setSaved(false)
    setError(null)
    api.listFruits(sessionDate).then((r) => { if (!cancelled) setFruits(r) }).catch((e) => { if (!cancelled) setError(e.message) })
    api.getObservation(sessionDate, fruitId).then((r) => { if (!cancelled) setFields(r.fields) }).catch((e) => { if (!cancelled) setError(e.message) })
    return () => { cancelled = true }
  }, [sessionDate, fruitId])

  // Fetched once (not per fruit/day) — the same calendar the Dashboard uses,
  // just here to page the SAME fruit forward/back through its days rather
  // than only sideways between fruits on one day.
  useEffect(() => {
    api.calendarSummary().then((res) => setDays(res.days || [])).catch((e) => setError(e.message))
  }, [])

  if (!fields || !fruit) {
    return <div>{error ? <div className="error-banner">{error}</div> : <p className="sub">Loading…</p>}</div>
  }

  const set = (key) => (e) => setFields((f) => ({ ...f, [key]: e.target.value }))
  const setNum = (key) => (e) => setFields((f) => ({ ...f, [key]: e.target.value === '' ? null : Number(e.target.value) }))

  // rgb_files/thermal_files/hsi_files are carried through unchanged inside
  // `fields` (the Editor never reassigns photos, so there's nothing new to
  // compute here) — saving them back is just part of spreading `fields`.
  const save = async () => {
    setSaving(true)
    setError(null)
    try {
      const payload = { ...fields, fruit_id: fruitId, session_date: sessionDate }
      await api.saveObservation(sessionDate, fruitId, payload, {})
      setSaved(true)
    } catch (e) {
      setError(e.message)
    } finally {
      setSaving(false)
    }
  }

  const order = fruits
  const myIdx = order.findIndex((f) => f.fruit_id === fruitId)
  const prevFruit = myIdx > 0 ? order[myIdx - 1] : null
  const nextFruit = myIdx >= 0 && myIdx < order.length - 1 ? order[myIdx + 1] : null

  const dayIdx = days.findIndex((d) => d.session_date === sessionDate)
  const prevDay = dayIdx > 0 ? days[dayIdx - 1] : null
  const nextDay = dayIdx >= 0 && dayIdx < days.length - 1 ? days[dayIdx + 1] : null

  const byModality = {
    rgb: parseFilesColumn(fields.rgb_files, VIEWS_BY_MODALITY.rgb),
    thermal: parseFilesColumn(fields.thermal_files, VIEWS_BY_MODALITY.thermal),
    hsi: parseFilesColumn(fields.hsi_files, VIEWS_BY_MODALITY.hsi),
  }
  const anyImages = MODALITIES.some((m) => Object.keys(byModality[m]).length > 0)

  return (
    <div>
      <div className="page-header">
        <h2>Editor — {fruitId} · {fruit.fruit_type} · day {fields.storage_day ?? '—'} · {sessionDate}</h2>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          {prevDay && (
            <button onClick={() => navigate(`/editor/${prevDay.session_date}/${fruitId}`)} title={`Same fruit, day ${prevDay.storage_day} (${prevDay.session_date})`}>
              ← day {prevDay.storage_day}
            </button>
          )}
          {prevFruit && <button onClick={() => navigate(`/editor/${sessionDate}/${prevFruit.fruit_id}`)}>← {prevFruit.fruit_id}</button>}
          <Link to={`/editor/${sessionDate}`}><button>Day view</button></Link>
          {nextFruit && <button onClick={() => navigate(`/editor/${sessionDate}/${nextFruit.fruit_id}`)}>{nextFruit.fruit_id} →</button>}
          {nextDay && (
            <button onClick={() => navigate(`/editor/${nextDay.session_date}/${fruitId}`)} title={`Same fruit, day ${nextDay.storage_day} (${nextDay.session_date})`}>
              day {nextDay.storage_day} →
            </button>
          )}
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}
      {saved && <div className="card" style={{ borderColor: 'var(--ok)' }}>Saved ✓ — {sessionDate}.xlsx updated for {fruitId}.</div>}

      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', flexWrap: 'wrap', gap: 8 }}>
          <h3 style={{ margin: 0 }}>Images already selected for this fruit</h3>
          <Link to={`/entry/${sessionDate}/${fruitId}`} className="sub">wrong image? reassign it here →</Link>
        </div>
        {!anyImages && <p className="sub">No images assigned yet for this fruit/day — nothing to review here yet.</p>}
        {MODALITIES.map((modality) => {
          const entries = Object.entries(byModality[modality])
          if (!entries.length) return null
          return (
            <div key={modality} style={{ marginTop: 12 }}>
              <div className="sub" style={{ marginBottom: 6, fontWeight: 600, textTransform: 'uppercase' }}>{modality}</div>
              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                {entries.map(([view, path]) => (
                  <div key={view} style={{ width: 160 }}>
                    <SingleThumb modality={modality} entry={{ relative_path: path, name: path, kind: classifyPath(path) }} height={140} />
                    <div className="label" style={{ marginTop: 2 }}>{view}</div>
                  </div>
                ))}
              </div>
            </div>
          )
        })}
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Description — recheck &amp; edit</h3>
        <p className="sub" style={{ marginTop: 0 }}>
          harvest_date {fields.harvest_date ?? '—'} · storage_day {fields.storage_day ?? '—'} (identity fields —
          not editable here)
        </p>

        <fieldset>
          <legend>Modality presence</legend>
          <div className="form-grid">
            {['has_rgb', 'has_thermal', 'has_hsi'].map((k) => (
              <div className="field" key={k}>
                <label>{k}</label>
                <ButtonGroup options={YN_OPTIONS} value={fields[k]} onChange={(v) => setFields((f) => ({ ...f, [k]: v }))} />
              </div>
            ))}
            <div className="field">
              <label>has_iot</label>
              <Badge kind={fields.has_iot === 'Y' ? 'ok' : fields.has_iot === 'N' ? 'danger' : 'neutral'}>
                {fields.has_iot || '—'}
              </Badge>
            </div>
          </div>
        </fieldset>

        <fieldset>
          <legend>Session</legend>
          <div className="form-grid">
            <div className="field">
              <label>session_time</label>
              <ButtonGroup options={['', 'morning', 'evening']} value={fields.session_time}
                onChange={(v) => setFields((f) => ({ ...f, session_time: v }))} />
            </div>
          </div>
        </fieldset>

        <fieldset>
          <legend>Physical measurement</legend>
          <div className="form-grid">
            <div className="field">
              <label>weight_g</label>
              <input type="number" min="0" step="0.1" value={fields.weight_g ?? ''} onChange={setNum('weight_g')} />
            </div>
          </div>
        </fieldset>

        <fieldset>
          <legend>Quality label</legend>
          <div className="form-grid">
            <div className="field full">
              <label>freshness_grade</label>
              <ButtonGroup options={FRESHNESS_GRADE_OPTIONS} value={fields.freshness_grade}
                onChange={(v) => setFields((f) => ({ ...f, freshness_grade: v }))} />
              <p className="sub" style={{ marginTop: 4 }}>{FRESHNESS_GRADE_LEGEND}</p>
            </div>
            <div className="field full">
              <label>ripeness_stage ({fruit.fruit_type})</label>
              <StageButtons options={RIPENESS_STAGES[fruit.fruit_type] || []} value={fields.ripeness_stage}
                onChange={(v) => setFields((f) => ({ ...f, ripeness_stage: v }))} />
            </div>
            <div className="field full">
              <label>spoilage_level *</label>
              <ButtonGroup options={SPOILAGE_OPTIONS} value={fields.spoilage_level}
                onChange={(v) => setFields((f) => ({ ...f, spoilage_level: v }))} />
            </div>
          </div>
        </fieldset>

        <fieldset>
          <legend>Notes</legend>
          <div className="form-grid">
            <div className="field full"><label>texture_notes</label><textarea rows={2} value={fields.texture_notes || ''} onChange={set('texture_notes')} /></div>
            <div className="field full"><label>incident_notes</label><textarea rows={2} value={fields.incident_notes || ''} onChange={set('incident_notes')} /></div>
            <div className="field"><label>defect_type</label><input value={fields.defect_type || ''} onChange={set('defect_type')} /></div>
            <div className="field full"><label>general_notes</label><textarea rows={2} value={fields.general_notes || ''} onChange={set('general_notes')} /></div>
          </div>
        </fieldset>

        <fieldset>
          <legend>Sensor readings</legend>
          <p className="sub" style={{ marginTop: 0 }}>
            Matched from {fields.sensor_matched_file || '—'} at {fields.sensor_matched_timestamp || '—'}
            {fields.sensor_time_offset_minutes != null ? ` (offset ${fields.sensor_time_offset_minutes} min)` : ''}
            {fields.sensor_source_temp_humidity ? ` · T/H source: ${fields.sensor_source_temp_humidity}` : ''}.{' '}
            Fix a value below if it's wrong; to re-run the match against a different time, use{' '}
            <Link to={`/entry/${sessionDate}/${fruitId}`}>the full entry screen</Link> instead.
          </p>
          <div className="form-grid">
            <div className="field"><label>temperature_c</label><input type="number" step="0.1" value={fields.temperature_c ?? ''} onChange={setNum('temperature_c')} /></div>
            <div className="field"><label>humidity_pct</label><input type="number" step="0.1" value={fields.humidity_pct ?? ''} onChange={setNum('humidity_pct')} /></div>
            <div className="field"><label>co2_ppm</label><input type="number" step="1" value={fields.co2_ppm ?? ''} onChange={setNum('co2_ppm')} /></div>
            <div className="field"><label>voc_ppb</label><input type="number" step="1" value={fields.voc_ppb ?? ''} onChange={setNum('voc_ppb')} /></div>
            <div className="field"><label>iaq_index</label><input type="number" step="1" value={fields.iaq_index ?? ''} onChange={setNum('iaq_index')} /></div>
            <div className="field"><label>iaq_accuracy</label><input type="number" step="1" value={fields.iaq_accuracy ?? ''} onChange={setNum('iaq_accuracy')} /></div>
            <div className="field"><label>pressure_hpa</label><input type="number" step="0.1" value={fields.pressure_hpa ?? ''} onChange={setNum('pressure_hpa')} /></div>
            <div className="field"><label>light_lux</label><input type="number" step="1" value={fields.light_lux ?? ''} onChange={setNum('light_lux')} /></div>
          </div>
        </fieldset>

        <button className="primary" onClick={save} disabled={saving}>{saving ? 'Saving…' : `Save ${fruitId} — ${sessionDate}`}</button>
      </div>
    </div>
  )
}
