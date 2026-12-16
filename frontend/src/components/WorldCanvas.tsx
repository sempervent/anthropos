import { useCallback, useEffect, useRef, useState } from 'react'
import type { AgentSnap, Snapshot } from '../types'
import type { WorldLayer } from '../observatory/ObservatoryContext'
import {
  CANVAS_INTRINSIC,
  clientToWorld,
  fitWorldToCanvas,
  type CanvasView,
  worldToCanvas,
  zoomAtCanvasPoint,
  clientToCanvas,
  getCanvasMetrics,
} from '../observatory/canvasTransform'

const TERRAIN_COLORS: Record<string, string> = {
  grassland: '#2a3d2e',
  forest: '#1f3328',
  rocky: '#3a3835',
  water: '#1a2a3d',
}

const DRAG_THRESHOLD_PX = 5

type Props = {
  snapshot: Snapshot | null
  selectedId: number | null
  onSelect: (id: number | null) => void
  layers: Set<WorldLayer>
  highlightBirthCoords?: { x: number; y: number }[]
  movementTrail?: { x: number; y: number; tick: number }[]
  followSelection?: boolean
  actionHighlight?: boolean
}

const ACTION_COLORS: Record<string, string> = {
  move: '#6fcf97',
  rest: '#8a9ba8',
  gather_food: '#48c46e',
  gather_fuel: '#c48a48',
  share: '#6eb5ff',
  exchange: '#9d8cff',
  cooperative_gather: '#5cc9b8',
  transmit_knowledge: '#d4a5ff',
  reproduce: '#f472b6',
}

