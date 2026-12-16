import { useMemo, useState } from 'react'
import {
  buildBoundedLineageGraph,
  buildLineageIndexes,
  founderDescendantStats,
  type LineageIndexes,
} from '../observatory/lineageIndex'
import { buildIndividualTimeline } from '../observatory/individualTimeline'
import { useObservatory } from '../observatory/ObservatoryContext'
import { LineageGraph } from './LineageGraph'

type LineageMode = 'historical' | 'full'

export function GenealogiaPanel() {
  const { selectedId, playbackTick, setSelectedId, result, setFrame } = useObservatory()
  const [mode, setMode] = useState<LineageMode>('historical')
  const [ancestorDepth, setAncestorDepth] = useState(2)
  const [descendantDepth, setDescendantDepth] = useState(2)

  const indexes = useMemo(() => buildLineageIndexes(result), [result])
  const timeline = useMemo(
    () => buildIndividualTimeline(result, selectedId),
    [result, selectedId],
  )

  const graph = useMemo(() => {
    if (!indexes || selectedId === null) return null
    return buildBoundedLineageGraph(
      indexes,
      selectedId,
      playbackTick,
      mode,
      ancestorDepth,
      descendantDepth,
      48,
    )
  }, [indexes, selectedId, playbackTick, mode, ancestorDepth, descendantDepth])

  const inheritance = useMemo(() => {
    if (!indexes || selectedId === null) return null
    const rec = indexes.byId.get(selectedId)
    if (!rec) return null
    const parents = rec.parent_ids.filter((p): p is number => p !== null)
    return parents.map((pid) => {
      const parent = indexes.byId.get(pid)
      return { parentId: pid, parent, focal: rec }
    })
  }, [indexes, selectedId])

  if (!indexes) {
    return (
      <div className="panel genealogia">
        <h2>GENEALOGIA</h2>
        <p className="muted">Life-history registry not available in this export.</p>
      </div>
    )
  }

  if (!indexes.complete) {
    return (
      <div className="panel genealogia">
        <h2>GENEALOGIA</h2>
        <p className="warn">Life-history registry may be incomplete.</p>
      </div>
    )
  }

  if (selectedId === null) {
    return (
      <div className="panel genealogia">
        <h2>GENEALOGIA</h2>
        <p className="muted">Select an individual on MUNDUS to explore ancestry and descendants.</p>
        <FounderTable indexes={indexes} playbackTick={playbackTick} mode={mode} />
      </div>
    )
  }

  return (
    <div className="panel genealogia">
      <h2>GENEALOGIA</h2>
      <div className="genealogia-controls">
        <label>
          Mode
          <select value={mode} onChange={(e) => setMode(e.target.value as LineageMode)}>
            <option value="historical">Historical (≤ tick {playbackTick})</option>
            <option value="full">Full recorded history</option>
          </select>
        </label>
        <label>
          Ancestor depth
          <input
            type="number"
            min={1}
            max={6}
            value={ancestorDepth}
            onChange={(e) => setAncestorDepth(Number(e.target.value))}
          />
        </label>
        <label>
          Descendant depth
          <input
            type="number"
            min={1}
            max={6}
            value={descendantDepth}
            onChange={(e) => setDescendantDepth(Number(e.target.value))}
          />
        </label>
      </div>
      {mode === 'full' && (
        <p className="muted footnote">
          Full-history mode shows recorded descendants born after the playback tick; they are labeled
          &quot;future&quot; and do not expose future physiological state.
        </p>
      )}
      {graph && (
        <LineageGraph
          nodes={graph.nodes}
          edges={graph.edges}
          selectedId={selectedId}
          onSelect={setSelectedId}
          truncated={graph.truncated}
        />
      )}
      {inheritance && inheritance.length > 0 && (
        <section className="inheritance-compare">
          <h3>Inheritance comparison</h3>
          {inheritance.map(({ parentId, parent, focal }) => (
            <div key={parentId} className="inheritance-row">
              <p>
                <strong>Parent #{parentId}</strong> → focal #{focal.id}
              </p>
              {parent ? (
                <ul>
                  <li>
                    Dispositions: inherited baseline from catalog — compare in Individual inspector.
                  </li>
                  <li>
                    Parent offspring count: {parent.offspring_count}; focal: {focal.offspring_count}
                  </li>
                  <li>
                    Parent death: {parent.death_tick ?? 'living at run end'}; focal:{' '}
                    {focal.death_tick ?? 'living at run end'}
                  </li>
                </ul>
              ) : (
                <p className="muted">Parent identity incomplete in registry.</p>
              )}
            </div>
          ))}
        </section>
      )}
      <section className="life-timeline">
        <h3>Life history</h3>
        <ul className="event-list">
          {timeline.length === 0 && <li>No recorded events for this individual.</li>}
          {timeline.map((item) => (
            <li key={`${item.tick}-${item.label}`}>
              t{item.tick} {item.exact ? '' : '(approx.) '} {item.label}
              {item.frame !== null && (
                <button
                  type="button"
                  className="linkish"
                  onClick={() => setFrame(item.frame!)}
                >
                  → frame
                </button>
              )}
            </li>
          ))}
        </ul>
      </section>
      <FounderTable indexes={indexes} playbackTick={playbackTick} mode={mode} />
    </div>
  )
}

function FounderTable({
  indexes,
  playbackTick,
  mode,
}: {
  indexes: LineageIndexes
  playbackTick: number
  mode: LineageMode
}) {
  const historical = mode === 'historical'
  const rows = indexes.founders.map((fid) => {
    const stats = founderDescendantStats(indexes, fid, playbackTick, historical)
    const rec = indexes.byId.get(fid)
    return { fid, rec, stats }
  })
  return (
    <section className="founder-analysis">
      <h3>Founder lineages</h3>
      <p className="muted footnote">
        Descendant counts are unique per founder; overlap across founders is expected and not a
        population partition.
      </p>
      <table className="data-table">
        <thead>
          <tr>
            <th>Founder</th>
            <th>Recorded descendants</th>
            <th>Living @ tick</th>
            <th>Max gen</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ fid, stats, rec }) => (
            <tr key={fid}>
              <td>
                #{fid} {rec?.death_tick !== null ? '(extinct lineage possible)' : ''}
              </td>
              <td>{stats.uniqueDescendants}</td>
              <td>{stats.livingDescendants}</td>
              <td>{stats.maxGeneration}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}