import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client.js'
import Badge from '../components/Badge.jsx'
import { ButtonGroup, StageButtons, SingleThumb } from '../components/FormControls.jsx'
import {
  SPOILAGE_OPTIONS, YN_OPTIONS, RIPENESS_STAGES, FRESHNESS_GRADE_OPTIONS, FRESHNESS_GRADE_LEGEND,
  MODALITIES, VIEWS_BY_MODALITY, EMPTY_ASSIGNED, classifyPath,
} from '../lib/observationConstants.js'

const HSI_NAME_RE = /^([A-Za-z]+)_(\d+)_([A-Za-z]+)\.bil$/i
const DC_IR_RE = /^(DC|IR)_(\d+)\.(jpe?g)$/i

// The thermal camera writes an IR_ (actual thermal) + DC_ (its own visual/
// RGB-like channel) frame per shot, consecutively numbered (IR_13184 pairs
// with DC_13185, IR_13186 with DC_13187, ...) — occasional gaps happen
// (dropped frames) so a missing companion is normal, not an error.
function findThermalCompanion(entries, entry) {
  const m = entry.name.match(DC_IR_RE)
  if (!m) return null
  const [, prefix, numStr, ext] = m
  const num = Number(numStr)
  const isIr = prefix.toUpperCase() === 'IR'
  const companionNum = isIr ? num + 1 : num - 1
  const companionName = `${isIr ? 'DC' : 'IR'}_${String(companionNum).padStart(numStr.length, '0')}.${ext}`.toLowerCase()
  return entries.find((e) => e.name.toLowerCase() === companionName) || null
}

function captureOrderHint(fruitType, speciesIndex) {
  if (fruitType === 'apple' || fruitType === 'guava') {
    return `Capture order: the first "top" shot after a gap starts a new fruit. This is fruit #${speciesIndex} of that species — count top-shot groups from the start of the ${fruitType} block.`
  }
  if (fruitType === 'banana') {
    return `Banana orientation rule: the banana pointing RIGHT in frame is fruit #1, and so on in order. This is fruit #${speciesIndex}.`
  }
  return null
}

// One row of TOP/BOTTOM/SIDE buttons — buttons rather than a dropdown so
// assigning a view is a single tap, and the currently-assigned view (if
// any) is visible at a glance rather than hidden behind a selected option.
function ViewButtons({ views, assigned, onPick, label }) {
  return (
    <div style={{ marginTop: 6 }}>
      {label && <div className="sub" style={{ marginBottom: 4 }}>{label}</div>}
      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
        {views.map((v) => {
          const isAssigned = !!assigned[v]
          return (
            <button key={v} className={isAssigned ? 'primary' : undefined} onClick={() => onPick(v)}>
              {isAssigned ? `${v} ✓` : v}
            </button>
          )
        })}
      </div>
    </div>
  )
}

