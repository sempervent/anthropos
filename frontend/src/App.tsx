import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { fetchScenarios, runExperiment, type RunParams } from './api'
import { Inspector } from './components/Inspector'
import { SeriesChart } from './components/SeriesChart'
import { WorldCanvas } from './components/WorldCanvas'
import type { AgentSnap, ExperimentResult, Scenario, Snapshot } from './types'
import './App.css'

const defaultParams: RunParams = {
  scenario: 'baseline',
  seed: 42,
  ticks: 120,
  worldWidth: 48,
  worldHeight: 36,
  initialPopulation: 60,
  resourceAbundance: 1.15,
  resourceRegen: 1.0,
  cooperationMean: 0.35,
  sharingEnabled: true,
  exchangeEnabled: true,
}

export default function App() {
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [params, setParams] = useState<RunParams>(defaultParams)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<ExperimentResult | null>(null)
  const [frame, setFrame] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(1)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [layer, setLayer] = useState<
    'terrain' | 'food' | 'fuel' | 'density' | 'reproduction' | 'lineage'
  >('terrain')
  const [followSelection, setFollowSelection] = useState(false)

  useEffect(() => {
    fetchScenarios().then(setScenarios).catch((e) => setError(String(e)))
  }, [])

  const snapshots = result?.deterministic.snapshots ?? []
  const metrics = result?.deterministic.metrics.points ?? []
  const events = result?.deterministic.events ?? []

  const currentSnapshot: Snapshot | null = snapshots[frame] ?? result?.deterministic.final_state ?? null
  const playbackTick = currentSnapshot?.tick ?? 0
  const snapshotInterval = useMemo(() => {
    const cfg = result?.deterministic.config as { run?: { snapshot_interval?: number } }
    return cfg?.run?.snapshot_interval ?? 1
  }, [result])

  const selectedAgent: AgentSnap | null = useMemo(() => {
    if (!result || selectedId === null) return null
    const snap = currentSnapshot
    if (snap) {
      const live = snap.agents.find((a) => a.id === selectedId && a.alive)
      if (live) return live
    }
    const allSnaps = result.deterministic.snapshots ?? []
    const last = [...allSnaps]
      .reverse()
      .flatMap((s) => s.agents)
      .find((a) => a.id === selectedId)
    return last ?? null
  }, [result, currentSnapshot, selectedId])

  const birthHighlights = useMemo(() => {
    if (!result) return []
    const evs = result.deterministic.events ?? []
    return evs
      .filter((e) => e.type === 'birth' && e.tick <= playbackTick && e.x !== null && e.y !== null)
      .slice(-40)
      .map((e) => ({ x: e.x as number, y: e.y as number }))
  }, [result, playbackTick])

  const demographics = useMemo(() => {
    if (!result?.deterministic.metrics) return undefined
    const m = result.deterministic.metrics as { demographics?: Record<string, unknown> }
    return m.demographics
  }, [result])

  const naturalHistory = useMemo(() => {
    const det = result?.deterministic as
      | { natural_history?: { text: string; tick: number }[] }
      | undefined
    return det?.natural_history ?? []
  }, [result])

  const ticks = metrics.map((m) => m.tick)

  useEffect(() => {
    if (!playing || snapshots.length === 0) return
    const id = window.setInterval(() => {
      setFrame((f) => (f + 1 >= snapshots.length ? 0 : f + 1))
    }, 400 / speed)
    return () => window.clearInterval(id)
  }, [playing, snapshots.length, speed])

  const onRun = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await runExperiment(params)
      setResult(res)
      setFrame(0)
      setPlaying(false)
      setSelectedId(res.deterministic.final_state.agents.find((a) => a.alive)?.id ?? null)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setLoading(false)
    }
  }, [params])

  return (
    <div className="app">
      <header>
        <div>
          <h1>ANTHROPOS</h1>
          <p className="tagline">Experimental observatory — modeled mechanisms, emergent readings</p>
        </div>
        <div className="status">
          {loading ? 'Running experiment…' : result ? `Termination: ${result.deterministic.termination}` : 'Idle'}
        </div>
      </header>

      <div className="layout">
        <aside className="panel controls">
          <h2>Experiment</h2>
          <label>
            Scenario
            <select
              value={params.scenario}
              onChange={(e) => setParams({ ...params, scenario: e.target.value })}
            >
              {scenarios.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Seed
            <input
              type="number"
              value={params.seed}
              onChange={(e) => setParams({ ...params, seed: Number(e.target.value) })}
            />
          </label>
          <label>
            Ticks
            <input
              type="number"
              value={params.ticks}
              onChange={(e) => setParams({ ...params, ticks: Number(e.target.value) })}
            />
          </label>
          <label>
            World (W×H)
            <NeedsChange params={params} setParams={setParams} />
          </label>
          <label>
            Population
            <input
              type="number"
              value={params.initialPopulation}
              onChange={(e) => setParams({ ...params, initialPopulation: Number(e.target.value) })}
            />
          </label>
          <label>
            Resource abundance
            <input
              type="range"
              min={0.3}
              max={2}
              step={0.05}
              value={params.resourceAbundance}
              onChange={(e) => setParams({ ...params, resourceAbundance: Number(e.target.value) })}
            />
          </label>
          <label>
            Regeneration
            <input
              type="range"
              min={0.2}
              max={2}
              step={0.05}
              value={params.resourceRegen}
              onChange={(e) => setParams({ ...params, resourceRegen: Number(e.target.value) })}
            />
          </label>
          <label>
            Initial cooperation
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={params.cooperationMean}
              onChange={(e) => setParams({ ...params, cooperationMean: Number(e.target.value) })}
            />
          </label>
          <label className="checkbox">
            <input
              type="checkbox"
              checked={params.sharingEnabled}
              onChange={(e) => setParams({ ...params, sharingEnabled: e.target.checked })}
            />
            Sharing enabled
          </label>
          <label className="checkbox">
            <input
              type="checkbox"
              checked={params.exchangeEnabled}
              onChange={(e) => setParams({ ...params, exchangeEnabled: e.target.checked })}
            />
            Exchange enabled
          </label>
          <button type="button" className="primary" onClick={onRun} disabled={loading}>
            Run experiment
          </button>
          {error && <p className="error">{error}</p>}
        </aside>

        <main>
          <Space className="viewport-header">
            <label className="checkbox follow">
              <input
                type="checkbox"
                checked={followSelection}
                onChange={(e) => setFollowSelection(e.target.checked)}
              />
              Follow selected individual
            </label>
            <div className="layers">
              {(['terrain', 'food', 'fuel', 'density', 'reproduction', 'lineage'] as const).map((l) => (
                <button
                  key={l}
                  type="button"
                  className={layer === l ? 'active' : ''}
                  onClick={() => setLayer(l)}
                >
                  {l}
                </button>
              ))}
            </div>
            <Playback
              frame={frame}
              max={Math.max(0, snapshots.length - 1)}
              playing={playing}
              speed={speed}
              tick={playbackTick}
              interval={snapshotInterval}
              onPlay={() => setPlaying(true)}
              onPause={() => setPlaying(false)}
              onStep={(d) => setFrame((f) => Math.min(Math.max(0, f + d), snapshots.length - 1))}
              onScrub={(v) => setFrame(v)}
              onSpeed={(v) => setSpeed(v)}
              disabled={snapshots.length === 0}
            />
          </Space>
          <WorldCanvas
            snapshot={currentSnapshot}
            selectedId={selectedId}
            onSelect={setSelectedId}
            layer={layer}
            highlightBirthCoords={birthHighlights}
          />
          <p className="muted footnote">
            Playback samples every {snapshotInterval} simulation tick(s); unsampled intervals are not reconstructed.
          </p>
        </main>

        <section className="analytics panel">
          <h2>Analytics</h2>
          {metrics.length === 0 && <p className="muted">Run an experiment to populate metrics.</p>}
          <SeriesChart
            title="Population"
            ticks={ticks}
            series={[{ label: 'population', color: '#6fcf97', values: metrics.map((m) => m.population) }]}
          />
          <SeriesChart
            title="Vital flux"
            ticks={ticks}
            series={[
              { label: 'births', color: '#82d9ff', values: metrics.map((m) => m.births_cumulative) },
              { label: 'deaths', color: '#e07070', values: metrics.map((m) => m.deaths_cumulative) },
            ]}
          />
          <SeriesChart
            title="World resources"
            ticks={ticks}
            series={[
              {
                label: 'food',
                color: '#72b585',
                values: metrics.map((m) => m.world_food_available),
              },
              {
                label: 'fuel',
                color: '#c9a067',
                values: metrics.map((m) => m.world_fuel_available),
              },
            ]}
          />
          <SeriesChart
            title="Interactions"
            ticks={ticks}
            series={[
              {
                label: 'exchanges',
                color: '#d4a574',
                values: metrics.map((m) => m.exchange_success_cumulative),
              },
              {
                label: 'sharing',
                color: '#9ad1b6',
                values: metrics.map((m) => m.share_events_cumulative),
              },
            ]}
          />
          <SeriesChart
            title="Resource-holdings inequality (Gini)"
            ticks={ticks}
            series={[
              { label: 'food', color: '#88c9a0', values: metrics.map((m) => m.gini_food_holdings) },
              { label: 'fuel', color: '#c9a882', values: metrics.map((m) => m.gini_fuel_holdings) },
            ]}
          />
          {demographics && (
            <dl className="demographic-strip">
              <dt>Reproduction attempts</dt>
              <dd>{String(demographics.reproduction_attempts ?? '—')}</dd>
              <dt>Successes</dt>
              <dd>{String(demographics.reproduction_successes ?? '—')}</dd>
              <dt>Max generation</dt>
              <dd>{String(demographics.max_generation_observed ?? '—')}</dd>
            </dl>
          )}
          <h3>Natural history</h3>
          <ul className="event-list compact">
            {naturalHistory.length === 0 && <li className="muted">No narrative entries in this export.</li>}
            {naturalHistory.slice(-8).reverse().map((row, i) => (
              <li key={`${row.tick}-${i}`}>{row.text}</li>
            ))}
          </ul>
          <h3>Event feed (tick ≤ {playbackTick})</h3>
          <ul className="event-list compact">
            {events
              .filter((e) => e.tick <= playbackTick)
              .slice(-12)
              .reverse()
              .map((e) => (
                <li key={e.seq}>
                  t{e.tick} [{e.type}] agents {e.agent_ids.join(',')}
                </li>
              ))}
          </ul>
        </section>
      </div>

      <Inspector agent={selectedAgent} events={events} playbackTick={playbackTick} />
    </div>
  )
}

