type Series = { label: string; color: string; values: (number | null)[] }

type Props = {
  title: string
  ticks: number[]
  series: Series[]
  height?: number
  highlightTick?: number
}

export function SeriesChart({ title, ticks, series, height = 120, highlightTick }: Props) {
  const width = 360
  const all = series.flatMap((s) => s.values.filter((v): v is number => v !== null))
  const maxY = Math.max(1, ...all)
  const minY = 0
  const len = ticks.length || 1

  const pathFor = (values: (number | null)[]) => {
    const pts: string[] = []
    values.forEach((v, i) => {
      if (v === null) return
      const x = (i / Math.max(len - 1, 1)) * (width - 20) + 10
      const y = height - 14 - ((v - minY) / (maxY - minY)) * (height - 28)
      pts.push(`${pts.length ? 'L' : 'M'}${x},${y}`)
    })
    return pts.join(' ')
  }

  return (
    <div className="chart-card">
      <div className="chart-title">{title}</div>
      <svg width={width} height={height} role="img">
        {highlightTick !== undefined && ticks.length > 1 && (
          <line
            x1={
              (ticks.findIndex((t) => t >= highlightTick) / Math.max(len - 1, 1)) * (width - 20) +
              10
            }
            x2={
              (ticks.findIndex((t) => t >= highlightTick) / Math.max(len - 1, 1)) * (width - 20) +
              10
            }
            y1={8}
            y2={height - 8}
            stroke="#c9a067"
            strokeDasharray="3 3"
          />
        )}
        {series.map((s) => (
          <path key={s.label} d={pathFor(s.values)} fill="none" stroke={s.color} strokeWidth={1.5} />
        ))}
      </svg>
      <div className="chart-legend">
        {series.map((s) => (
          <span key={s.label}>
            <i style={{ background: s.color }} /> {s.label}
          </span>
        ))}
      </div>
    </div>
  )
}