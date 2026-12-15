import type { ExperimentResult, Snapshot } from '../types'

export function getSnapshots(experiment: ExperimentResult | null): Snapshot[] {
  return experiment?.deterministic.snapshots ?? []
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