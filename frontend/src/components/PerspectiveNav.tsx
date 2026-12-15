import type { Perspective } from '../observatory/ObservatoryContext'
import { useObservatory } from '../observatory/ObservatoryContext'

const ITEMS: { id: Perspective; title: string; subtitle: string }[] = [
  { id: 'mundus', title: 'MUNDUS', subtitle: 'World' },
  { id: 'vita', title: 'VITA', subtitle: 'Demographics' },
  { id: 'genealogia', title: 'GENEALOGIA', subtitle: 'Lineage' },
  { id: 'societas', title: 'SOCIETAS', subtitle: 'Relationships' },
  { id: 'historia', title: 'HISTORIA', subtitle: 'Chronicle' },
]

export function PerspectiveNav() {
  const { perspective, setPerspective } = useObservatory()
  return (
    <nav className="perspectives" aria-label="Observatory perspectives">
      {ITEMS.map((item) => (
        <button
          key={item.id}
          type="button"
          className={perspective === item.id ? 'active' : ''}
          onClick={() => setPerspective(item.id)}
        >
          <span className="perspective-title">{item.title}</span>
          <span className="perspective-sub">{item.subtitle}</span>
        </button>
      ))}
    </nav>
  )
}