import type { AgentSnap, ExperimentResult } from '../types'
import { buildAgentIndex } from './agentIndex'

export type AgentPresence =
  | { kind: 'none' }
  | { kind: 'not_born'; birthTick: number | null }
  | {
      kind: 'alive'
      agent: AgentSnap
      observationTick: number
      decisionRecordedAt: number | null
    }
  | {
      kind: 'deceased'
      agent: AgentSnap
      observationTick: number
      deathTick: number | null
      decisionRecordedAt: number | null
    }
  | {
      kind: 'telemetry_gap'
      birthTick: number | null
      message: string
    }

export function resolveAgentAtTick(
  experiment: ExperimentResult | null,
  agentId: number | null,
  playbackTick: number,
  index?: Map<number, import('./agentIndex').AgentIndexEntry>,
): AgentPresence {
  if (!experiment || agentId === null) return { kind: 'none' }
  const idx = index ?? buildAgentIndex(experiment)
  const entry = idx.get(agentId)
  if (!entry) {
    return { kind: 'telemetry_gap', birthTick: null, message: 'Individual not present in this export.' }
  }

  const birthTick = entry.birthTick ?? entry.appearances[0]?.agent.birth_tick ?? null
  if (birthTick !== null && playbackTick < birthTick) {
    return { kind: 'not_born', birthTick }
  }

  let last: AgentAppearance | null = null
  for (const app of entry.appearances) {
    if (app.tick <= playbackTick) last = app
    else break
  }

  if (!last) {
    return {
      kind: 'telemetry_gap',
      birthTick,
      message: 'No snapshot observation at or before this tick.',
    }
  }

  const agent = last.agent
  const observationTick = last.tick
  if (agent.alive) {
    return { kind: 'alive', agent, observationTick, decisionRecordedAt: observationTick }
  }

  const deathTick = agent.death_tick ?? observationTick
  if (playbackTick >= deathTick) {
    return {
      kind: 'deceased',
      agent,
      observationTick,
      deathTick: agent.death_tick,
      decisionRecordedAt: observationTick,
    }
  }

  return { kind: 'alive', agent, observationTick, decisionRecordedAt: observationTick }
}

type AgentAppearance = { tick: number; agent: AgentSnap }

export function agentForCanvas(presence: AgentPresence): AgentSnap | null {
  if (presence.kind === 'alive' || presence.kind === 'deceased') return presence.agent
  return null
}

export function presenceLabel(presence: AgentPresence): string {
  switch (presence.kind) {
    case 'none':
      return 'No individual selected.'
    case 'not_born':
      return `Not yet born${presence.birthTick !== null ? ` (birth tick ${presence.birthTick})` : ''}.`
    case 'alive':
      return `Living — observed at tick ${presence.observationTick}${
        presence.observationTick !== undefined ? '' : ''
      }.`
    case 'deceased':
      return `Deceased — state observed at tick ${presence.observationTick}${
        presence.deathTick !== null ? `; death tick ${presence.deathTick}` : ''
      }.`
    case 'telemetry_gap':
      return presence.message
    default:
      return ''
  }
}