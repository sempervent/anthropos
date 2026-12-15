import type { ExperimentResult, Scenario } from './types'

export async function fetchScenarios(): Promise<Scenario[]> {
  const r = await fetch('/api/v1/scenarios')
  if (!r.ok) throw new Error('Failed to load scenarios')
  return r.json()
}

export async function fetchScenarioConfig(scenarioId: string): Promise<Record<string, unknown>> {
  const r = await fetch(`/api/v1/scenarios/${encodeURIComponent(scenarioId)}/config`)
  if (!r.ok) throw new Error(`Failed to load scenario config: ${scenarioId}`)
  return r.json()
}

export type RunParams = {
  scenario: string
  seed: number
  ticks: number
  respectScenarioPreset: boolean
  decisionRuleset: 'societas_legacy' | 'vita_experimental' | 'normalized'
  exportDetail: 'summary' | 'standard' | 'full'
  snapshotInterval: number
  worldWidth: number
  worldHeight: number
  initialPopulation: number
  resourceAbundance: number
  resourceRegen: number
  cooperationMean: number
  sharingEnabled: boolean
  exchangeEnabled: boolean
}

export const NORMALIZED_MULTIGEN_REFERENCE: Pick<
  RunParams,
  'scenario' | 'respectScenarioPreset' | 'decisionRuleset' | 'ticks' | 'seed'
> = {
  scenario: 'multigenerational_reference',
  respectScenarioPreset: true,
  decisionRuleset: 'normalized',
  seed: 102,
  ticks: 2000,
}

export const defaultParams: RunParams = {
  scenario: 'baseline',
  seed: 42,
  ticks: 120,
  respectScenarioPreset: true,
  decisionRuleset: 'societas_legacy',
  exportDetail: 'standard',
  snapshotInterval: 0,
  worldWidth: 48,
  worldHeight: 36,
  initialPopulation: 60,
  resourceAbundance: 1.15,
  resourceRegen: 1.0,
  cooperationMean: 0.35,
  sharingEnabled: true,
  exchangeEnabled: true,
}

export function buildRunRequestBody(params: RunParams) {
  const effectiveInterval =
    params.snapshotInterval > 0
      ? params.snapshotInterval
      : Math.max(1, Math.floor(params.ticks / 100))

  if (params.respectScenarioPreset) {
    return {
      scenario: params.scenario,
      seed: params.seed,
      ticks: params.ticks,
      include_events: true,
      include_snapshots: true,
      config: {
        decision_ruleset: params.decisionRuleset,
        run: {
          seed: params.seed,
          ticks: params.ticks,
          snapshot_interval: effectiveInterval,
          export: { detail_level: params.exportDetail },
        },
      },
    }
  }

  return {
    scenario: params.scenario,
    seed: params.seed,
    ticks: params.ticks,
    include_events: true,
    include_snapshots: true,
    config: {
      decision_ruleset: params.decisionRuleset,
      world: {
        width: params.worldWidth,
        height: params.worldHeight,
        resource_abundance: params.resourceAbundance,
        resource_regen_multiplier: params.resourceRegen,
      },
      agents: {
        initial_population: params.initialPopulation,
        initial_cooperation_mean: params.cooperationMean,
      },
      interactions: {
        sharing_enabled: params.sharingEnabled,
        exchange_enabled: params.exchangeEnabled,
      },
      run: {
        seed: params.seed,
        ticks: params.ticks,
        snapshot_interval: effectiveInterval,
        export: { detail_level: params.exportDetail },
      },
    },
  }
}

export async function runExperiment(params: RunParams): Promise<ExperimentResult> {
  const body = buildRunRequestBody(params)
  const r = await fetch('/api/v1/experiments/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok) {
    const detail = await r.text()
    throw new Error(detail || 'Experiment failed')
  }
  const raw = (await r.json()) as ExperimentResult & {
    deterministic: ExperimentResult['deterministic'] & {
      world_static?: { terrain: string[][] }
    }
  }
  return hydrateExperimentPayload(raw)
}

export function hydrateExperimentPayload(
  result: ExperimentResult & {
    deterministic: ExperimentResult['deterministic'] & {
      world_static?: { terrain: string[][] }
    }
  },
): ExperimentResult {
  const terrain = result.deterministic.world_static?.terrain
  if (!terrain) {
    return result
  }
  const attach = <S extends { terrain?: string[][] }>(snap: S): S & { terrain: string[][] } => ({
    ...snap,
    terrain: snap.terrain ?? terrain,
  })
  const det = result.deterministic
  return {
    ...result,
    deterministic: {
      ...det,
      snapshots: (det.snapshots ?? []).map(attach),
      final_state: attach(det.final_state),
    },
  }
}