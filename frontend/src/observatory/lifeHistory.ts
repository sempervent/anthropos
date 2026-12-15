import type { ExperimentResult } from '../types'

export type LifeHistoryRecord = {
  id: number
  parent_ids: (number | null)[]
  generation: number
  birth_tick: number
  death_tick: number | null
  death_cause: string | null
  is_founder: boolean
  offspring_count: number
}

export type LifeHistoryRegistry = {
  schema_version: string
  registry_complete: boolean
  final_tick: number
  individual_count: number
  individuals: Record<string, LifeHistoryRecord>
  milestones: Record<string, { tick: number; type: string; cause?: string }[]>
  ancestry_warnings: string[]
}

export function getLifeHistory(experiment: ExperimentResult | null): LifeHistoryRegistry | null {
  const det = experiment?.deterministic as { life_history?: LifeHistoryRegistry } | undefined
  return det?.life_history ?? null
}

export function lifeRecord(
  registry: LifeHistoryRegistry | null,
  id: number,
): LifeHistoryRecord | null {
  if (!registry) return null
  const rec = registry.individuals[String(id)]
  if (!rec) return null
  return { ...rec, id: Number(rec.id ?? id) }
}

export function isBornByTick(rec: LifeHistoryRecord, tick: number): boolean {
  return rec.birth_tick <= tick
}

export function isDeceasedByTick(rec: LifeHistoryRecord, tick: number): boolean {
  return rec.death_tick !== null && rec.death_tick <= tick
}

export function vitalStatusAtTick(
  rec: LifeHistoryRecord,
  tick: number,
): 'not_born' | 'alive' | 'deceased' {
  if (tick < rec.birth_tick) return 'not_born'
  if (rec.death_tick !== null && tick >= rec.death_tick) return 'deceased'
  return 'alive'
}