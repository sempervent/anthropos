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
  }
}