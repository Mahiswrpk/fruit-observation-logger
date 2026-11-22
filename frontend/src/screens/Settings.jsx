import { useEffect, useState } from 'react'
import { api } from '../api/client.js'

const ROOT_FIELDS = [
  { key: 'rgb_photo_root', label: 'RGB photo root', hint: 'e.g. .../ORIGINAL DATASET/RGB IMAGES' },
  { key: 'thermal_photo_root', label: 'Thermal photo root', hint: 'e.g. .../ORIGINAL DATASET/THERMAL IMAGES' },
  { key: 'hsi_photo_root', label: 'Hyperspectral (HSI) root', hint: 'e.g. .../ORIGINAL DATASET/HSI IMAGES (species subfolders inside)' },
  { key: 'sensor_log_root', label: 'Sensor log folder', hint: 'e.g. .../ALL SENSOR DATA/Sensor files' },
  { key: 'excel_root', label: 'Per-day Excel folder', hint: 'e.g. .../EXCEL FILES/physical readings — this tool writes directly into files here' },
  { key: 'fruit_metadata_path', label: 'fruit_metadata_reference.xlsx path', hint: 'the single reference file, not a folder' },
]

function ProbeResult({ result }) {
  if (!result) return null
  if (!result.exists) return <span className="badge danger">not found</span>
  if (!result.is_dir) return <span className="badge ok">file found</span>
  return <span className="badge ok">{result.file_count} item{result.file_count === 1 ? '' : 's'} found</span>
}

export default function Settings() {
  const [config, setConfig] = useState(null)
  const [probes, setProbes] = useState({})
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)
  const [message, setMessage] = useState(null)

  const refresh = () => {
    api.getConfig().then(setConfig).catch((e) => setError(e.message))
  }
  useEffect(() => { refresh() }, [])

  useEffect(() => {
    if (!config) return
    const timers = ROOT_FIELDS.map(({ key }) => {
      const value = config[key]
      if (!value) {
        setProbes((p) => ({ ...p, [key]: null }))
        return null
      }
      return setTimeout(() => {
        api.probePath(value).then((r) => setProbes((p) => ({ ...p, [key]: r }))).catch(() => {})
      }, 400)
    })
    return () => timers.forEach((t) => t && clearTimeout(t))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [config && JSON.stringify(ROOT_FIELDS.map(({ key }) => config[key]))])

  const update = (key) => (e) => setConfig((c) => ({ ...c, [key]: e.target.value }))

  const save = async () => {
    setSaving(true)
    setError(null)
    setMessage(null)
    try {
      const saved = await api.updateConfig(config)
      setConfig(saved)
      setMessage('Settings saved.')
    } catch (e) {
      setError(e.message)
    } finally {
      setSaving(false)
    }
  }

  if (!config) return <p className="sub">Loading…</p>

  return (
    <div>
      <div className="page-header"><h2>Settings</h2></div>
      {error && <div className="error-banner">{error}</div>}
      {message && <div className="card">{message}</div>}

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Data folders</h3>
        <p className="sub">
          Nothing is hardcoded — every folder below is independently configurable, and this tool
          won't read or write anything until you point it here. Paths never leave this machine.
        </p>
        <div className="form-grid">
          {ROOT_FIELDS.map(({ key, label, hint }) => (
            <div className="field full" key={key}>
              <label>{label}</label>
              <input value={config[key] || ''} onChange={update(key)} placeholder={hint} />
              <div style={{ marginTop: 4 }}><ProbeResult result={probes[key]} /></div>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Study parameters</h3>
        <div className="form-grid">
          <div className="field">
            <label>Study start date (day 1)</label>
            <input type="date" value={config.study_start_date || ''} onChange={update('study_start_date')} />
          </div>
          <div className="field">
            <label>Sensor match window (minutes)</label>
            <input type="number" value={config.sensor_match_window_minutes}
              onChange={(e) => setConfig((c) => ({ ...c, sensor_match_window_minutes: Number(e.target.value) }))} />
          </div>
          <div className="field">
            <label>Low disk warning (GB)</label>
            <input type="number" value={config.disk_free_space_warning_gb}
              onChange={(e) => setConfig((c) => ({ ...c, disk_free_space_warning_gb: Number(e.target.value) }))} />
          </div>
        </div>
      </div>

      <button className="primary" onClick={save} disabled={saving}>{saving ? 'Saving…' : 'Save settings'}</button>
    </div>
  )
}
