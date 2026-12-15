import { useState } from 'react'
import type { SimulationEvent } from '../types'
import type { AgentPresence } from '../observatory/agentAtTick'
import { presenceLabel } from '../observatory/agentAtTick'
import { DecisionDecomposition } from './DecisionDecomposition'

type Props = {
  presence: AgentPresence
  events: SimulationEvent[]
  playbackTick: number
}

type Tab = 'physiology' | 'dispositions' | 'skills' | 'social' | 'knowledge' | 'lineage' | 'trace' | 'events'

export function Inspector({ presence, events, playbackTick }: Props) {
  const [tab, setTab] = useState<Tab>('physiology')
  const [showRawDecomp, setShowRawDecomp] = useState(false)

  if (presence.kind === 'none') {
    return (
      <section className="panel inspector">
        <h2>Individual inspector</h2>
        <p className="muted">Select an individual on the world canvas (MUNDUS).</p>
      </section>
    )
  }

  if (presence.kind === 'not_born' || presence.kind === 'telemetry_gap') {
    return (
      <section className="panel inspector">
        <h2>Individual inspector</h2>
        <p className="warn">{presenceLabel(presence)}</p>
      </section>
    )
  }

  const agent = presence.agent
  const observationTick = presence.observationTick
  const recent = events
    .filter((e) => e.agent_ids.includes(agent.id) && e.tick <= playbackTick)
    .slice(-12)
    .reverse()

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
        <dl>
          <dt>Status</dt>
          <dd>{presence.kind === 'deceased' ? 'Deceased (historical record)' : 'Living'}</dd>
          <dt>Age / generation</dt>
          <dd>
            {agent.age} ticks / gen {agent.generation} {agent.is_founder ? '(founder)' : ''}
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
            {agent.reproductive_drive !== undefined
              ? agent.reproductive_drive.toFixed(3)
              : 'Not recorded in this export detail level.'}
          </dd>
          <dt>Intention</dt>
          <dd>
            {agent.intention
              ? `${agent.intention.kind}${agent.intention.target_agent_id ? ` → #${agent.intention.target_agent_id}` : ''}`
              : 'Not recorded.'}
          </dd>
        </dl>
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