export function WorldCanvas({
  snapshot,
  selectedId,
  onSelect,
  layers,
  highlightBirthCoords = [],
  movementTrail = [],
  followSelection = false,
  actionHighlight = false,
}: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const wrapRef = useRef<HTMLDivElement>(null)
  const [view, setView] = useState<CanvasView>({ scale: 8, offsetX: 20, offsetY: 20 })
  const [hoverId, setHoverId] = useState<number | null>(null)
  const [cursor, setCursor] = useState<string>('grab')
  const [tooltip, setTooltip] = useState<{ x: number; y: number; text: string } | null>(null)

  const pointerDown = useRef(false)
  const dragging = useRef(false)
  const panning = useRef(false)
  const lastPointer = useRef({ x: 0, y: 0 })
  const downPointer = useRef({ x: 0, y: 0 })
  const captureId = useRef<number | null>(null)
  const manualNav = useRef(false)
  const hoverAgentId = useRef<number | null>(null)

  const worldSize = snapshot?.terrain?.[0]?.length ?? 0
  const worldHeight = snapshot?.terrain?.length ?? 0

  useEffect(() => {
    if (!snapshot?.terrain?.length || manualNav.current) return
    const canvas = canvasRef.current
    if (!canvas) return
    setView(fitWorldToCanvas(worldSize, worldHeight, canvas.width, canvas.height))
  }, [snapshot?.terrain, worldSize, worldHeight])

  useEffect(() => {
    if (!followSelection || manualNav.current || !snapshot || selectedId === null) return
    const agent = snapshot.agents.find((a) => a.alive && a.id === selectedId)
    const canvas = canvasRef.current
    if (!agent || !canvas) return
    const center = worldToCanvas(agent.x, agent.y, view)
    setView((v) => ({
      ...v,
      offsetX: v.offsetX + (canvas.width / 2 - center.x),
      offsetY: v.offsetY + (canvas.height / 2 - center.y),
    }))
  }, [followSelection, snapshot?.tick, selectedId])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || !snapshot) return
    const rect = canvas.getBoundingClientRect()
    const { scaleX, scaleY } = getCanvasMetrics(canvas)
    const agents = snapshot.agents
      .filter((a) => a.alive)
      .map((a) => {
        const c = worldToCanvas(a.x + 0.5, a.y + 0.5, view)
        return {
          id: a.id,
          clientX: rect.left + c.x / scaleX,
          clientY: rect.top + c.y / scaleY,
        }
      })
    ;(
      window as Window & {
        __anthroposViewport?: { tick: number; agents: typeof agents; version: number }
      }
    ).__anthroposViewport = { tick: snapshot.tick, agents, version: 1 }
  }, [snapshot, view])

  const hitTestAgent = useCallback(
    (clientX: number, clientY: number): AgentSnap | null => {
      const canvas = canvasRef.current
      if (!canvas || !snapshot) return null
      const world = clientToWorld(clientX, clientY, canvas, view)
      const { scaleX, scaleY } = (() => {
        const rect = canvas.getBoundingClientRect()
        return { scaleX: canvas.width / rect.width, scaleY: canvas.height / rect.height }
      })()
      const screenScale = view.scale * Math.min(scaleX, scaleY)
      const radiusWorld = Math.max(0.4, 10 / screenScale)

      let best: { agent: AgentSnap; d2: number } | null = null
      for (const agent of snapshot.agents) {
        if (!agent.alive) continue
        const cx = agent.x + 0.5
        const cy = agent.y + 0.5
        const dx = world.x - cx
        const dy = world.y - cy
        const d2 = dx * dx + dy * dy
        if (d2 > radiusWorld * radiusWorld) continue
        if (!best || d2 < best.d2 || (d2 === best.d2 && agent.id < best.agent.id)) {
          best = { agent, d2 }
        }
      }
      return best?.agent ?? null
    },
    [snapshot, view],
  )

  useEffect(() => {
    const canvas = canvasRef.current
    type AnthroposWindow = Window & {
      __anthroposHitTestAtClient?: (clientX: number, clientY: number) => number | null
      __anthroposClickAtClient?: (clientX: number, clientY: number) => number | null
    }
    const w = window as AnthroposWindow
    w.__anthroposHitTestAtClient = (clientX, clientY) => hitTestAgent(clientX, clientY)?.id ?? null
    w.__anthroposClickAtClient = (clientX, clientY) => {
      if (!canvas) return null
      const base = {
        bubbles: true,
        cancelable: true,
        clientX,
        clientY,
        pointerId: 1,
        pointerType: 'mouse' as const,
        isPrimary: true,
      }
      canvas.dispatchEvent(new PointerEvent('pointerdown', { ...base, buttons: 1 }))
      canvas.dispatchEvent(new PointerEvent('pointerup', { ...base, buttons: 0 }))
      return hitTestAgent(clientX, clientY)?.id ?? null
    }
    return () => {
      delete w.__anthroposHitTestAtClient
      delete w.__anthroposClickAtClient
    }
  }, [hitTestAgent])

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

    const baseTerrain = layers.has('terrain') || (!layers.has('food') && !layers.has('fuel'))

    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const px = offsetX + x * scale
        const py = offsetY + y * scale
        let color = TERRAIN_COLORS[snapshot.terrain[y][x]] ?? '#222'
        if (baseTerrain && layers.has('terrain')) {
          color = TERRAIN_COLORS[snapshot.terrain[y][x]] ?? '#222'
        }
        if (layers.has('food') && snapshot.food?.[y]) {
          const t = snapshot.food[y][x] / 60
          color = `rgba(72, 140, 90, ${Math.min(1, 0.25 + t)})`
        }
        if (layers.has('fuel') && snapshot.fuel?.[y]) {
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
      let fill = '#6fcf97'
      if (actionHighlight && agent.current_action) {
        fill = ACTION_COLORS[agent.current_action] ?? fill
      }
      if (agent.id === selectedId) fill = '#e8b86a'
      else if (agent.id === hoverId) fill = '#9ad4ff'
      ctx.beginPath()
      ctx.fillStyle = fill
      ctx.arc(cx, cy, Math.max(2, scale / 3), 0, Math.PI * 2)
      ctx.fill()
      if (agent.id === selectedId || agent.id === hoverId) {
        ctx.strokeStyle = agent.id === selectedId ? '#f5e6c8' : '#d0e8ff'
        ctx.lineWidth = 2
        ctx.stroke()
      }
    }
  }, [snapshot, selectedId, hoverId, layers, view, highlightBirthCoords, movementTrail, actionHighlight])

  const resetInteraction = () => {
    pointerDown.current = false
    dragging.current = false
    panning.current = false
    captureId.current = null
  }

  return (
    <div className="world-canvas-wrap" ref={wrapRef}>
      <div className="world-canvas-toolbar">
        <button
          type="button"
          onClick={() => {
            const canvas = canvasRef.current
            if (!canvas || !worldSize) return
            manualNav.current = false
            setView(fitWorldToCanvas(worldSize, worldHeight, canvas.width, canvas.height))
          }}
        >
          Fit world
        </button>
        <button
          type="button"
          onClick={() => {
            manualNav.current = false
            setView({ scale: 8, offsetX: 20, offsetY: 20 })
          }}
        >
          Reset view
        </button>
      </div>
      <canvas
        ref={canvasRef}
        width={CANVAS_INTRINSIC.width}
        height={CANVAS_INTRINSIC.height}
        className="world-canvas"
        style={{ cursor }}
        onWheel={(e) => {
          e.preventDefault()
          manualNav.current = true
          const canvas = canvasRef.current
          if (!canvas) return
          const p = clientToCanvas(e.clientX, e.clientY, canvas)
          const factor = e.deltaY > 0 ? 0.9 : 1.1
          setView((v) => zoomAtCanvasPoint(v, p.x, p.y, factor))
        }}
        onPointerDown={(e) => {
          const canvas = canvasRef.current
          if (!canvas) return
          canvas.setPointerCapture(e.pointerId)
          captureId.current = e.pointerId
          pointerDown.current = true
          dragging.current = false
          panning.current = false
          lastPointer.current = { x: e.clientX, y: e.clientY }
          downPointer.current = { x: e.clientX, y: e.clientY }
          const hit = hitTestAgent(e.clientX, e.clientY)
          hoverAgentId.current = hit?.id ?? null
        }}
        onPointerUp={(e) => {
          const canvas = canvasRef.current
          if (canvas && captureId.current === e.pointerId) {
            canvas.releasePointerCapture(e.pointerId)
          }
          if (!dragging.current && pointerDown.current) {
            const hit = hitTestAgent(e.clientX, e.clientY)
            if (hit) onSelect(hit.id)
            else if (!hoverAgentId.current) onSelect(null)
          }
          resetInteraction()
          setCursor('grab')
        }}
        onPointerCancel={() => {
          resetInteraction()
          setCursor('grab')
        }}
        onPointerLeave={() => {
          if (!pointerDown.current) {
            setHoverId(null)
            setTooltip(null)
            setCursor('grab')
          }
        }}
        onPointerMove={(e) => {
          const canvas = canvasRef.current
          if (!canvas) return

          if (pointerDown.current) {
            const dx = e.clientX - downPointer.current.x
            const dy = e.clientY - downPointer.current.y
            if (!dragging.current && Math.hypot(dx, dy) >= DRAG_THRESHOLD_PX) {
              if (hoverAgentId.current === null) {
                dragging.current = true
                panning.current = true
                manualNav.current = true
              } else {
                dragging.current = true
              }
            }
            if (panning.current) {
              const mdx = e.clientX - lastPointer.current.x
              const mdy = e.clientY - lastPointer.current.y
              lastPointer.current = { x: e.clientX, y: e.clientY }
              setView((v) => ({ ...v, offsetX: v.offsetX + mdx, offsetY: v.offsetY + mdy }))
              setCursor('grabbing')
              return
            }
          }

          const hit = hitTestAgent(e.clientX, e.clientY)
          if (hit) {
            setHoverId(hit.id)
            setCursor('pointer')
            const rect = canvas.getBoundingClientRect()
            setTooltip({
              x: e.clientX - rect.left,
              y: e.clientY - rect.top,
              text: `#${hit.id} · gen ${hit.generation} · ${hit.current_action} · E ${hit.energy.toFixed(0)}`,
            })
          } else {
            setHoverId(null)
            setTooltip(null)
            setCursor(pointerDown.current && panning.current ? 'grabbing' : 'grab')
          }
        }}
      />
      {tooltip && (
        <div
          className="world-canvas-tooltip"
          style={{ left: tooltip.x + 12, top: tooltip.y + 12 }}
          role="tooltip"
        >
          {tooltip.text}
        </div>
      )}
    </div>
  )
}