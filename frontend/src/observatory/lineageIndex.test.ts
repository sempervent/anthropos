import { describe, expect, it } from 'vitest'
import { ancestorIds, buildLineageIndexes, descendantIds } from './lineageIndex'
import type { ExperimentResult } from '../types'

function mini(): ExperimentResult {
  return {
    deterministic: {
      seed: 1,
      termination: 'tick_limit',
      final_tick: 20,
      config: {},
      metrics: { points: [], final: {} as never },
      events: [],
      snapshots: [],
      final_state: {} as never,
      life_history: {
        schema_version: '1.0',
        registry_complete: true,
        final_tick: 20,
        individual_count: 4,
        individuals: {
          '1': {
            id: 1,
            parent_ids: [null, null],
            generation: 0,
            birth_tick: 0,
            death_tick: null,
            death_cause: null,
            is_founder: true,
            offspring_count: 2,
          },
          '2': {
            id: 2,
            parent_ids: [1, null],
            generation: 1,
            birth_tick: 5,
            death_tick: 12,
            death_cause: 'starvation',
            is_founder: false,
            offspring_count: 1,
          },
          '3': {
            id: 3,
            parent_ids: [1, null],
            generation: 1,
            birth_tick: 8,
            death_tick: null,
            death_cause: null,
            is_founder: false,
            offspring_count: 0,
          },
          '4': {
            id: 4,
            parent_ids: [2, null],
            generation: 2,
            birth_tick: 14,
            death_tick: 18,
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
}

describe('lineageIndex', () => {
  it('deduplicates shared ancestors in descendant walks', () => {
    const idx = buildLineageIndexes(mini())!
    const d = descendantIds(idx, 1, 10)
    expect(d.size).toBe(3)
    expect(d.has(2)).toBe(true)
    expect(d.has(4)).toBe(true)
  })

  it('historical ancestor set excludes unknown future ids', () => {
    const idx = buildLineageIndexes(mini())!
    const a = ancestorIds(idx, 4, 10)
    expect(a.has(2)).toBe(true)
    expect(a.has(1)).toBe(true)
  })
})