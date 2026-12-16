export type Scenario = { id: string; name: string; description: string }

export type AgentSnap = {
  id: number
  parent_ids: (number | null)[]
  generation: number
  x: number
  y: number
  birth_tick: number
  age: number
  energy: number
  food: number
  fuel: number
  alive: boolean
  death_tick: number | null
  death_cause: string | null
  current_action: string
  dispositions: Record<string, number>
  is_founder?: boolean
  learned_proficiency_fraction?: number
  skills?: Record<string, number>
  relationships?: {
    other_id: number
    familiarity: number
    trust: number
    successful_interactions: number
    failed_interactions: number
  }[]
  knowledge?: {
    resource_type: string
    x: number
    y: number
    confidence: number
    source: string
  }[]
  reproductive_drive?: number
  intention?: {
    kind: string
    target_agent_id: number | null
    started_tick: number
    expires_tick: number
  }
  offspring_count?: number
  developmental_stage?: string
  last_decision_utilities?: { action: string; utility: number }[]
  last_decision_components?: Record<string, unknown>[]
  reproductive_eligibility?: Record<string, boolean | string>
}

export type Snapshot = {
  tick: number
  agents: AgentSnap[]
  terrain: string[][]
  food: number[][]
  fuel: number[][]
  world_food: number
  world_fuel: number
}

export type MetricPoint = {
  tick: number
  population: number
  births_cumulative: number
  deaths_cumulative: number
  world_food_available: number
  world_fuel_available: number
  gini_food_holdings: number | null
  gini_fuel_holdings: number | null
  exchange_success_cumulative: number
  share_events_cumulative: number
}

export type SimulationEvent = {
  tick: number
  seq: number
  type: string
  agent_ids: number[]
  x: number | null
  y: number | null
  data: Record<string, unknown>
}

export type LifeHistoryPayload = {
  schema_version: string
  registry_complete: boolean
  final_tick: number
  individual_count: number
  individuals: Record<
    string,
    {
      id: number
      parent_ids: (number | null)[]
      generation: number
      birth_tick: number
      death_tick: number | null
      death_cause: string | null
      is_founder: boolean
      offspring_count: number
    }
  >
  milestones: Record<string, { tick: number; type: string; cause?: string }[]>
  ancestry_warnings: string[]
}

export type ExperimentResult = {
  deterministic: {
    seed: number
    termination: string
    final_tick: number
    config: Record<string, unknown>
    metrics: {
      points: MetricPoint[]
      final: MetricPoint
    }
    snapshots: Snapshot[]
    events: SimulationEvent[]
    final_state: Snapshot
    life_history?: LifeHistoryPayload
    agent_catalog?: Record<string, Record<string, unknown>>
  }
}