import { LABELS, pct } from '../format.js'

export default function Probabilities({ probabilities, top }) {
  const rows = Object.entries(probabilities).sort((a, b) => b[1] - a[1])
  return (
    <ul className="probs">
      {rows.map(([cls, p]) => (
        <li key={cls} className={cls === top ? 'is-top' : undefined}>
          <span className="probs-name">{LABELS[cls] || cls}</span>
          <span className="probs-bar" aria-hidden="true">
            <span style={{ width: `${Math.max(p * 100, 0.5)}%` }} />
          </span>
          <span className="probs-val">{pct(p)}</span>
        </li>
      ))}
    </ul>
  )
}
