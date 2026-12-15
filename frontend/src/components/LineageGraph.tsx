import { useMemo, useRef, useState } from 'react'
import type { LineageGraphEdge, LineageGraphNode } from '../observatory/lineageIndex'

type Props = {
  nodes: LineageGraphNode[]
  edges: LineageGraphEdge[]
  selectedId: number | null
  onSelect: (id: number) => void
  truncated: boolean
}

const NODE_W = 88
const NODE_H = 36
const GAP_X = 24
const GAP_Y = 56

export function LineageGraph({ nodes, edges, selectedId, onSelect, truncated }: Props) {
  const svgRef = useRef<SVGSVGElement>(null)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const [zoom, setZoom] = useState(1)

  const layout = useMemo(() => {
    const byGen = new Map<number, LineageGraphNode[]>()
    for (const n of nodes) {
      const list = byGen.get(n.generation) ?? []
      list.push(n)
      byGen.set(n.generation, list)
    }
    const gens = [...byGen.keys()].sort((a, b) => a - b)
    const positions = new Map<number, { x: number; y: number }>()
    gens.forEach((g, row) => {
      const rowNodes = byGen.get(g)!.sort((a, b) => a.id - b.id)
      const width = rowNodes.length * (NODE_W + GAP_X)
      rowNodes.forEach((n, i) => {
        positions.set(n.id, {
          x: i * (NODE_W + GAP_X) - width / 2 + NODE_W / 2,
          y: row * (NODE_H + GAP_Y),
        })
      })
    })
    return positions
  }, [nodes])

  const bounds = useMemo(() => {
    let maxX = 200
    let maxY = 200
    for (const p of layout.values()) {
      maxX = Math.max(maxX, Math.abs(p.x) + NODE_W)
      maxY = Math.max(maxY, p.y + NODE_H)
    }
    return { width: maxX * 2 + 80, height: maxY + 80 }
  }, [layout])

  const fit = () => {
    setPan({ x: bounds.width / 2, y: 40 })
    setZoom(1)
  }

  return (
    <div className="lineage-graph-viewport">
      <div className="lineage-graph-tools">
        <button type="button" className="secondary" onClick={() => setZoom((z) => Math.min(2.5, z * 1.15))}>
          Zoom +
        </button>
        <button type="button" className="secondary" onClick={() => setZoom((z) => Math.max(0.5, z / 1.15))}>
          Zoom −
        </button>
        <button type="button" className="secondary" onClick={fit}>
          Fit
        </button>
        {truncated && <span className="warn">Graph truncated — increase depth gradually.</span>}
      </div>
      <svg
        ref={svgRef}
        className="lineage-graph-svg"
        width="100%"
        height={320}
        viewBox={`0 0 ${bounds.width} ${bounds.height}`}
        role="img"
        aria-label="Ancestry graph"
        onPointerDown={(e) => {
          const start = { x: e.clientX - pan.x, y: e.clientY - pan.y }
          const move = (ev: PointerEvent) => setPan({ x: ev.clientX - start.x, y: ev.clientY - start.y })
          const up = () => {
            window.removeEventListener('pointermove', move)
            window.removeEventListener('pointerup', up)
          }
          window.addEventListener('pointermove', move)
          window.addEventListener('pointerup', up)
        }}
      >
        <g transform={`translate(${pan.x} ${pan.y}) scale(${zoom})`}>
          {edges.map((e) => {
            const a = layout.get(e.from)
            const b = layout.get(e.to)
            if (!a || !b) return null
            return (
              <line
                key={`${e.from}-${e.to}`}
                x1={a.x + NODE_W / 2 + bounds.width / 2}
                y1={a.y + NODE_H + bounds.height / 2}
                x2={b.x + NODE_W / 2 + bounds.width / 2}
                y2={b.y + bounds.height / 2}
                stroke="#4a5a52"
                strokeWidth={1.2}
                markerEnd="url(#arrow)"
              />
            )
          })}
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth={6} markerHeight={6} orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="#6a7a72" />
            </marker>
          </defs>
          {nodes.map((n) => {
            const p = layout.get(n.id)
            if (!p) return null
            const x = p.x + bounds.width / 2
            const y = p.y + bounds.height / 2
            const fill =
              n.status === 'alive'
                ? '#2d4a3a'
                : n.status === 'deceased'
                  ? '#3a2d2d'
                  : n.future
                    ? '#2d3540'
                    : '#2a2f34'
            const stroke = n.id === selectedId ? '#e8b86a' : n.role === 'focal' ? '#c9a067' : '#5a6a62'
            return (
              <g key={n.id} transform={`translate(${x}, ${y})`}>
                <rect
                  data-agent-id={n.id}
                  width={NODE_W}
                  height={NODE_H}
                  rx={5}
                  fill={fill}
                  stroke={stroke}
                  strokeWidth={n.id === selectedId ? 2.5 : 1}
                  style={{ cursor: 'pointer' }}
                  onClick={() => onSelect(n.id)}
                />
                <text x={NODE_W / 2} y={14} textAnchor="middle" fill="#d8dde3" fontSize={11}>
                  #{n.id}
                </text>
                <text x={NODE_W / 2} y={27} textAnchor="middle" fill="#9aa3ab" fontSize={9}>
                  g{n.generation}
                  {n.future ? ' · future' : n.status === 'deceased' ? ' · †' : ''}
                </text>
              </g>
            )
          })}
        </g>
      </svg>
    </div>
  )
}