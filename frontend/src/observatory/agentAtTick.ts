import type { AgentSnap, ExperimentResult } from '../types'
import { buildAgentIndex, type AgentIndexEntry } from './agentIndex'
import { getLifeHistory, lifeRecord, vitalStatusAtTick } from './lifeHistory'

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
  | {
      kind: 'identity_only'
      agentId: number
      birthTick: number
      deathTick: number | null
      message: string
    }

type AgentAppearance = { tick: number; agent: AgentSnap }

export function resolveAgentAtTick(
  experiment: ExperimentResult | null,
  agentId: number | null,
  playbackTick: number,
  index?: Map<number, AgentIndexEntry>,
): AgentPresence {
  if (!experiment || agentId === null) return { kind: 'none' }
  const idx = index ?? buildAgentIndex(experiment)
  const entry = idx.get(agentId)
  const life = getLifeHistory(experiment)
  const record = life ? lifeRecord(life, agentId) : entry?.lifeRecord ?? null

  if (!entry && !record) {
    return {
      kind: 'telemetry_gap',
      birthTick: null,
      message: 'Individual not present in this export.',
    }
  }

  const birthTick = record?.birth_tick ?? entry?.birthTick ?? null
  if (birthTick !== null && playbackTick < birthTick) {
    return { kind: 'not_born', birthTick }
  }

  const vital = record ? vitalStatusAtTick(record, playbackTick) : null

  let last: AgentAppearance | null = null
  for (const app of entry?.appearances ?? []) {
    if (app.tick <= playbackTick) last = app
    else break
  }

  if (!last) {
    if (vital === 'deceased' && record) {
      return {
        kind: 'identity_only',
        agentId,
        birthTick: record.birth_tick,
        deathTick: record.death_tick,
        message:
          'Identity recorded; no dynamic snapshot at or before this tick (may have lived and died between observations).',
      }
    }
    if (vital === 'alive') {
      return {
        kind: 'telemetry_gap',
        birthTick,
        message: 'Known living individual — no dynamic observation at or before this tick.',
      }
    }
    return {
      kind: 'telemetry_gap',
      birthTick,
      message: 'No snapshot observation at or before this tick.',
    }
  }

  const observationTick = last.tick
  let agent = last.agent
  const authoritativeDeath =
    record?.death_tick ?? entry?.deathTick ?? agent.death_tick ?? null

  if (vital === 'deceased' || (authoritativeDeath !== null && playbackTick >= authoritativeDeath)) {
    agent = {
      ...agent,
      alive: false,
      death_tick: authoritativeDeath,
      death_cause: record?.death_cause ?? entry?.deathCause ?? agent.death_cause,
    }
    return {
      kind: 'deceased',
      agent,
      observationTick,
      deathTick: authoritativeDeath,
      decisionRecordedAt: observationTick,
    }
  }

  if (!agent.alive && vital === 'alive') {
    // Stale observation before death registered later in export.
    return {
      kind: 'alive',
      agent: { ...agent, alive: true, death_tick: null },
      observationTick,
      decisionRecordedAt: observationTick,
    }
  }

  if (agent.alive) {
    return { kind: 'alive', agent, observationTick, decisionRecordedAt: observationTick }
  }

  return {
    kind: 'deceased',
    agent,
    observationTick,
    deathTick: agent.death_tick ?? authoritativeDeath,
    decisionRecordedAt: observationTick,
  }
}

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
      return `Living — observed at tick ${presence.observationTick}.`
    case 'deceased':
      return `Deceased — state observed at tick ${presence.observationTick}${
        presence.deathTick !== null ? `; death tick ${presence.deathTick}` : ''
      }.`
    case 'telemetry_gap':
      return presence.message
    case 'identity_only':
      return presence.message
    default:
      return ''
  }
}