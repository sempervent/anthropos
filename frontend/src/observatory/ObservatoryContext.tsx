import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type Dispatch,
  type ReactNode,
  type SetStateAction,
} from 'react'
import { defaultParams, runExperiment, type RunParams } from '../api'
import type { ExperimentResult } from '../types'
import { buildAgentIndex } from './agentIndex'
import { resolveAgentAtTick } from './agentAtTick'
import { analyzeExperimentImport } from './experimentImport'
import { getSnapshots, playbackTick, snapshotAtFrame } from './playback'

export type Perspective = 'mundus' | 'vita' | 'genealogia' | 'societas' | 'historia'

type WorldLayer =
  | 'terrain'
  | 'food'
  | 'fuel'
  | 'density'
  | 'community'
  | 'lineage'
  | 'skill'
  | 'reproduction'
  | 'exchange'
  | 'knowledge'

type ObservatoryState = {
  params: RunParams
  setParams: (p: RunParams) => void
  executedConfig: Record<string, unknown> | null
  result: ExperimentResult | null
  importIssues: { level: string; message: string }[]
  replayable: boolean
  loading: boolean
  error: string | null
  runExperiment: () => Promise<void>
  importExperiment: (json: unknown, bytes: number) => void
  frame: number
  setFrame: Dispatch<SetStateAction<number>>
  playing: boolean
  setPlaying: (p: boolean) => void
  speed: number
  setSpeed: (s: number) => void
  selectedId: number | null
  setSelectedId: (id: number | null) => void
  perspective: Perspective
  setPerspective: (p: Perspective) => void
  layers: Set<WorldLayer>
  toggleLayer: (l: WorldLayer) => void
  followSelection: boolean
  setFollowSelection: (v: boolean) => void
  playbackTick: number
  currentSnapshot: ReturnType<typeof snapshotAtFrame>
  agentPresence: ReturnType<typeof resolveAgentAtTick>
  agentIndex: ReturnType<typeof buildAgentIndex>
  snapshots: ReturnType<typeof getSnapshots>
}

const Ctx = createContext<ObservatoryState | null>(null)

export function ObservatoryProvider({ children }: { children: ReactNode }) {
  const [params, setParams] = useState<RunParams>(defaultParams)
  const [result, setResult] = useState<ExperimentResult | null>(null)
  const [executedConfig, setExecutedConfig] = useState<Record<string, unknown> | null>(null)
  const [importIssues, setImportIssues] = useState<{ level: string; message: string }[]>([])
  const [replayable, setReplayable] = useState(true)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [frame, setFrame] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(1)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [perspective, setPerspective] = useState<Perspective>('mundus')
  const [layers, setLayers] = useState<Set<WorldLayer>>(new Set(['terrain']))
  const [followSelection, setFollowSelection] = useState(false)

  const snapshots = useMemo(() => getSnapshots(result), [result])
  const tick = useMemo(() => playbackTick(result, frame), [result, frame])
  const currentSnapshot = useMemo(() => snapshotAtFrame(result, frame), [result, frame])
  const agentIndex = useMemo(() => (result ? buildAgentIndex(result) : new Map()), [result])
  const agentPresence = useMemo(
    () => resolveAgentAtTick(result, selectedId, tick, agentIndex),
    [result, selectedId, tick, agentIndex],
  )

  const toggleLayer = useCallback((l: WorldLayer) => {
    setLayers((prev) => {
      const next = new Set(prev)
      if (next.has(l)) next.delete(l)
      else next.add(l)
      if (next.size === 0) next.add('terrain')
      return next
    })
  }, [])

  const doRun = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await runExperiment(params)
      setResult(res)
      setExecutedConfig((res.deterministic.config as Record<string, unknown>) ?? null)
      setImportIssues([])
      setReplayable(true)
      setFrame(0)
      setPlaying(false)
      setSelectedId(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setLoading(false)
    }
  }, [params])

  const importExperiment = useCallback((json: unknown, bytes: number) => {
    const analysis = analyzeExperimentImport(json, bytes)
    setImportIssues(analysis.issues)
    setReplayable(analysis.replayable)
    if (analysis.ok && analysis.result) {
      setResult(analysis.result)
      setExecutedConfig((analysis.result.deterministic.config as Record<string, unknown>) ?? null)
      setFrame(0)
      setPlaying(false)
      setSelectedId(null)
      setError(null)
    } else {
      setError(analysis.issues.find((i) => i.level === 'error')?.message ?? 'Import failed')
    }
  }, [])

  const value: ObservatoryState = {
    params,
    setParams,
    executedConfig,
    result,
    importIssues,
    replayable,
    loading,
    error,
    runExperiment: doRun,
    importExperiment,
    frame,
    setFrame,
    playing,
    setPlaying,
    speed,
    setSpeed,
    selectedId,
    setSelectedId,
    perspective,
    setPerspective,
    layers,
    toggleLayer,
    followSelection,
    setFollowSelection,
    playbackTick: tick,
    currentSnapshot,
    agentPresence,
    agentIndex,
    snapshots,
  }

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useObservatory() {
  const v = useContext(Ctx)
  if (!v) throw new Error('useObservatory outside provider')
  return v
}

export type { WorldLayer }