import type { AgentSnap } from '../types'

export type DriveMechanismState = 'active' | 'disabled' | 'unknown'

export function driveMechanismState(executedConfig: Record<string, unknown> | null): DriveMechanismState {
  const demography = executedConfig?.demography as { drive?: { enabled?: boolean } } | undefined
  const enabled = demography?.drive?.enabled
  if (enabled === false) return 'disabled'
  if (enabled === true) return 'active'
  return 'unknown'
}

export function driveMax(executedConfig: Record<string, unknown> | null): number {
  const demography = executedConfig?.demography as { drive?: { max_drive?: number } } | undefined
  return demography?.drive?.max_drive ?? 1.0
}

export type DriveReading =
  | { kind: 'value'; value: number }
  | { kind: 'zero'; value: 0 }
  | { kind: 'not_recorded' }
  | { kind: 'mechanism_disabled' }
  | { kind: 'not_applicable'; reason: string }

export function readReproductiveDrive(
  agent: AgentSnap,
  mechanism: DriveMechanismState,
): DriveReading {
  if (mechanism === 'disabled') {
    return { kind: 'mechanism_disabled' }
  }
  if (agent.reproductive_drive === undefined) {
    return { kind: 'not_recorded' }
  }
  if (agent.reproductive_drive === 0) {
    return { kind: 'zero', value: 0 }
  }
  return { kind: 'value', value: agent.reproductive_drive }
}

export function eligibilitySummary(elig: AgentSnap['reproductive_eligibility']): string[] {
  if (!elig) return []
  const issues: string[] = []
  if (elig.reproductive_age === false) issues.push('Not reproductive age')
  if (elig.cooldown_ok === false) issues.push('Reproduction cooldown active')
  if (elig.physiological_ok === false) issues.push('Physiological requirements not met')
  if (elig.food_ok === false) issues.push('Insufficient food margin')
  if (elig.fuel_ok === false) issues.push('Insufficient fuel')
  return issues
}

export function isReproductivelyEligible(elig: AgentSnap['reproductive_eligibility']): boolean | null {
  if (!elig) return null
  return (
    elig.reproductive_age === true &&
    elig.cooldown_ok === true &&
    elig.physiological_ok === true &&
    elig.food_ok === true &&
    elig.fuel_ok === true
  )
}