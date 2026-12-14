import type { ExperimentResult, Scenario } from './types'

export async function fetchScenarios(): Promise<Scenario[]> {
  const r = await fetch('/api/v1/scenarios')
  if (!r.ok) throw new Error('Failed to load scenarios')
  return r.json()
}

export type RunParams = {
  scenario: string
  seed: number
  ticks: number
  worldWidth: number
  worldHeight: number
  initialPopulation: number
  resourceAbundance: number
  resourceRegen: number
  cooperationMean: number
  sharingEnabled: boolean
  exchangeEnabled: boolean
}

export async function runExperiment(params: RunParams): Promise<ExperimentResult> {
  const body = {
    scenario: params.scenario,
    seed: params.seed,
    ticks: params.ticks,
    config: {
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
        snapshot_interval: Math.max(1, Math.floor(params.ticks / 100)),
      },
    },
  }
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

function hydrateExperimentPayload(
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