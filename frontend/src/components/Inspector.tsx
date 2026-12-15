import { useState } from 'react'
import type { AgentSnap, SimulationEvent } from '../types'

type Props = {
  agent: AgentSnap | null
  events: SimulationEvent[]
  playbackTick: number
  decisionTrace?: {
    candidates: { action: string; utility: number }[]
    selected: string
  } | null
}

type Tab = 'physiology' | 'dispositions' | 'skills' | 'social' | 'knowledge' | 'lineage' | 'trace' | 'events'

export function Inspector({ agent, events, playbackTick, decisionTrace }: Props) {
  const [tab, setTab] = useState<Tab>('physiology')
  if (!agent) {
    return (
      <section className="panel inspector">
        <h2>Individual inspector</h2>
        <p className="muted">Select an individual on the world canvas.</p>
      </section>
    )
  }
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
    { id: 'trace', label: 'Decision trace' },
    { id: 'events', label: 'Events' },
  ]

  return (
    <section className="panel inspector">
      <h2>Individual #{agent.id}</h2>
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
          <dd>{agent.alive ? 'Living' : `Deceased (${agent.death_cause ?? 'unknown'})`}</dd>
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
          <dt>Reproductive eligibility</dt>
          <dd>
            {agent.reproductive_eligibility ? (
              <ul>
                {Object.entries(agent.reproductive_eligibility).map(([k, v]) => (
                  <li key={k}>
                    {k}: {String(v)}
                  </li>
                ))}
              </ul>
            ) : (
              'Evaluated each tick when agent snapshots include detailed fields.'
            )}
          </dd>
          {agent.last_decision_utilities && (
            <>
              <dt>Candidate utilities</dt>
              <dd>
                <ul>
                  {agent.last_decision_utilities.map((c) => (
                    <li key={c.action}>
                      {c.action}: {c.utility}
                    </li>
                  ))}
                </ul>
              </dd>
            </>
          )}
          {agent.last_decision_components && agent.last_decision_components.length > 0 && (
            <>
              <dt>Utility decomposition</dt>
              <dd>
                <pre style={{ fontSize: '0.75rem', overflow: 'auto' }}>
                  {JSON.stringify(agent.last_decision_components, null, 2)}
                </pre>
              </dd>
            </>
          )}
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
          <p className="muted">Learned fraction: {(agent.learned_proficiency_fraction ?? 0).toFixed(3)}</p>
        </div>
      )}
      {tab === 'social' && (
        <ul className="event-list">
          {(agent.relationships ?? []).length === 0 && (
            <li>No recorded relationships at this tick.</li>
          )}
          {(agent.relationships ?? []).map((r) => (
            <li key={r.other_id}>
              → #{r.other_id} trust {r.trust} fam {r.familiarity} (+{r.successful_interactions}/-
              {r.failed_interactions})
            </li>
          ))}
        </ul>
      )}
      {tab === 'knowledge' && (
        <ul className="event-list">
          {(agent.knowledge ?? []).length === 0 && <li>No resource knowledge recorded.</li>}
          {(agent.knowledge ?? []).map((k, i) => (
            <li key={i}>
              {k.resource_type} @ ({k.x},{k.y}) conf {k.confidence} via {k.source}
            </li>
          ))}
        </ul>
      )}
      {tab === 'lineage' && (
        <dl>
          <dt>Parents</dt>
          <dd>{agent.parent_ids.map((p) => p ?? '—').join(', ')}</dd>
          <dt>Generation</dt>
          <dd>{agent.generation}</dd>
          <dt>Birth tick</dt>
          <dd>{agent.birth_tick}</dd>
        </dl>
      )}
      {tab === 'trace' && (
        <div>
          {!decisionTrace && (
            <p className="muted">Decision telemetry was not recorded for this individual and tick.</p>
          )}
          {decisionTrace && (
            <>
              <p>Selected: {decisionTrace.selected}</p>
              <ul className="event-list">
                {decisionTrace.candidates.map((c) => (
                  <li key={c.action}>
                    {c.action}: {c.utility}
                  </li>
                ))}
              </ul>
            </>
          )}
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