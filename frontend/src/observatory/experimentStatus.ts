import type { ExperimentResult } from '../types'

export type StatusPresentation = {
  headline: string
  detail?: string
}

const TERMINATION_LABELS: Record<string, string> = {
  tick_limit: 'Experiment completed',
  extinction: 'Population became extinct',
  population_cap: 'Population limit reached',
}

export function experimentStatus(
  loading: boolean,
  result: ExperimentResult | null,
  error: string | null,
): StatusPresentation {
  if (loading) return { headline: 'Running experiment…' }
  if (error) return { headline: 'Experiment failed', detail: error }
  if (!result) return { headline: 'Ready to run' }
  const term = result.deterministic.termination ?? 'tick_limit'
  const headline = TERMINATION_LABELS[term] ?? 'Experiment completed'
  const requested = (result.deterministic.config as { run?: { ticks?: number } })?.run?.ticks
  const completed = result.deterministic.final_tick
  return {
    headline,
    detail: `Completed ${completed ?? '?'} of ${requested ?? '?'} ticks · seed ${result.deterministic.seed}`,
  }
}