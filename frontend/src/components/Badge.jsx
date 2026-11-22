export default function Badge({ kind = 'neutral', children }) {
  return <span className={`badge ${kind}`}>{children}</span>
}
