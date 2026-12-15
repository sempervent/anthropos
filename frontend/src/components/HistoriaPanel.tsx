import { useMemo, useState } from 'react'
import { frameForTick } from '../observatory/playback'
import { useObservatory } from '../observatory/ObservatoryContext'

type HistoryEntry = {
  tick: number
  text: string
  importance?: number
  tags?: string[]
  snapshot_frame?: number | null
  observation_tick?: number | null
  tick_observation_delta?: number
  source_event_seq?: number | null
}

export function HistoriaPanel() {
  const { result, playbackTick, setFrame } = useObservatory()
  const [minImportance, setMinImportance] = useState(1)
  const raw = (result?.deterministic as { natural_history?: HistoryEntry[] } | undefined)
    ?.natural_history

  const entries = useMemo(() => {
    if (!raw) return []
    return raw.filter((e) => e.tick <= playbackTick && (e.importance ?? 1) >= minImportance)
  }, [raw, playbackTick, minImportance])

  return (
    <div className="panel historia">
      <h2>HISTORIA</h2>
      <label>
        Minimum importance
        <input
          type="range"
          min={1}
          max={5}
          value={minImportance}
          onChange={(e) => setMinImportance(Number(e.target.value))}
        />
      </label>
      <ul className="event-list">
        {entries.length === 0 && <li className="muted">No chronicle entries ≤ tick {playbackTick}.</li>}
        {entries
          .slice()
          .reverse()
          .slice(0, 40)
          .map((row, i) => (
            <li key={`${row.tick}-${i}`}>
              <button
                type="button"
                className="linkish"
                disabled={row.snapshot_frame == null}
                onClick={() => {
                  if (row.snapshot_frame != null) setFrame(row.snapshot_frame)
                  else if (result) {
                    const fr = frameForTick(result, row.tick)
                    if (fr !== null) setFrame(fr)
                  }
                }}
              >
                Seek
              </button>{' '}
              {row.text}
              {row.observation_tick != null && row.observation_tick !== row.tick && (
                <span className="muted">
                  {' '}
                  (observed t{row.observation_tick}, Δ{row.tick_observation_delta})
                </span>
              )}
              {row.source_event_seq != null && (
                <span className="muted"> seq {row.source_event_seq}</span>
              )}
            </li>
          ))}
      </ul>
      <button
        type="button"
        className="secondary"
        onClick={() => {
          const md = entries.map((e) => `- ${e.text}`).join('\n')
          void navigator.clipboard.writeText(md)
        }}
      >
        Copy Markdown excerpt
      </button>
    </div>
  )
}