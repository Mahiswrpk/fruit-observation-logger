import { api } from '../api/client.js'

// Generic button-group replacement for a <select> — every enum field in
// the observation form (has_rgb/has_thermal/has_hsi, session_time,
// spoilage_level, freshness_grade) is a small fixed option set, and a row
// of tappable buttons is faster than a dropdown, especially on a phone.
// Shared between EntryScreen (capture) and ReviewEntry (the Editor).
export function ButtonGroup({ options, value, onChange, labels }) {
  return (
    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
      {options.map((o) => (
        <button key={o || '_blank'} className={(value || '') === o ? 'primary' : undefined} onClick={() => onChange(o)}>
          {labels?.[o] ?? (o || '—')}
        </button>
      ))}
    </div>
  )
}

// Ripeness stages read as full descriptive labels, so they stack vertically
// (a wrapped row of long buttons is harder to scan/tap than a column).
export function StageButtons({ options, value, onChange }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <button className={!value ? 'primary' : undefined} style={{ textAlign: 'left' }} onClick={() => onChange('')}>
        — (not recorded)
      </button>
      {options.map((o) => (
        <button key={o.value} className={value === o.value ? 'primary' : undefined}
          style={{ textAlign: 'left' }} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  )
}

// Renders one browsed/assigned file — image, video, or (for HSI cubes)
// just its name, since .bil/.hdr are never rendered anywhere in this app.
export function SingleThumb({ modality, entry, height = 360 }) {
  if (entry.kind === 'image' || entry.kind === 'heic') {
    return <img src={api.previewUrl(modality, entry.relative_path)} alt={entry.name}
      style={{ width: '100%', maxHeight: height, objectFit: 'contain', background: 'var(--bg)', borderRadius: 6 }} />
  }
  if (entry.kind === 'video') {
    return <video src={api.previewUrl(modality, entry.relative_path)} controls
      style={{ width: '100%', maxHeight: height, background: '#000', borderRadius: 6 }} />
  }
  return (
    <div className="empty" style={{ aspectRatio: '4/3' }}>
      HSI cube — not rendered<br />{entry.name}
    </div>
  )
}
