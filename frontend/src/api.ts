import type { AgentSnap, ExperimentResult, Scenario } from './types'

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
  /** Comma-separated individual IDs (max 8) for pre-run decision tracing. */
  decisionTraceAgents: string
}

function parseDecisionTraceAgents(raw: string): number[] {
  const ids = raw
    .split(/[,;\s]+/)
    .map((part) => Number.parseInt(part.trim(), 10))
    .filter((n) => Number.isFinite(n) && n > 0)
  return [...new Set(ids)].slice(0, 8)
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

export const INTERACTIVE_DEMONSTRATION: Pick<
  RunParams,
  'scenario' | 'respectScenarioPreset' | 'decisionRuleset' | 'ticks' | 'seed' | 'snapshotInterval'
> = {
  scenario: 'interactive_demonstration',
  respectScenarioPreset: true,
  decisionRuleset: 'normalized',
  seed: 7,
  ticks: 120,
  snapshotInterval: 0,
}

export const LEGACY_BASELINE_DEMO: Pick<
  RunParams,
  'scenario' | 'respectScenarioPreset' | 'decisionRuleset' | 'ticks' | 'seed'
> = {
  scenario: 'baseline',
  respectScenarioPreset: true,
  decisionRuleset: 'societas_legacy',
  seed: 42,
  ticks: 120,
}

export const defaultParams: RunParams = {
  ...INTERACTIVE_DEMONSTRATION,
  respectScenarioPreset: true,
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
  decisionTraceAgents: '',
}

function attachTraceAgents(run: Record<string, unknown>, params: RunParams): void {
  const traceIds = parseDecisionTraceAgents(params.decisionTraceAgents)
  if (traceIds.length === 0) return
  run.decision_trace_agents = traceIds
  const exportBlock = (run.export as Record<string, unknown> | undefined) ?? {}
  exportBlock.include_decision_traces = true
  run.export = exportBlock
}

export function buildRunRequestBody(params: RunParams) {
  const effectiveInterval =
    params.snapshotInterval > 0
      ? params.snapshotInterval
      : Math.max(1, Math.floor(params.ticks / 100))

  if (params.respectScenarioPreset) {
    const run: Record<string, unknown> = {
      seed: params.seed,
      ticks: params.ticks,
      export: { detail_level: params.exportDetail },
    }
    // Only override scenario snapshot cadence when the user set an explicit interval.
    if (params.snapshotInterval > 0) {
      run.snapshot_interval = params.snapshotInterval
    }
    attachTraceAgents(run, params)
    return {
      scenario: params.scenario,
      seed: params.seed,
      ticks: params.ticks,
      include_events: true,
      include_snapshots: true,
      config: {
        decision_ruleset: params.decisionRuleset,
        run,
      },
    }
  }

  const run: Record<string, unknown> = {
    seed: params.seed,
    ticks: params.ticks,
    snapshot_interval: effectiveInterval,
    export: { detail_level: params.exportDetail },
  }
  attachTraceAgents(run, params)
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
      run,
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
    try {
      const parsed = JSON.parse(detail) as { detail?: { error_code?: string; message?: string; request_id?: string } }
      const d = parsed.detail
      if (d && typeof d === 'object' && d.message) {
        const code = d.error_code ?? 'error'
        const rid = d.request_id ? ` (ref ${d.request_id})` : ''
        throw new Error(`${code}: ${d.message}${rid}`)
      }
    } catch (e) {
      if (e instanceof Error && e.message.includes(':')) throw e
    }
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
  const catalog =
    (det as { agent_catalog?: Record<string, Record<string, unknown>> }).agent_catalog ?? {}
  const expandAgent = (row: Record<string, unknown>) => {
    const id = Number(row.id)
    const base = catalog[String(id)] ?? catalog[id] ?? {}
    const merged = { ...base, ...row } as AgentSnap & {
      intention_kind?: string
      intention_target?: number
      repro_ineligible?: string[]
    }
    if (!merged.intention && merged.intention_kind) {
      merged.intention = {
        kind: merged.intention_kind,
        target_agent_id: merged.intention_target ?? null,
        started_tick: 0,
        expires_tick: 0,
      }
    }
    if (!merged.reproductive_eligibility && merged.repro_ineligible?.length) {
      merged.reproductive_eligibility = {
        reproductive_age: !merged.repro_ineligible.includes('reproductive_age'),
        cooldown_ok: !merged.repro_ineligible.includes('cooldown_ok'),
        physiological_ok: !merged.repro_ineligible.includes('physiological_ok'),
        food_ok: !merged.repro_ineligible.includes('food_ok'),
        fuel_ok: !merged.repro_ineligible.includes('fuel_ok'),
      }
    }
    return merged
  }
  const expandAgents = <S extends { agents: unknown[] }>(snap: S): S => ({
    ...snap,
    agents: snap.agents.map((row) => expandAgent(row as Record<string, unknown>)) as S['agents'],
  })
  return {
    ...result,
    deterministic: {
      ...det,
      snapshots: (det.snapshots ?? []).map((s) => attach(expandAgents(s))),
      final_state: attach(expandAgents(det.final_state)),
    },
  }
}