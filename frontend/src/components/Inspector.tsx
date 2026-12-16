import { useMemo, useState } from 'react'
import type { SimulationEvent } from '../types'
import type { AgentPresence } from '../observatory/agentAtTick'
import { presenceLabel } from '../observatory/agentAtTick'
import {
  driveMax,
  driveMechanismState,
  eligibilitySummary,
  isReproductivelyEligible,
  readReproductiveDrive,
} from '../observatory/reproductiveTelemetry'
import { useObservatory } from '../observatory/ObservatoryContext'
import { DecisionDecomposition } from './DecisionDecomposition'
import { SeriesChart } from './SeriesChart'

type Props = {
  presence: AgentPresence
  events: SimulationEvent[]
  playbackTick: number
}

type Tab = 'physiology' | 'dispositions' | 'skills' | 'social' | 'knowledge' | 'lineage' | 'trace' | 'events'

export function Inspector({ presence, events, playbackTick }: Props) {
  const [tab, setTab] = useState<Tab>('physiology')
  const [showRawDecomp, setShowRawDecomp] = useState(false)
  const { executedConfig, agentIndex, selectedId } = useObservatory()

  const mechanism = driveMechanismState(executedConfig)
  const maxDrive = driveMax(executedConfig)

  const driveSeries = useMemo(() => {
    if (selectedId === null) return { ticks: [] as number[], values: [] as (number | null)[] }
    const entry = agentIndex.get(selectedId)
    if (!entry) return { ticks: [], values: [] }
    const ticks: number[] = []
    const values: (number | null)[] = []
    let prevTick: number | null = null
    for (const app of entry.appearances) {
      if (app.tick > playbackTick) break
      const gap = prevTick === null ? 0 : app.tick - prevTick
      if (prevTick !== null && gap > 1) {
        ticks.push(prevTick + 1)
        values.push(null)
      }
      ticks.push(app.tick)
      values.push(
        app.agent.reproductive_drive !== undefined ? app.agent.reproductive_drive : null,
      )
      prevTick = app.tick
    }
    return { ticks, values }
  }, [agentIndex, selectedId, playbackTick])

  if (presence.kind === 'none') {
    return (
      <section className="panel inspector">
        <h2>Individual inspector</h2>
        <p className="muted">Select an individual on the world canvas (MUNDUS).</p>
      </section>
    )
  }

  if (
    presence.kind === 'not_born' ||
    presence.kind === 'telemetry_gap' ||
    presence.kind === 'identity_only'
  ) {
    return (
      <section className="panel inspector">
        <h2>Individual inspector</h2>
        <p className="warn">{presenceLabel(presence)}</p>
        {presence.kind === 'identity_only' && (
          <p className="muted">
            Registry: birth tick {presence.birthTick}
            {presence.deathTick !== null ? `, death tick ${presence.deathTick}` : ''}.
          </p>
        )}
      </section>
    )
  }

  const agent = presence.agent
  const observationTick = presence.observationTick
  const driveReading = readReproductiveDrive(agent, mechanism)
  const elig = agent.reproductive_eligibility
  const eligible = isReproductivelyEligible(elig)
  const ineligibility = eligibilitySummary(elig)

  const recent = events
    .filter((e) => e.agent_ids.includes(agent.id) && e.tick <= playbackTick)
    .slice(-12)
    .reverse()
  const reproEvents = events.filter(
    (e) =>
      e.agent_ids.includes(agent.id) &&
      e.tick <= playbackTick &&
      (e.type === 'birth' || e.type === 'reproduction_rejected' || e.type === 'death'),
  )

  const tabs: { id: Tab; label: string }[] = [
    { id: 'physiology', label: 'Physiology' },
    { id: 'dispositions', label: 'Dispositions' },
    { id: 'skills', label: 'Skills' },
    { id: 'social', label: 'Relationships' },
    { id: 'knowledge', label: 'Knowledge' },
    { id: 'lineage', label: 'Lineage' },
    { id: 'trace', label: 'Decision' },
    { id: 'events', label: 'Events' },
  ]

  const statusLine =
    presence.kind === 'deceased'
      ? `Deceased (${agent.death_cause ?? 'unknown'}) — last observed tick ${observationTick}`
      : `Living — observed tick ${observationTick}`

  const driveLabel = (() => {
    switch (driveReading.kind) {
      case 'mechanism_disabled':
        return 'Mechanism disabled — reproductive drive is not active in this ruleset.'
      case 'not_recorded':
        return 'Not recorded — this export does not include reproductive drive at this tick.'
      case 'zero':
        return `0.000 (recorded; range 0–${maxDrive.toFixed(2)})`
      case 'value':
        return `${driveReading.value.toFixed(3)} (range 0–${maxDrive.toFixed(2)})`
      default:
        return '—'
    }
  })()

  const driveFraction =
    driveReading.kind === 'value' || driveReading.kind === 'zero'
      ? Math.min(1, Math.max(0, driveReading.value / maxDrive))
      : null

  return (
    <section className="panel inspector">
      <h2>Individual #{agent.id}</h2>
      <p className="status-line">{statusLine}</p>
      <p className="muted footnote">Playback tick {playbackTick}. Inventory and relationships reflect observation tick only.</p>
      <div className="inspector-tabs">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            className={tab === t.id ? 'active' : ''}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>
      {tab === 'physiology' && (
        <>
          <dl>
            <dt>Status</dt>
            <dd>{presence.kind === 'deceased' ? 'Deceased (historical record)' : 'Living'}</dd>
            <dt>Age / generation</dt>
            <dd>
              {agent.age} ticks / gen {agent.generation} {agent.is_founder ? '(founder)' : ''}
            </dd>
            <dt>Developmental stage</dt>
            <dd>
              {agent.developmental_stage ??
                elig?.stage ??
                'Not recorded at this observation tick.'}
            </dd>
            <dt>Position</dt>
            <dd>
              ({agent.x}, {agent.y})
            </dd>
            <dt>Energy</dt>
            <dd>{agent.energy}</dd>
            <dt>Holdings</dt>
            <dd>
              food {agent.food}, fuel {agent.fuel}
            </dd>
            <dt>Action</dt>
            <dd>{agent.current_action}</dd>
            <dt>Reproductive drive</dt>
            <dd>
              {driveLabel}
              {driveFraction !== null && (
                <div className="drive-meter" aria-hidden>
                  <span style={{ width: `${driveFraction * 100}%` }} />
                </div>
              )}
            </dd>
            <dt>Reproductive eligibility</dt>
            <dd>
              {eligible === null
                ? 'Not recorded at this observation tick.'
                : eligible
                  ? 'Eligible'
                  : 'Not eligible'}
              {ineligibility.length > 0 && (
                <ul className="inline-list">
                  {ineligibility.map((msg) => (
                    <li key={msg}>{msg}</li>
                  ))}
                </ul>
              )}
            </dd>
            <dt>Intention</dt>
            <dd>
              {agent.intention
                ? `${agent.intention.kind}${agent.intention.target_agent_id ? ` → #${agent.intention.target_agent_id}` : ''}`
                : mechanism === 'disabled'
                  ? 'Not applicable — drive mechanism inactive.'
                  : 'Not recorded at this observation tick.'}
            </dd>
            <dt>Offspring count</dt>
            <dd>{agent.offspring_count ?? 'Not recorded.'}</dd>
          </dl>
          {driveSeries.ticks.length > 1 && (
            <SeriesChart
              title="Recorded reproductive drive (gaps = missing observations)"
              ticks={driveSeries.ticks}
              series={[{ label: 'drive', color: '#82d9ff', values: driveSeries.values }]}
              highlightTick={observationTick}
            />
          )}
          {reproEvents.length > 0 && (
            <>
              <h3 className="subsection">Reproductive events</h3>
              <ul className="event-list">
                {reproEvents.slice(-8).map((e) => (
                  <li key={e.seq}>
                    t{e.tick} {e.type}
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
      {tab === 'dispositions' && (
        <ul>
          {Object.entries(agent.dispositions).map(([k, v]) => (
            <li key={k}>
              {k}: {v.toFixed(3)}
            </li>
          ))}
        </ul>
      )}
      {tab === 'skills' && (
        <div>
          {agent.skills ? (
            <ul>
              {Object.entries(agent.skills).map(([k, v]) => (
                <li key={k}>
                  {k}: {Number(v).toFixed(3)}
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">Skills not included in this snapshot detail level.</p>
          )}
        </div>
      )}
      {tab === 'social' && (
        <ul className="event-list">
          {(agent.relationships ?? []).length === 0 && <li>No recorded relationships at observation tick.</li>}
          {(agent.relationships ?? []).map((r) => (
            <li key={r.other_id}>
              → #{r.other_id} trust {r.trust} fam {r.familiarity}
            </li>
          ))}
        </ul>
      )}
      {tab === 'knowledge' && (
        <ul className="event-list">
          {(agent.knowledge ?? []).length === 0 && <li>No resource knowledge recorded.</li>}
          {(agent.knowledge ?? []).map((k, i) => (
            <li key={i}>
              {k.resource_type} @ ({k.x},{k.y}) conf {k.confidence}
            </li>
          ))}
        </ul>
      )}
      {tab === 'lineage' && (
        <dl>
          <dt>Parents</dt>
          <dd>{agent.parent_ids.map((p) => p ?? '—').join(', ')}</dd>
          <dt>Birth tick</dt>
          <dd>{agent.birth_tick}</dd>
        </dl>
      )}
      {tab === 'trace' && (
        <div>
          <label className="checkbox">
            <input type="checkbox" checked={showRawDecomp} onChange={(e) => setShowRawDecomp(e.target.checked)} />
            Raw JSON
          </label>
          <DecisionDecomposition
            components={agent.last_decision_components}
            utilities={agent.last_decision_utilities}
            observationTick={presence.decisionRecordedAt}
            showRaw={showRawDecomp}
          />
        </div>
      )}
      {tab === 'events' && (
        <ul className="event-list">
          {recent.length === 0 && <li>No events ≤ tick {playbackTick}.</li>}
          {recent.map((e) => (
            <li key={e.seq}>
              t{e.tick} {e.type}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}