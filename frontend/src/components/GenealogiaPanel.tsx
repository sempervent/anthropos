import { useMemo } from 'react'
import { useObservatory } from '../observatory/ObservatoryContext'

export function GenealogiaPanel() {
  const { selectedId, playbackTick, agentIndex, setSelectedId } = useObservatory()

  const graph = useMemo(() => {
    if (selectedId === null) return null
    const entry = agentIndex.get(selectedId)
    if (!entry) return null
    const last =
      [...entry.appearances].reverse().find((a) => a.tick <= playbackTick) ??
      entry.appearances[entry.appearances.length - 1]
    if (!last) return null
    const focal = last.agent
    const parentIds = focal.parent_ids.filter((p): p is number => p !== null)
    const offspring = new Map<number, { id: number; birthTick: number }>()
    for (const [id, e] of agentIndex) {
      const snap =
        [...e.appearances].reverse().find((a) => a.tick <= playbackTick) ?? e.appearances.at(-1)
      if (!snap) continue
      const parents = snap.agent.parent_ids
      if (parents.includes(focal.id) && snap.agent.birth_tick <= playbackTick) {
        offspring.set(id, { id, birthTick: snap.agent.birth_tick })
      }
    }
    return { focal, parentIds, offspring: [...offspring.values()] }
  }, [selectedId, playbackTick, agentIndex])

  if (selectedId === null) {
    return (
      <div className="panel">
        <h2>GENEALOGIA</h2>
        <p className="muted">Select an individual to explore ancestry (historical mode ≤ playback tick).</p>
      </div>
    )
  }

  if (!graph) {
    return (
      <div className="panel">
        <h2>GENEALOGIA</h2>
        <p className="muted">Lineage telemetry unavailable for this individual.</p>
      </div>
    )
  }

  const { focal, parentIds, offspring } = graph

  return (
    <div className="panel genealogia">
      <h2>GENEALOGIA</h2>
      <p className="muted">
        Historical view through tick {playbackTick}. Later offspring hidden unless born ≤ tick.
      </p>
      <div className="lineage-graph">
        <div className="lineage-row">
          {parentIds.length === 0 && <span className="muted">No recorded parents</span>}
          {parentIds.map((pid) => (
            <button key={pid} type="button" className="lineage-node" onClick={() => setSelectedId(pid)}>
              Parent #{pid}
            </button>
          ))}
        </div>
        <div className="lineage-row focal">
          <button type="button" className="lineage-node active" onClick={() => setSelectedId(focal.id)}>
            #{focal.id} · gen {focal.generation} · b{focal.birth_tick}
            {!focal.alive && focal.death_tick !== null ? ` · d${focal.death_tick}` : ''}
          </button>
        </div>
        <div className="lineage-row">
          {offspring.length === 0 && (
            <span className="muted">No offspring born on or before tick {playbackTick}</span>
          )}
          {offspring.map((c) => (
            <button
              key={c.id}
              type="button"
              className="lineage-node"
              onClick={() => setSelectedId(c.id)}
            >
              Offspring #{c.id} (b{c.birthTick})
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}