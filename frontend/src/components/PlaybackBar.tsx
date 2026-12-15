import { useEffect } from 'react'
import { useObservatory } from '../observatory/ObservatoryContext'

export function PlaybackBar() {
  const {
    frame,
    setFrame,
    playing,
    setPlaying,
    speed,
    setSpeed,
    snapshots,
    playbackTick,
    result,
    replayable,
  } = useObservatory()

  const max = Math.max(0, snapshots.length - 1)
  const cfg = result?.deterministic.config as { run?: { snapshot_interval?: number } } | undefined
  const interval = cfg?.run?.snapshot_interval ?? 1

  useEffect(() => {
    if (!playing || snapshots.length === 0) return
    const id = window.setInterval(() => {
      setFrame((f) => (f + 1 >= snapshots.length ? max : f + 1))
    }, 400 / speed)
    return () => window.clearInterval(id)
  }, [playing, snapshots.length, speed, max, setFrame])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return
      if (e.code === 'Space') {
        e.preventDefault()
        setPlaying(!playing)
      } else if (e.code === 'ArrowRight') setFrame(Math.min(max, frame + 1))
      else if (e.code === 'ArrowLeft') setFrame(Math.max(0, frame - 1))
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [frame, max, playing, setFrame, setPlaying])

  const disabled = !replayable || snapshots.length === 0

  return (
    <div className="playback" role="group" aria-label="Playback">
      <button type="button" disabled={disabled || playing} onClick={() => setPlaying(true)}>
        Play
      </button>
      <button type="button" disabled={disabled || !playing} onClick={() => setPlaying(false)}>
        Pause
      </button>
      <button type="button" disabled={disabled} onClick={() => setFrame(Math.max(0, frame - 1))}>
        Step −
      </button>
      <button type="button" disabled={disabled} onClick={() => setFrame(Math.min(max, frame + 1))}>
        Step +
      </button>
      <label>
        Speed
        <input
          type="range"
          min={0.5}
          max={4}
          step={0.5}
          value={speed}
          disabled={disabled}
          onChange={(e) => setSpeed(Number(e.target.value))}
        />
      </label>
      <input
        type="range"
        min={0}
        max={max}
        value={frame}
        disabled={disabled}
        onChange={(e) => setFrame(Number(e.target.value))}
      />
      <span className="tick-label">
        Snapshot {frame + 1}/{max + 1} · sim tick {playbackTick} (Δ{interval})
      </span>
    </div>
  )
}