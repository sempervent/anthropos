import { useEffect, useRef, useState } from 'react'
import type { Snapshot } from '../types'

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
  layer: 'terrain' | 'food' | 'fuel' | 'density' | 'reproduction' | 'lineage'
  highlightBirthCoords?: { x: number; y: number }[]
}

export function WorldCanvas({
  snapshot,
  selectedId,
  onSelect,
  layer,
  highlightBirthCoords = [],
}: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [view, setView] = useState({ scale: 8, offsetX: 20, offsetY: 20 })
  const dragging = useRef(false)
  const last = useRef({ x: 0, y: 0 })

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || !snapshot?.terrain?.length) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    const { scale, offsetX, offsetY } = view
    const w = snapshot.terrain[0]?.length ?? 0
    const h = snapshot.terrain.length
    const density: number[][] = Array.from({ length: h }, () => Array(w).fill(0))
    for (const a of snapshot.agents) {
      if (a.alive) density[a.y][a.x] += 1
    }
    const maxDensity = Math.max(1, ...density.flat())

    ctx.fillStyle = '#0d0f10'
    ctx.fillRect(0, 0, canvas.width, canvas.height)

    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const px = offsetX + x * scale
        const py = offsetY + y * scale
        let color = TERRAIN_COLORS[snapshot.terrain[y][x]] ?? '#222'
        if (layer === 'food') {
          const t = snapshot.food[y][x] / 60
          color = `rgba(72, 140, 90, ${Math.min(1, t)})`
        } else if (layer === 'fuel') {
          const t = snapshot.fuel[y][x] / 60
          color = `rgba(180, 120, 60, ${Math.min(1, t)})`
        } else if (layer === 'density') {
          const t = density[y][x] / maxDensity
          color = `rgba(90, 160, 220, ${t})`
        } else if (layer === 'reproduction') {
          const birth = highlightBirthCoords.some((b) => b.x === x && b.y === y)
          color = birth ? 'rgba(230, 90, 150, 0.85)' : color
        } else if (layer === 'lineage') {
          const hasYoung = snapshot.agents.some(
            (a) => a.alive && a.x === x && a.y === y && a.generation > 0,
          )
          color = hasYoung ? 'rgba(200, 140, 255, 0.45)' : color
        }
        ctx.fillStyle = color
        ctx.fillRect(px, py, scale - 1, scale - 1)
      }
    }

    for (const agent of snapshot.agents) {
      if (!agent.alive) continue
      const cx = offsetX + agent.x * scale + scale / 2
      const cy = offsetY + agent.y * scale + scale / 2
      ctx.beginPath()
      if (layer === 'reproduction' && agent.current_action === 'reproduce') {
        ctx.fillStyle = '#f472b6'
      } else {
        ctx.fillStyle = agent.id === selectedId ? '#e8b86a' : '#6fcf97'
      }
      ctx.arc(cx, cy, Math.max(2, scale / 3), 0, Math.PI * 2)
      ctx.fill()
    }
  }, [snapshot, selectedId, layer, view, highlightBirthCoords])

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