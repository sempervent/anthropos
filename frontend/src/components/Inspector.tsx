import type { AgentSnap, SimulationEvent } from '../types'

type Props = {
  agent: AgentSnap | null
  events: SimulationEvent[]
  playbackTick: number
}

export function Inspector({ agent, events, playbackTick }: Props) {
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
    .slice(-8)
    .reverse()

  return (
    <section className="panel inspector">
      <h2>Individual #{agent.id}</h2>
      <dl>
        <dt>Status</dt>
        <dd>{agent.alive ? 'Living' : `Deceased (${agent.death_cause ?? 'unknown'})`}</dd>
        <dt>Age / generation</dt>
        <dd>
          {agent.age} ticks / gen {agent.generation}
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
        <dt>Parents</dt>
        <dd>{agent.parent_ids.map((p) => p ?? '—').join(', ')}</dd>
        <dt>Action</dt>
        <dd>{agent.current_action}</dd>
        <dt>Dispositions</dt>
        <dd>
          <ul>
            {Object.entries(agent.dispositions).map(([k, v]) => (
              <li key={k}>
                {k}: {v.toFixed(2)}
              </li>
            ))}
          </ul>
        </dd>
      </dl>
      <h3>Recent events (≤ tick {playbackTick})</h3>
      <ul className="event-list">
        {recent.length === 0 && <li>No recorded events for this individual.</li>}
        {recent.map((e) => (
          <li key={e.seq}>
            t{e.tick} {e.type} {JSON.stringify(e.data)}
          </li>
        ))}
      </ul>
    </section>
  )
}