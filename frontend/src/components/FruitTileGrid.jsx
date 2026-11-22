import { Link } from 'react-router-dom'
import Badge from './Badge.jsx'

function YnBadge({ label, value }) {
  const kind = value === 'Y' ? 'ok' : value === 'N' ? 'neutral' : 'warn'
  const text = value === 'Y' ? 'yes' : value === 'N' ? 'no' : '—'
  return <Badge kind={kind}>{label}: {text}</Badge>
}

// One tile per fruit for a given day — shared by DaySession (capture) and
// EditorDay (review); only where a tile links to differs between the two.
export default function FruitTileGrid({ fruits, linkTo }) {
  return (
    <div className="grid">
      {fruits.map((f) => (
        <Link key={f.fruit_id} to={linkTo(f.fruit_id)} className={`tile ${f.recorded ? 'captured' : 'pending'}`}>
          <div className="pos">{f.fruit_id}</div>
          <div className="sub" style={{ fontSize: 12 }}>{f.fruit_type} · day {f.storage_day ?? '—'}</div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, justifyContent: 'center' }}>
            <YnBadge label="RGB" value={f.has_rgb} />
            <YnBadge label="TH" value={f.has_thermal} />
            <YnBadge label="HSI" value={f.has_hsi} />
          </div>
          {f.spoilage_level && <Badge kind="neutral">{f.spoilage_level}</Badge>}
        </Link>
      ))}
    </div>
  )
}
