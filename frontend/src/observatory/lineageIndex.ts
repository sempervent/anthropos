import type { ExperimentResult } from '../types'
import { type LifeHistoryRecord, getLifeHistory } from './lifeHistory'

export type LineageIndexes = {
  byId: Map<number, LifeHistoryRecord>
  children: Map<number, number[]>
  byGeneration: Map<number, number[]>
  founders: number[]
  warnings: string[]
  complete: boolean
}

export function buildLineageIndexes(experiment: ExperimentResult | null): LineageIndexes | null {
  const registry = getLifeHistory(experiment)
  if (!registry) return null

  const byId = new Map<number, LifeHistoryRecord>()
  const children = new Map<number, number[]>()
  const byGeneration = new Map<number, number[]>()

  for (const raw of Object.values(registry.individuals)) {
    const rec: LifeHistoryRecord = { ...raw, id: Number(raw.id) }
    byId.set(rec.id, rec)
    const genList = byGeneration.get(rec.generation) ?? []
    genList.push(rec.id)
    byGeneration.set(rec.generation, genList)
  }

  for (const rec of byId.values()) {
    for (const p of rec.parent_ids) {
      if (p === null) continue
      const list = children.get(p) ?? []
      if (!list.includes(rec.id)) list.push(rec.id)
      children.set(p, list)
    }
    for (const list of children.values()) {
      list.sort((a, b) => a - b)
    }
  }

  const founders = [...byId.values()]
    .filter((r) => r.is_founder || r.generation === 0)
    .map((r) => r.id)
    .sort((a, b) => a - b)

  return {
    byId,
    children,
    byGeneration,
    founders,
    warnings: registry.ancestry_warnings ?? [],
    complete: registry.registry_complete,
  }
}

export function descendantIds(
  indexes: LineageIndexes,
  rootId: number,
  maxDepth: number,
): Set<number> {
  const out = new Set<number>()
  const queue: { id: number; depth: number }[] = [{ id: rootId, depth: 0 }]
  while (queue.length) {
    const { id, depth } = queue.shift()!
    if (depth > 0) out.add(id)
    if (depth >= maxDepth) continue
    for (const child of indexes.children.get(id) ?? []) {
      if (!out.has(child)) queue.push({ id: child, depth: depth + 1 })
    }
  }
  return out
}

export function ancestorIds(
  indexes: LineageIndexes,
  rootId: number,
  maxDepth: number,
): Set<number> {
  const out = new Set<number>()
  const queue: { id: number; depth: number }[] = [{ id: rootId, depth: 0 }]
  while (queue.length) {
    const { id, depth } = queue.shift()!
    if (depth > 0) out.add(id)
    if (depth >= maxDepth) continue
    const rec = indexes.byId.get(id)
    if (!rec) continue
    for (const p of rec.parent_ids) {
      if (p === null) continue
      if (indexes.byId.has(p)) queue.push({ id: p, depth: depth + 1 })
    }
  }
  return out
}

export function founderDescendantStats(
  indexes: LineageIndexes,
  founderId: number,
  playbackTick: number,
  historical: boolean,
): {
  uniqueDescendants: number
  livingDescendants: number
  maxGeneration: number
} {
  const desc = collectDescendantsDedup(indexes, founderId)
  let living = 0
  let maxGen = indexes.byId.get(founderId)?.generation ?? 0

  for (const id of desc) {
    const rec = indexes.byId.get(id)
    if (!rec) continue
    if (historical && rec.birth_tick > playbackTick) continue
    if (rec.generation > maxGen) maxGen = rec.generation
    const status =
      rec.birth_tick > playbackTick
        ? 'not_born'
        : rec.death_tick !== null && rec.death_tick <= playbackTick
          ? 'deceased'
          : 'alive'
    if (status === 'alive') living += 1
  }
  const unique = historical
    ? [...desc].filter((id) => (indexes.byId.get(id)?.birth_tick ?? 0) <= playbackTick).length
    : desc.size
  return { uniqueDescendants: unique, livingDescendants: living, maxGeneration: maxGen }
}

function collectDescendantsDedup(indexes: LineageIndexes, rootId: number): Set<number> {
  const out = new Set<number>()
  const stack = [rootId]
  while (stack.length) {
    const id = stack.pop()!
    for (const child of indexes.children.get(id) ?? []) {
      if (!out.has(child)) {
        out.add(child)
        stack.push(child)
      }
    }
  }
  return out
}

export type LineageGraphNode = {
  id: number
  generation: number
  birth_tick: number
  death_tick: number | null
  role: 'focal' | 'ancestor' | 'descendant'
  status: 'alive' | 'deceased' | 'not_born' | 'unknown'
  future: boolean
}

export type LineageGraphEdge = { from: number; to: number }

export function buildBoundedLineageGraph(
  indexes: LineageIndexes,
  focalId: number,
  playbackTick: number,
  mode: 'historical' | 'full',
  ancestorDepth: number,
  descendantDepth: number,
  maxNodes: number,
): { nodes: LineageGraphNode[]; edges: LineageGraphEdge[]; truncated: boolean } {
  const nodeIds = new Set<number>([focalId])
  const anc = ancestorIds(indexes, focalId, ancestorDepth)
  const desc = descendantIds(indexes, focalId, descendantDepth)
  for (const id of anc) nodeIds.add(id)
  for (const id of desc) nodeIds.add(id)

  if (mode === 'historical') {
    for (const id of [...nodeIds]) {
      const rec = indexes.byId.get(id)
      if (rec && rec.birth_tick > playbackTick) nodeIds.delete(id)
    }
  }

  let truncated = false
  if (nodeIds.size > maxNodes) {
    truncated = true
    const keep = new Set<number>([focalId])
    for (const id of [...anc].slice(0, Math.floor(maxNodes / 3))) keep.add(id)
    for (const id of [...desc].slice(0, Math.floor(maxNodes / 3))) keep.add(id)
    for (const id of nodeIds) {
      if (keep.size >= maxNodes) break
      keep.add(id)
    }
    nodeIds.clear()
    for (const id of keep) nodeIds.add(id)
  }

  const nodes: LineageGraphNode[] = []
  for (const id of nodeIds) {
    const rec = indexes.byId.get(id)
    if (!rec) continue
    const future = rec.birth_tick > playbackTick
  const deceased = rec.death_tick !== null && rec.death_tick <= playbackTick
    let status: LineageGraphNode['status'] = 'unknown'
    if (future && mode === 'historical') continue
    if (future) status = 'not_born'
    else if (deceased) status = 'deceased'
    else if (rec.birth_tick <= playbackTick) status = 'alive'

    nodes.push({
      id,
      generation: rec.generation,
      birth_tick: rec.birth_tick,
      death_tick: rec.death_tick,
      role: id === focalId ? 'focal' : anc.has(id) ? 'ancestor' : 'descendant',
      status,
      future,
    })
  }

  const present = new Set(nodes.map((n) => n.id))
  const edges: LineageGraphEdge[] = []
  for (const node of nodes) {
    const rec = indexes.byId.get(node.id)
    if (!rec) continue
    for (const p of rec.parent_ids) {
      if (p !== null && present.has(p) && present.has(node.id)) {
        edges.push({ from: p, to: node.id })
      }
    }
  }
  return { nodes, edges, truncated }
}