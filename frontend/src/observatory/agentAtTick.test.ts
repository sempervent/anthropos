import { describe, expect, it } from 'vitest'
import type { ExperimentResult } from '../types'
import { resolveAgentAtTick } from './agentAtTick'
import { buildAgentIndex } from './agentIndex'

function miniExperiment(): ExperimentResult {
  return {
    deterministic: {
      seed: 1,
      termination: 'tick_limit',
      final_tick: 10,
      config: {},
      metrics: { points: [], final: {} as never },
      events: [{ tick: 3, seq: 1, type: 'birth', agent_ids: [2], x: 1, y: 1, data: {} }],
      snapshots: [
        {
          tick: 0,
          agents: [{ id: 1, birth_tick: 0, generation: 0, x: 0, y: 0, age: 0, energy: 50, food: 5, fuel: 0, alive: true, death_tick: null, death_cause: null, current_action: 'rest', parent_ids: [null, null], dispositions: {} }],
          terrain: [['grassland']],
          food: [[0]],
          fuel: [[0]],
          world_food: 0,
          world_fuel: 0,
        },
        {
          tick: 5,
          agents: [
            { id: 1, birth_tick: 0, generation: 0, x: 1, y: 0, age: 5, energy: 40, food: 3, fuel: 0, alive: true, death_tick: null, death_cause: null, current_action: 'move', parent_ids: [null, null], dispositions: {} },
            { id: 2, birth_tick: 3, generation: 1, x: 1, y: 1, age: 2, energy: 60, food: 4, fuel: 0, alive: true, death_tick: null, death_cause: null, current_action: 'rest', parent_ids: [1, null], dispositions: {} },
          ],
          terrain: [['grassland']],
          food: [[0]],
          fuel: [[0]],
          world_food: 0,
          world_fuel: 0,
        },
        {
          tick: 10,
          agents: [
            { id: 1, birth_tick: 0, generation: 0, x: 2, y: 0, age: 10, energy: 0, food: 0, fuel: 0, alive: false, death_tick: 9, death_cause: 'starvation', current_action: 'rest', parent_ids: [null, null], dispositions: {} },
            { id: 2, birth_tick: 3, generation: 1, x: 1, y: 1, age: 7, energy: 55, food: 6, fuel: 0, alive: true, death_tick: null, death_cause: null, current_action: 'gather_food', parent_ids: [1, null], dispositions: {} },
          ],
          terrain: [['grassland']],
          food: [[0]],
          fuel: [[0]],
          world_food: 0,
          world_fuel: 0,
        },
      ],
      final_state: {} as never,
    },
  }
}

describe('resolveAgentAtTick', () => {
  const exp = miniExperiment()
  const index = buildAgentIndex(exp)

  it('reports not yet born before birth tick', () => {
    const p = resolveAgentAtTick(exp, 2, 2, index)
    expect(p.kind).toBe('not_born')
  })

  it('does not use future snapshot food values', () => {
    const early = resolveAgentAtTick(exp, 2, 5, index)
    expect(early.kind).toBe('alive')
    if (early.kind === 'alive') expect(early.agent.food).toBe(4)
    const p10 = resolveAgentAtTick(exp, 2, 10, index)
    if (p10.kind === 'alive') expect(p10.agent.food).toBe(6)
  })

  it('shows deceased historical state without future vitality', () => {
    const dead = resolveAgentAtTick(exp, 1, 10, index)
    expect(dead.kind).toBe('deceased')
    if (dead.kind === 'deceased') {
      expect(dead.agent.alive).toBe(false)
      expect(dead.observationTick).toBe(10)
    }
  })

  it('uses life-history registry when individual missing from compact replay', () => {
    const gap: ExperimentResult = {
      deterministic: {
        ...exp.deterministic,
        snapshots: exp.deterministic.snapshots.map((s) => ({
          ...s,
          agents: s.agents.filter((a) => a.id !== 99),
        })),
        life_history: {
          schema_version: '1.0',
          registry_complete: true,
          final_tick: 10,
          individual_count: 1,
          individuals: {
            '99': {
              id: 99,
              parent_ids: [1, null],
              generation: 2,
              birth_tick: 4,
              death_tick: 7,
              death_cause: 'starvation',
              is_founder: false,
              offspring_count: 0,
            },
          },
          milestones: {},
          ancestry_warnings: [],
        },
      },
    }
    const idx = buildAgentIndex(gap)
    const p = resolveAgentAtTick(gap, 99, 10, idx)
    expect(p.kind).toBe('identity_only')
  })
})