// IR (thermal reading) always on the left, DC (visual companion) always on
// the right — regardless of which one happens to be the "current" file
// being paged through — plus, further right again, whichever RGB view(s)
// are already assigned for this same fruit/day, so all three angles on the
// same fruit sit in one row for a quick cross-check.
function FileThumb({ modality, entry, companion, rgbViewsForCompanion, rgbAssignedFromCompanion, onAssignCompanion }) {
  if (!companion) return <SingleThumb modality={modality} entry={entry} />
  const isEntryIr = /^IR_/i.test(entry.name)
  const irEntry = isEntryIr ? entry : companion
  const dcEntry = isEntryIr ? companion : entry
  const assignedRgb = Object.entries(rgbAssignedFromCompanion || {}).filter(([, p]) => p)

  return (
    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
      <div style={{ flex: 1, minWidth: 180 }}>
        <SingleThumb modality={modality} entry={irEntry} height={300} />
        <div className="label" style={{ marginTop: 2 }}>thermal / IR</div>
      </div>
      <div style={{ flex: 1, minWidth: 180 }}>
        <SingleThumb modality={modality} entry={dcEntry} height={300} />
        <div className="label" style={{ marginTop: 2 }}>visual / DC (paired shot)</div>
        <ViewButtons views={rgbViewsForCompanion} assigned={rgbAssignedFromCompanion}
          onPick={(view) => onAssignCompanion(view, dcEntry)}
          label="Also save this paired DC shot as this fruit's RGB:" />
      </div>
      {assignedRgb.length > 0 && (
        <div style={{ flex: 1, minWidth: 180 }}>
          {assignedRgb.map(([view, path]) => (
            <div key={view} style={{ marginBottom: 6 }}>
              <SingleThumb modality="rgb" entry={{ relative_path: path, name: path, kind: classifyPath(path) }} height={140} />
              <div className="label" style={{ marginTop: 2 }}>RGB {view} (already assigned)</div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function PhotoBrowser({ modality, folders, fruitType, speciesIndex, assigned, onAssign, onRemove, rgbAssigned, onAssignCompanion }) {
  const [activeGuess, setActiveGuess] = useState(0)
  const [manualPath, setManualPath] = useState('')
  const [manualEntries, setManualEntries] = useState(null)
  const [idx, setIdx] = useState(0)

  const info = folders?.modalities?.[modality]
  const guesses = info?.guesses || []
  let entries = guesses[activeGuess]?.entries || []

  if (modality === 'hsi' && entries.length) {
    entries = [...entries].sort((a, b) => {
      const am = a.name.match(HSI_NAME_RE)
      const bm = b.name.match(HSI_NAME_RE)
      const aMine = am && Number(am[2]) === speciesIndex ? 0 : 1
      const bMine = bm && Number(bm[2]) === speciesIndex ? 0 : 1
      return aMine - bMine
    })
  }

  const shown = manualEntries !== null ? manualEntries : entries
  const current = shown[idx]
  const hint = modality !== 'hsi' ? captureOrderHint(fruitType, speciesIndex) : null
  const companion = modality === 'thermal' && current ? findThermalCompanion(shown, current) : null
  const views = VIEWS_BY_MODALITY[modality]

  const browseFolder = async (relPath) => {
    const res = await api.browseTree(modality, relPath)
    setManualEntries(res.entries)
    setManualPath(relPath)
    setIdx(0)
  }

  if (!info?.configured) {
    return <p className="sub">{modality.toUpperCase()} photo root not configured — set it in Settings.</p>
  }

  return (
    <div>
      {hint && <p className="sub" style={{ marginTop: 0 }}>{hint}</p>}
      {modality === 'hsi' && (
        <p className="sub" style={{ marginTop: 0 }}>
          HSI filenames encode species/index/view (e.g. APPLE_{speciesIndex}_TOP.bil) — files matching this
          fruit are sorted first. Cube files are never rendered, only listed.
        </p>
      )}

      {guesses.length > 1 && (
        <div style={{ display: 'flex', gap: 6, marginBottom: 8, flexWrap: 'wrap' }}>
          {guesses.map((g, i) => (
            <button key={g.relative_path} onClick={() => { setActiveGuess(i); setManualEntries(null); setIdx(0) }}
              style={{ fontWeight: i === activeGuess && manualEntries === null ? 700 : 400 }}>
              {g.relative_path} ({g.matched_by})
            </button>
          ))}
        </div>
      )}
      {guesses.length === 0 && manualEntries === null && (
        <p className="sub">No folder auto-matched this date. Browse manually below.</p>
      )}

      <details style={{ marginBottom: 8 }}>
        <summary className="sub">Browse folders manually</summary>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center', margin: '6px 0' }}>
          <input style={{ flex: 1 }} placeholder="relative folder path, e.g. DAY 2 RGB/Fruit images day 2"
            value={manualPath} onChange={(e) => setManualPath(e.target.value)} />
          <button onClick={() => browseFolder(manualPath)}>Open</button>
        </div>
        {info.root_tree?.length > 0 && (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
            {info.root_tree.map((f) => (
              <button key={f.relative_path} onClick={() => browseFolder(f.relative_path)}>
                {f.relative_path} ({f.file_count})
              </button>
            ))}
          </div>
        )}
      </details>

      {shown.length > 0 ? (
        <>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
            <button onClick={() => setIdx((i) => Math.max(0, i - 1))} disabled={idx === 0}>← Prev</button>
            <span className="sub">{idx + 1} / {shown.length} — {current?.name}</span>
            <button onClick={() => setIdx((i) => Math.min(shown.length - 1, i + 1))} disabled={idx === shown.length - 1}>Next →</button>
          </div>
          {modality === 'thermal' && companion && (
            <p className="sub" style={{ marginTop: 0 }}>
              The FLIR camera saves two files per shot: <strong>IR</strong> (left, the actual heat reading) and{' '}
              <strong>DC</strong> (middle, an ordinary photo from the same moment). Use the <strong>THERMAL</strong>{' '}
              buttons below the pair to save the IR reading — that's the one that counts as this fruit's thermal
              photo. The buttons directly under the DC photo are optional: only use them if you also want that
              ordinary photo counted as one of this fruit's RGB angles.
            </p>
          )}
          {current && (
            <FileThumb modality={modality} entry={current} companion={companion}
              rgbViewsForCompanion={VIEWS_BY_MODALITY.rgb} rgbAssignedFromCompanion={rgbAssigned}
              onAssignCompanion={onAssignCompanion} />
          )}
          {current && (
            <ViewButtons views={views} assigned={assigned} onPick={(view) => onAssign(view, current)}
              label={`Assign this file to fruit's ${modality.toUpperCase()} view:`} />
          )}
        </>
      ) : (
        <p className="sub">No files found in this folder.</p>
      )}

      {Object.values(assigned).some(Boolean) && (
        <div style={{ marginTop: 10 }}>
          <div className="sub">Assigned {modality} file(s):</div>
          <ul style={{ margin: '4px 0', paddingLeft: 18, fontSize: 13 }}>
            {Object.entries(assigned).filter(([, p]) => p).map(([view, p]) => (
              <li key={view}>
                <strong>{view}</strong>: {p}{' '}
                <button onClick={() => onRemove(view)} style={{ fontSize: 11, padding: '1px 6px' }}>remove</button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

export default function EntryScreen() {
  const { sessionDate, fruitId } = useParams()
  const navigate = useNavigate()

  const [fruits, setFruits] = useState([])
  const [fields, setFields] = useState(null)
  const [folders, setFolders] = useState(null)
  const [modality, setModality] = useState('rgb')
  const [assignedPaths, setAssignedPaths] = useState(EMPTY_ASSIGNED())

  const [targetTime, setTargetTime] = useState(`${sessionDate}T09:00`)
  const [sensorResult, setSensorResult] = useState(null)
  const [sensorLoading, setSensorLoading] = useState(false)

  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(false)

  const fruit = useMemo(() => fruits.find((f) => f.fruit_id === fruitId), [fruits, fruitId])

  // Both of these are defined before the "loading" early-return below (not
  // just before their first use) — a `const` declared after an early return
  // never initializes on the render where that return fires, so a closure
  // captured on that render (e.g. the useEffect below, whose promise
  // callback still fires later) would throw "Cannot access before
  // initialization" the moment it tried to call it.
  const applySensorCandidate = (candidate) => {
    setFields((f) => ({
      ...f,
      ...candidate.fields,
      has_iot: 'Y',
      sensor_matched_file: candidate.source_file,
      sensor_matched_timestamp: candidate.timestamp,
      sensor_time_offset_minutes: candidate.delta_minutes,
    }))
  }

  // has_iot is no longer a manual choice — sensor data is effectively always
  // available for this study, so the nearest reading is applied
  // automatically as soon as the fruit loads. It only ever falls back to N
  // in the genuine gap case (no log files at all for that date), never
  // fabricated.
  const runSensorMatch = async (time) => {
    const useTime = time ?? targetTime
    setSensorLoading(true)
    setError(null)
    try {
      const res = await api.sensorMatch(sessionDate, useTime)
      setSensorResult(res)
      if (res.has_match) {
        applySensorCandidate(res.nearby[0])
      } else if (res.no_data_for_date) {
        setFields((f) => ({ ...f, has_iot: 'N' }))
      }
    } catch (e) {
      setError(e.message)
    } finally {
      setSensorLoading(false)
    }
  }

  useEffect(() => {
    // Guards against a slower, older request resolving AFTER a newer one
    // when sessionDate/fruitId change quickly (prev/next paging) — without
    // this, this same component instance can end up showing one fruit/day's
    // real saved fields under a different fruit/day's URL (confirmed this
    // actually happens on the analogous effect in ReviewEntry.jsx).
    let cancelled = false
    setSaved(false)
    setError(null)
    setAssignedPaths(EMPTY_ASSIGNED())
    setSensorResult(null)
    api.listFruits(sessionDate).then((r) => { if (!cancelled) setFruits(r) }).catch((e) => { if (!cancelled) setError(e.message) })
    api.getObservation(sessionDate, fruitId).then((r) => {
      if (cancelled) return
      setFields(r.fields)
      // Only auto-match on first load of a not-yet-recorded observation —
      // never silently overwrite a sensor reading a previous save already
      // fixed in place.
      if (!r.fields.sensor_matched_file) {
        const defaultTime = r.fields.session_time === 'evening' ? `${sessionDate}T17:00` : `${sessionDate}T09:00`
        setTargetTime(defaultTime)
        runSensorMatch(defaultTime)
      }
    }).catch((e) => { if (!cancelled) setError(e.message) })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionDate, fruitId])

  useEffect(() => {
    if (!fruit) return
    api.sessionFolders(sessionDate, fruit.fruit_type).then(setFolders).catch((e) => setError(e.message))
  }, [sessionDate, fruit])

  // Rehydrate already-assigned views from disk (assignedPaths is otherwise
  // just in-memory state, reset to empty on every mount above) — without
  // this, reopening a fruit a previous session already finished would show
  // every TOP/BOTTOM/SIDE button as unassigned again, even though the
  // renamed copies (and the row's rgb_files/thermal_files/hsi_files
  // columns) already exist.
  useEffect(() => {
    if (!fruit || fields?.storage_day == null) return
    api.listAssigned(fruit.fruit_type, fruit.species_index, fields.storage_day)
      .then(setAssignedPaths)
      .catch((e) => setError(e.message))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionDate, fruitId, fruit, fields?.storage_day])

  if (!fields || !fruit) {
    return <div>{error ? <div className="error-banner">{error}</div> : <p className="sub">Loading…</p>}</div>
  }

  const set = (key) => (e) => setFields((f) => ({ ...f, [key]: e.target.value }))
  const setNum = (key) => (e) => setFields((f) => ({ ...f, [key]: e.target.value === '' ? null : Number(e.target.value) }))

  // Copies the source file into a cleanly-named canonical copy (never
  // renames/moves the original — see assign_routes.py) and records the new
  // path under this view's slot. Re-assigning the same view later just
  // overwrites the same deterministic name, so this never accumulates
  // duplicates.
  const assignView = (targetModality) => async (view, sourceEntry, sourceModality = targetModality) => {
    setError(null)
    try {
      const res = await api.assignFile({
        source_modality: sourceModality,
        source_path: sourceEntry.relative_path,
        target_modality: targetModality,
        fruit_type: fruit.fruit_type,
        species_index: fruit.species_index,
        storage_day: fields.storage_day,
        view,
      })
      setAssignedPaths((prev) => ({ ...prev, [targetModality]: { ...prev[targetModality], [view]: res.relative_path } }))
      const hasKey = targetModality === 'rgb' ? 'has_rgb' : targetModality === 'thermal' ? 'has_thermal' : 'has_hsi'
      setFields((f) => ({ ...f, [hasKey]: 'Y' }))
    } catch (e) {
      setError(e.message)
    }
  }

  // Deletes the renamed/copied file for this view (never the original
  // source — the backend refuses anything outside _renamed/) and clears
  // the slot. Safe to undo: re-assigning recreates the same file.
  const removeAssignment = (targetModality) => async (view) => {
    const relativePath = assignedPaths[targetModality][view]
    if (!relativePath) return
    setError(null)
    try {
      await api.unassignFile({ target_modality: targetModality, relative_path: relativePath })
      setAssignedPaths((prev) => ({ ...prev, [targetModality]: { ...prev[targetModality], [view]: null } }))
    } catch (e) {
      setError(e.message)
    }
  }

  // Flattens one modality's assigned views (in fixed TOP/BOTTOM/SIDE order,
  // never alphabetical/insertion order) into the single comma-separated
  // string that modality's Excel column stores — e.g. "_renamed/APPLE1_RGB_
  // DAY5_TOP.jpg, _renamed/APPLE1_RGB_DAY5_SIDE2.jpg". A view with nothing
  // assigned is just left out, never padded with a placeholder.
  const filesColumn = (targetModality) =>
    VIEWS_BY_MODALITY[targetModality]
      .map((view) => assignedPaths[targetModality][view])
      .filter(Boolean)
      .join(', ') || null

  const save = async () => {
    setSaving(true)
    setError(null)
    try {
      const payload = {
        ...fields,
        fruit_id: fruitId,
        session_date: sessionDate,
        rgb_files: filesColumn('rgb'),
        thermal_files: filesColumn('thermal'),
        hsi_files: filesColumn('hsi'),
      }
      await api.saveObservation(sessionDate, fruitId, payload, assignedPaths)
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

  return (
    <div>
      <div className="page-header">
        <h2>{fruitId} — {fruit.fruit_type} · day {fields.storage_day ?? '—'} · {sessionDate}</h2>
        <div style={{ display: 'flex', gap: 8 }}>
          {prevFruit && <button onClick={() => navigate(`/entry/${sessionDate}/${prevFruit.fruit_id}`)}>← {prevFruit.fruit_id}</button>}
          <Link to={`/day/${sessionDate}`}><button>Day view</button></Link>
          {nextFruit && <button onClick={() => navigate(`/entry/${sessionDate}/${nextFruit.fruit_id}`)}>{nextFruit.fruit_id} →</button>}
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}
      {saved && <div className="card" style={{ borderColor: 'var(--ok)' }}>Saved ✓ — {sessionDate}.xlsx updated for {fruitId}.</div>}

      <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', alignItems: 'flex-start' }}>
        <div className="card" style={{ flex: '1 1 420px' }}>
          <h3 style={{ marginTop: 0 }}>Files</h3>
          <div style={{ display: 'flex', gap: 6, marginBottom: 10 }}>
            {MODALITIES.map((m) => (
              <button key={m} onClick={() => setModality(m)} style={{ fontWeight: modality === m ? 700 : 400 }}>
                {m.toUpperCase()}
              </button>
            ))}
          </div>
          <PhotoBrowser modality={modality} folders={folders} fruitType={fruit.fruit_type}
            speciesIndex={fruit.species_index} assigned={assignedPaths[modality]} onAssign={assignView(modality)}
            onRemove={removeAssignment(modality)} rgbAssigned={assignedPaths.rgb}
            onAssignCompanion={(view, companion) => assignView('rgb')(view, companion, 'thermal')} />
        </div>

        <div className="card" style={{ flex: '1 1 420px' }}>
          <h3 style={{ marginTop: 0 }}>Observation</h3>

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
                  {fields.has_iot || '—'} (automatic — see Sensor auto-fill)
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
            <legend>Sensor auto-fill</legend>
            <p className="sub" style={{ marginTop: 0 }}>
              has_iot and the fields below are filled automatically from the nearest logged sensor
              reading to the time below — no capture in this workflow is ever exactly synced, so this
              is always an approximation, never a live measurement (purchased/reference HSI images
              especially have no real capture timestamp at all). If the time isn't right, adjust it and
              re-match; either way, compare the candidates below and pick the plausible one yourself —
              CO2 especially can spike when the chamber was opened, so the nearest-by-time reading isn't
              always the right one.
            </p>
            <div style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 8 }}>
              <input type="datetime-local" value={targetTime} onChange={(e) => setTargetTime(e.target.value)} />
              <button onClick={() => runSensorMatch()} disabled={sensorLoading}>{sensorLoading ? 'Matching…' : 'Re-match at this time'}</button>
            </div>

            {sensorResult?.no_data_for_date && (
              <div className="status-row">
                <Badge kind="warn">No sensor log files for this date — has_iot set to N, sensor fields left blank</Badge>
              </div>
            )}

            {sensorResult?.has_match && (
              <div style={{ overflowX: 'auto' }}>
                <table style={{ marginBottom: 8, fontSize: 12 }}>
                  <thead>
                    <tr>
                      <th>Δ min</th><th>temp_c</th><th>hum_%</th><th>co2</th><th>voc_ppb</th><th>iaq (acc)</th><th>hPa</th><th>lux</th><th>file</th><th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {sensorResult.nearby.map((c) => (
                      <tr key={`${c.source_file}-${c.timestamp}`} style={!c.within_window ? { color: 'var(--danger)' } : undefined}>
                        <td>{c.delta_minutes >= 0 ? '+' : ''}{c.delta_minutes}</td>
                        <td>{c.fields.temperature_c}</td>
                        <td>{c.fields.humidity_pct}</td>
                        <td>{c.fields.co2_ppm}</td>
                        <td>{c.fields.voc_ppb}</td>
                        <td>{c.fields.iaq_index} ({c.fields.iaq_accuracy}){c.fields.iaq_placeholder ? ' ⚠' : ''}</td>
                        <td>{c.fields.pressure_hpa}</td>
                        <td>{c.fields.light_lux}</td>
                        <td title={c.timestamp}>{c.source_file}</td>
                        <td>
                          <button style={{ fontSize: 11, padding: '2px 6px' }}
                            disabled={fields.sensor_matched_file === c.source_file && fields.sensor_matched_timestamp === c.timestamp}
                            onClick={() => applySensorCandidate(c)}>
                            {fields.sensor_matched_file === c.source_file && fields.sensor_matched_timestamp === c.timestamp ? 'in use ✓' : 'use'}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {sensorResult.nearby.some((c) => c.fields.sensor_source_temp_humidity === 'bme680') && (
                  <Badge kind="warn">Some rows: SCD40 unavailable, used BME680 T/H instead</Badge>
                )}
              </div>
            )}

            {fields.temperature_c != null && (
              <p className="sub">Currently applied: {fields.temperature_c}°C / {fields.humidity_pct}% ({fields.sensor_source_temp_humidity}), offset {fields.sensor_time_offset_minutes} min from {fields.sensor_matched_file}</p>
            )}
          </fieldset>

          <button className="primary" onClick={save} disabled={saving}>{saving ? 'Saving…' : `Save ${fruitId} — ${sessionDate}`}</button>
        </div>
      </div>
    </div>
  )
}
