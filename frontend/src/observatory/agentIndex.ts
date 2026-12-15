import type { AgentSnap, ExperimentResult, SimulationEvent } from '../types'
import { getSnapshots } from './playback'

export type AgentAppearance = { tick: number; agent: AgentSnap }

export type AgentIndexEntry = {
  birthTick: number | null
  appearances: AgentAppearance[]
}

export function buildAgentIndex(experiment: ExperimentResult): Map<number, AgentIndexEntry> {
  const map = new Map<number, AgentIndexEntry>()
  const events = experiment.deterministic.events ?? []

  for (const ev of events) {
    if (ev.type === 'birth' && ev.agent_ids.length > 0) {
      const id = ev.agent_ids[0]
      const entry = map.get(id) ?? { birthTick: null, appearances: [] }
      entry.birthTick = ev.tick
      map.set(id, entry)
    }
  }

  for (const snap of getSnapshots(experiment)) {
    for (const agent of snap.agents) {
      const entry = map.get(agent.id) ?? { birthTick: agent.birth_tick, appearances: [] }
      if (entry.birthTick === null) entry.birthTick = agent.birth_tick
      entry.appearances.push({ tick: snap.tick, agent: { ...agent } })
      map.set(agent.id, entry)
    }
  }

  for (const entry of map.values()) {
    entry.appearances.sort((a, b) => a.tick - b.tick)
  }
  return map
}

export function birthTickFromEvents(events: SimulationEvent[], agentId: number): number | null {
  for (const ev of events) {
    if (ev.type === 'birth' && ev.agent_ids[0] === agentId) return ev.tick
  }
  return null
}