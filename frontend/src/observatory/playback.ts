import type { ExperimentResult, Snapshot } from '../types'

function fillResourceGrids(snapshots: Snapshot[]): Snapshot[] {
  let food: number[][] | undefined
  let fuel: number[][] | undefined
  return snapshots.map((s) => {
    if (s.food?.length) food = s.food
    if (s.fuel?.length) fuel = s.fuel
    return {
      ...s,
      food: s.food ?? food ?? s.food,
      fuel: s.fuel ?? fuel ?? s.fuel,
    }
  })
}

export function getSnapshots(experiment: ExperimentResult | null): Snapshot[] {
  const raw = experiment?.deterministic.snapshots ?? []
  if (raw.length === 0) return []
  return fillResourceGrids(raw)
}

export function snapshotAtFrame(experiment: ExperimentResult | null, frame: number): Snapshot | null {
  const snapshots = getSnapshots(experiment)
  if (frame < 0 || frame >= snapshots.length) return null
  return snapshots[frame] ?? null
}

export function playbackTick(experiment: ExperimentResult | null, frame: number): number {
  return snapshotAtFrame(experiment, frame)?.tick ?? 0
}

export function frameForTick(experiment: ExperimentResult | null, tick: number): number | null {
  const snapshots = getSnapshots(experiment)
  let best = -1
  for (let i = 0; i < snapshots.length; i++) {
    if (snapshots[i].tick <= tick) best = i
    else break
  }
  return best >= 0 ? best : null
}

export function snapshotTickList(experiment: ExperimentResult | null): number[] {
  return getSnapshots(experiment).map((s) => s.tick)
}

export function replayMeta(experiment: ExperimentResult | null): Record<string, unknown> | null {
  const det = experiment?.deterministic as { replay?: Record<string, unknown> } | undefined
  return det?.replay ?? null
}