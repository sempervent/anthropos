import type { ExperimentResult } from '../types'
import { getLifeHistory, lifeRecord } from './lifeHistory'
import { frameForTick } from './playback'

export type TimelineItem = {
  tick: number
  kind: 'birth' | 'death' | 'maturity' | 'reproduction' | 'interaction' | 'observation' | 'other'
  label: string
  exact: boolean
  frame: number | null
}

export function buildIndividualTimeline(
  experiment: ExperimentResult | null,
  agentId: number | null,
): TimelineItem[] {
  if (!experiment || agentId === null) return []
  const life = getLifeHistory(experiment)
  const rec = life ? lifeRecord(life, agentId) : null
  const events = experiment.deterministic.events ?? []
  const items: TimelineItem[] = []

  if (rec) {
    items.push({
      tick: rec.birth_tick,
      kind: 'birth',
      label: `Birth (tick ${rec.birth_tick}, generation ${rec.generation})`,
      exact: true,
      frame: frameForTick(experiment, rec.birth_tick),
    })
    if (rec.death_tick !== null) {
      items.push({
        tick: rec.death_tick,
        kind: 'death',
        label: `Death (${rec.death_cause ?? 'unknown'}) at tick ${rec.death_tick}`,
        exact: true,
        frame: frameForTick(experiment, rec.death_tick),
      })
    }
  }

  const milestones = (life?.milestones?.[String(agentId)] ?? []) as {
    tick: number
    type: string
    cause?: string
  }[]
  for (const m of milestones) {
    if (m.type === 'birth' || m.type === 'death') continue
    items.push({
      tick: m.tick,
      kind: m.type.includes('repro') ? 'reproduction' : 'other',
      label: `${m.type} @ tick ${m.tick}`,
      exact: true,
      frame: frameForTick(experiment, m.tick),
    })
  }

  for (const ev of events) {
    if (!ev.agent_ids.includes(agentId)) continue
    if (ev.type === 'birth' && ev.agent_ids[0] === agentId) continue
    if (ev.type === 'death' && ev.agent_ids[0] === agentId) continue
    const kind =
      ev.type === 'reproduction_rejected' || ev.type === 'birth'
        ? 'reproduction'
        : ev.type === 'share' || ev.type === 'exchange'
          ? 'interaction'
          : 'other'
    items.push({
      tick: ev.tick,
      kind,
      label: `${ev.type} (tick ${ev.tick})`,
      exact: true,
      frame: frameForTick(experiment, ev.tick),
    })
  }

  items.sort((a, b) => a.tick - b.tick || a.label.localeCompare(b.label))
  return dedupeTimeline(items)
}

function dedupeTimeline(items: TimelineItem[]): TimelineItem[] {
  const seen = new Set<string>()
  const out: TimelineItem[] = []
  for (const item of items) {
    const key = `${item.tick}:${item.kind}:${item.label}`
    if (seen.has(key)) continue
    seen.add(key)
    out.push(item)
  }
  return out
}