function Playback(props: {
  frame: number
  max: number
  playing: boolean
  speed: number
  tick: number
  interval: number
  disabled: boolean
  onPlay: () => void
  onPause: () => void
  onStep: (d: number) => void
  onScrub: (v: number) => void
  onSpeed: (v: number) => void
}) {
  const { disabled, frame, max, playing, speed, tick, interval, onPlay, onPause, onStep, onScrub, onSpeed } =
    props
  return (
    <PanelDiv className="playback" role="group" aria-label="Playback">
      <button type="button" disabled={disabled || playing} onClick={onPlay}>
        Play
      </button>
      <button type="button" disabled={disabled || !playing} onClick={onPause}>
        Pause
      </button>
      <button type="button" disabled={disabled} onClick={() => onStep(-1)}>
        Step −
      </button>
      <button type="button" disabled={disabled} onClick={() => onStep(1)}>
        Step +
      </button>
      <label>
        Speed
        <input
          type="range"
          min={0.5}
          max={4}
          step={0.5}
          value={speed}
          disabled={disabled}
          onChange={(e) => onSpeed(Number(e.target.value))}
        />
      </label>
      <input
        type="range"
        min={0}
        max={max}
        value={frame}
        disabled={disabled}
        onChange={(e) => onScrub(Number(e.target.value))}
      />
      <span className="tick-label">
        Snapshot {frame + 1}/{max + 1} · sim tick {tick} (Δ{interval})
      </span>
    </PanelDiv>
  )
}

function NeedsChange({
  params,
  setParams,
}: {
  params: RunParams
  setParams: (p: RunParams) => void
}) {
  return (
    <div className="inline-2">
      <input
        type="number"
        value={params.worldWidth}
        onChange={(e) => setParams({ ...params, worldWidth: Number(e.target.value) })}
      />
      <input
        type="number"
        value={params.worldHeight}
        onChange={(e) => setParams({ ...params, worldHeight: Number(e.target.value) })}
      />
    </div>
  )
}

function Space({ className, children }: { className?: string; children: ReactNode }) {
  return <PanelDiv className={className}>{children}</PanelDiv>
}

function PanelDiv({
  className,
  children,
  ...rest
}: React.HTMLAttributes<HTMLDivElement> & { children?: ReactNode }) {
  return (
    <div className={className} {...rest}>
      {children}
    </div>
  )
}