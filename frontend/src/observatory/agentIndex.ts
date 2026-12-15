import type { AgentSnap, ExperimentResult, SimulationEvent } from '../types'
import { getLifeHistory, lifeRecord, type LifeHistoryRecord } from './lifeHistory'
import { getSnapshots } from './playback'

export type AgentAppearance = { tick: number; agent: AgentSnap }

export type AgentIndexEntry = {
  birthTick: number | null
  deathTick: number | null
  deathCause: string | null
  lifeRecord: LifeHistoryRecord | null
  appearances: AgentAppearance[]
}

export function buildAgentIndex(experiment: ExperimentResult): Map<number, AgentIndexEntry> {
  const map = new Map<number, AgentIndexEntry>()
  const life = getLifeHistory(experiment)
  const events = experiment.deterministic.events ?? []

  const ensure = (id: number): AgentIndexEntry => {
    const existing = map.get(id)
    if (existing) return existing
    const entry: AgentIndexEntry = {
      birthTick: null,
      deathTick: null,
      deathCause: null,
      lifeRecord: null,
      appearances: [],
    }
    map.set(id, entry)
    return entry
  }

  if (life) {
    for (const raw of Object.values(life.individuals)) {
      const id = Number(raw.id)
      const entry = ensure(id)
      entry.birthTick = raw.birth_tick
      entry.deathTick = raw.death_tick
      entry.deathCause = raw.death_cause
      entry.lifeRecord = lifeRecord(life, id)
    }
  }

  for (const ev of events) {
    if (ev.type === 'birth' && ev.agent_ids.length > 0) {
      const id = ev.agent_ids[0]
      const entry = ensure(id)
      if (entry.birthTick === null) entry.birthTick = ev.tick
    }
    if (ev.type === 'death' && ev.agent_ids.length > 0) {
      const id = ev.agent_ids[0]
      const entry = ensure(id)
      if (entry.deathTick === null) entry.deathTick = ev.tick
      const cause = (ev.data as { cause?: string })?.cause
      if (cause) entry.deathCause = cause
    }
  }

  for (const snap of getSnapshots(experiment)) {
    for (const agent of snap.agents) {
      const entry = ensure(agent.id)
      if (entry.birthTick === null) entry.birthTick = agent.birth_tick
      if (agent.death_tick !== null && entry.deathTick === null) {
        entry.deathTick = agent.death_tick
        entry.deathCause = agent.death_cause
      }
      entry.appearances.push({ tick: snap.tick, agent: { ...agent } })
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