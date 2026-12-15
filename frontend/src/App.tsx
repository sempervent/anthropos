import { useEffect, useMemo, useState } from 'react'
import { fetchScenarios } from './api'
import { ExperimentPanel } from './components/ExperimentPanel'
import { GenealogiaPanel } from './components/GenealogiaPanel'
import { HistoriaPanel } from './components/HistoriaPanel'
import { Inspector } from './components/Inspector'
import { PlaybackBar } from './components/PlaybackBar'
import { PerspectiveNav } from './components/PerspectiveNav'
import { SocietasPanel } from './components/SocietasPanel'
import { VitaObservatory } from './components/VitaObservatory'
import { WorldCanvas } from './components/WorldCanvas'
import { ObservatoryProvider, useObservatory } from './observatory/ObservatoryContext'
import { experimentStatus } from './observatory/experimentStatus'
import type { Scenario } from './types'
import './App.css'

export default function App() {
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [bootError, setBootError] = useState<string | null>(null)

  useEffect(() => {
    fetchScenarios()
      .then(setScenarios)
      .catch((e) => setBootError(String(e)))
  }, [])

  return (
    <ObservatoryProvider>
      <ObservatoryShell scenarios={scenarios} bootError={bootError} />
    </ObservatoryProvider>
  )
}

function ObservatoryShell({
  scenarios,
  bootError,
}: {
  scenarios: Scenario[]
  bootError: string | null
}) {
  const {
    result,
    loading,
    currentSnapshot,
    selectedId,
    setSelectedId,
    layers,
    toggleLayer,
    followSelection,
    setFollowSelection,
    playbackTick,
    agentPresence,
    agentIndex,
    perspective,
    replayable,
    error,
  } = useObservatory()

  const status = experimentStatus(loading, result, error)

  const birthHighlights = useMemo(() => {
    if (!result) return []
    return (result.deterministic.events ?? [])
      .filter((e) => e.type === 'birth' && e.tick <= playbackTick && e.x !== null && e.y !== null)
      .slice(-40)
      .map((e) => ({ x: e.x as number, y: e.y as number }))
  }, [result, playbackTick])

  const trails = useMemo(() => {
    if (selectedId === null) return []
    const entry = agentIndex.get(selectedId)
    if (!entry) return []
    return entry.appearances.filter((a) => a.tick <= playbackTick).map((a) => ({
      x: a.agent.x,
      y: a.agent.y,
      tick: a.tick,
    }))
  }, [selectedId, agentIndex, playbackTick])

  const events = result?.deterministic.events ?? []

  return (
    <div className="app">
      <header>
        <div>
          <h1>ANTHROPOS</h1>
          <p className="tagline">OBSERVATIO — field observatory for modeled societies</p>
        </div>
        <div className="status">
          <div>{status.headline}</div>
          {status.detail && <div className="status-detail">{status.detail}</div>}
        </div>
      </header>

      <PerspectiveNav />

      <div className="layout">
        <ExperimentPanel scenarios={scenarios} />
        {bootError && <p className="error">{bootError}</p>}

        <main>
          {perspective === 'mundus' && (
            <>
              <div className="viewport-header">
                <label className="checkbox follow">
                  <input
                    type="checkbox"
                    checked={followSelection}
                    onChange={(e) => setFollowSelection(e.target.checked)}
                  />
                  Follow selected individual
                </label>
                <WorldLayerPicker layers={layers} toggleLayer={toggleLayer} />
                <PlaybackBar />
              </div>
              {replayable ? (
                <WorldCanvas
                  snapshot={currentSnapshot}
                  selectedId={selectedId}
                  onSelect={setSelectedId}
                  layers={layers}
                  highlightBirthCoords={birthHighlights}
                  movementTrail={trails}
                  followSelection={followSelection}
                />
              ) : (
                <p className="warn panel">Import contains metrics only — use MUNDUS after a replayable run.</p>
              )}
              <p className="muted footnote">
                Layers use recorded snapshots only; trails follow sampled positions, not interpolated
                paths.
              </p>
            </>
          )}
          {perspective === 'vita' && <VitaObservatory />}
          {perspective === 'genealogia' && <GenealogiaPanel />}
          {perspective === 'societas' && <SocietasPanel />}
          {perspective === 'historia' && <HistoriaPanel />}
        </main>

        <section className="analytics panel">
          <Inspector
            presence={agentPresence}
            events={events}
            playbackTick={playbackTick}
          />
        </section>
      </div>
    </div>
  )
}

const LAYER_DEFS = [
  { id: 'terrain', label: 'Terrain' },
  { id: 'food', label: 'Food' },
  { id: 'fuel', label: 'Fuel' },
  { id: 'density', label: 'Density' },
  { id: 'lineage', label: 'Lineage' },
  { id: 'skill', label: 'Skill' },
  { id: 'reproduction', label: 'Reproduction' },
] as const

function WorldLayerPicker({
  layers,
  toggleLayer,
}: {
  layers: Set<string>
  toggleLayer: (l: import('./observatory/ObservatoryContext').WorldLayer) => void
}) {
  return (
    <div className="layers" role="group" aria-label="World layers">
      {LAYER_DEFS.map((l) => (
        <button
          key={l.id}
          type="button"
          className={layers.has(l.id) ? 'active' : ''}
          onClick={() => toggleLayer(l.id)}
        >
          {l.label}
        </button>
      ))}
    </div>
  )
}