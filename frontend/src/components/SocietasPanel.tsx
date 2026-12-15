import { useMemo } from 'react'
import { agentForCanvas } from '../observatory/agentAtTick'
import { useObservatory } from '../observatory/ObservatoryContext'

export function SocietasPanel() {
  const { agentPresence, playbackTick, setSelectedId, result } = useObservatory()
  const agent = agentForCanvas(agentPresence)
  const events = result?.deterministic.events ?? []

  const social = useMemo(() => {
    if (!agent) return null
    const rels = agent.relationships ?? []
    const fromRels = rels.map((r) => ({
      kind: 'relationship' as const,
      otherId: r.other_id,
      label: `trust ${r.trust.toFixed(2)}`,
    }))
    const recent = events
      .filter(
        (e) =>
          e.tick <= playbackTick &&
          e.tick >= playbackTick - 40 &&
          e.agent_ids.includes(agent.id) &&
          ['exchange', 'share', 'knowledge_transmitted', 'coop_gather'].some((t) =>
            e.type.includes(t),
          ),
      )
      .slice(-20)
    return { fromRels, recent }
  }, [agent, events, playbackTick])

  const edges = social

  if (!agent) {
    return (
      <div className="panel">
        <h2>SOCIETAS</h2>
        <p className="muted">Select a living or deceased individual at the current tick.</p>
      </div>
    )
  }

  return (
    <div className="panel societas">
      <h2>SOCIETAS</h2>
      <p className="muted">Graph edges are social records, not map positions (window ≤40 ticks).</p>
      <h3>Recorded relationships</h3>
      <ul className="event-list">
        {!edges || edges.fromRels.length === 0 && <li>No relationship rows in this snapshot.</li>}
        {edges?.fromRels.map((e) => (
          <li key={e.otherId}>
            <button type="button" className="linkish" onClick={() => setSelectedId(e.otherId)}>
              → #{e.otherId}
            </button>{' '}
            {e.label}
          </li>
        ))}
      </ul>
      <h3>Recent interactions</h3>
      <ul className="event-list">
        {!edges || edges.recent.length === 0 && <li>No interaction events in window.</li>}
        {edges?.recent.map((ev) => (
          <li key={ev.seq}>
            t{ev.tick} {ev.type} agents {ev.agent_ids.join(',')}
          </li>
        ))}
      </ul>
    </div>
  )
}