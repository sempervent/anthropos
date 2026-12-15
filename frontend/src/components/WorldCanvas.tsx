import { useEffect, useRef, useState } from 'react'
import type { Snapshot } from '../types'
import type { WorldLayer } from '../observatory/ObservatoryContext'

const TERRAIN_COLORS: Record<string, string> = {
  grassland: '#2a3d2e',
  forest: '#1f3328',
  rocky: '#3a3835',
  water: '#1a2a3d',
}

type Props = {
  snapshot: Snapshot | null
  selectedId: number | null
  onSelect: (id: number | null) => void
  layers: Set<WorldLayer>
  highlightBirthCoords?: { x: number; y: number }[]
  movementTrail?: { x: number; y: number; tick: number }[]
  followSelection?: boolean
}

export function WorldCanvas({
  snapshot,
  selectedId,
  onSelect,
  layers,
  highlightBirthCoords = [],
  movementTrail = [],
  followSelection = false,
}: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [view, setView] = useState({ scale: 8, offsetX: 20, offsetY: 20 })
  const dragging = useRef(false)
  const last = useRef({ x: 0, y: 0 })
  const terrainCache = useRef<ImageData | null>(null)
  const terrainKey = useRef('')

  useEffect(() => {
    if (!followSelection || !snapshot || selectedId === null) return
    const agent = snapshot.agents.find((a) => a.id === selectedId)
    if (!agent) return
    const scale = view.scale
    const cx = 490
    const cy = 280
    setView((v) => ({
      ...v,
      offsetX: cx - agent.x * scale,
      offsetY: cy - agent.y * scale,
    }))
  }, [followSelection, snapshot, selectedId, view.scale])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || !snapshot?.terrain?.length) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    const { scale, offsetX, offsetY } = view
    const w = snapshot.terrain[0]?.length ?? 0
    const h = snapshot.terrain.length
    const key = `${w}x${h}-${snapshot.tick}`
    if (terrainKey.current !== key) {
      terrainCache.current = null
      terrainKey.current = key
    }

    const density: number[][] = Array.from({ length: h }, () => Array(w).fill(0))
    for (const a of snapshot.agents) {
      if (a.alive) density[a.y][a.x] += 1
    }
    const maxDensity = Math.max(1, ...density.flat())

    ctx.fillStyle = '#0d0f10'
    ctx.fillRect(0, 0, canvas.width, canvas.height)

    const baseTerrain = layers.has('terrain') || (!layers.has('food') && !layers.has('fuel'))

    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const px = offsetX + x * scale
        const py = offsetY + y * scale
        let color = TERRAIN_COLORS[snapshot.terrain[y][x]] ?? '#222'
        if (baseTerrain && layers.has('terrain')) {
          color = TERRAIN_COLORS[snapshot.terrain[y][x]] ?? '#222'
        }
        if (layers.has('food')) {
          const t = snapshot.food[y][x] / 60
          color = `rgba(72, 140, 90, ${Math.min(1, 0.25 + t)})`
        }
        if (layers.has('fuel')) {
          const t = snapshot.fuel[y][x] / 60
          color = `rgba(180, 120, 60, ${Math.min(1, 0.25 + t)})`
        }
        if (layers.has('density')) {
          const t = density[y][x] / maxDensity
          color = `rgba(90, 160, 220, ${t})`
        }
        if (layers.has('lineage')) {
          const hasYoung = snapshot.agents.some(
            (a) => a.alive && a.x === x && a.y === y && a.generation > 0,
          )
          if (hasYoung) color = 'rgba(200, 140, 255, 0.45)'
        }
        if (layers.has('skill')) {
          const skilled = snapshot.agents.some(
            (a) => a.alive && a.x === x && a.y === y && (a.learned_proficiency_fraction ?? 0) > 0.2,
          )
          if (skilled) color = 'rgba(120, 200, 255, 0.4)'
        }
        if (layers.has('reproduction')) {
          const birth = highlightBirthCoords.some((b) => b.x === x && b.y === y)
          if (birth) color = 'rgba(230, 90, 150, 0.85)'
        }
        ctx.fillStyle = color
        ctx.fillRect(px, py, scale - 1, scale - 1)
      }
    }

    if (movementTrail.length > 1) {
      ctx.strokeStyle = 'rgba(232, 184, 106, 0.55)'
      ctx.lineWidth = 1
      ctx.beginPath()
      movementTrail.forEach((pt, i) => {
        const cx = offsetX + pt.x * scale + scale / 2
        const cy = offsetY + pt.y * scale + scale / 2
        if (i === 0) ctx.moveTo(cx, cy)
        else ctx.lineTo(cx, cy)
      })
      ctx.stroke()
    }

    for (const agent of snapshot.agents) {
      if (!agent.alive) continue
      const cx = offsetX + agent.x * scale + scale / 2
      const cy = offsetY + agent.y * scale + scale / 2
      ctx.beginPath()
      if (layers.has('reproduction') && agent.current_action === 'reproduce') {
        ctx.fillStyle = '#f472b6'
      } else {
        ctx.fillStyle = agent.id === selectedId ? '#e8b86a' : '#6fcf97'
      }
      ctx.arc(cx, cy, Math.max(2, scale / 3), 0, Math.PI * 2)
      ctx.fill()
      if (agent.id === selectedId) {
        ctx.strokeStyle = '#f5e6c8'
        ctx.lineWidth = 2
        ctx.stroke()
      }
    }
  }, [snapshot, selectedId, layers, view, highlightBirthCoords, movementTrail])

  const handlePointer = (clientX: number, clientY: number) => {
    if (!snapshot || !canvasRef.current) return
    const rect = canvasRef.current.getBoundingClientRect()
    const { scale, offsetX, offsetY } = view
    const x = Math.floor((clientX - rect.left - offsetX) / scale)
    const y = Math.floor((clientY - rect.top - offsetY) / scale)
    const hit = snapshot.agents.find((a) => a.alive && a.x === x && a.y === y)
    onSelect(hit?.id ?? null)
  }

  return (
    <canvas
      ref={canvasRef}
      width={980}
      height={560}
      className="world-canvas"
      onClick={(e) => handlePointer(e.clientX, e.clientY)}
      onWheel={(e) => {
        e.preventDefault()
        setView((v) => ({
          ...v,
          scale: Math.min(20, Math.max(3, v.scale - e.deltaY * 0.01)),
        }))
      }}
      onPointerDown={(e) => {
        dragging.current = true
        last.current = { x: e.clientX, y: e.clientY }
      }}
      onPointerUp={() => {
        dragging.current = false
      }}
      onPointerMove={(e) => {
        if (!dragging.current) return
        const dx = e.clientX - last.current.x
        const dy = e.clientY - last.current.y
        last.current = { x: e.clientX, y: e.clientY }
        setView((v) => ({ ...v, offsetX: v.offsetX + dx, offsetY: v.offsetY + dy }))
      }}
    />
  )
}