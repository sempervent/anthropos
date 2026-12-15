import { useEffect } from 'react'
import { useObservatory } from '../observatory/ObservatoryContext'
import { playbackTick, replayMeta } from '../observatory/playback'

export function PlaybackBar() {
  const {
    frame,
    setFrame,
    playing,
    setPlaying,
    speed,
    setSpeed,
    snapshots,
    result,
    replayable,
  } = useObservatory()

  const max = Math.max(0, snapshots.length - 1)
  const tick = playbackTick(result, frame)
  const meta = replayMeta(result)
  const ticks = snapshots.map((s) => s.tick)
  const prevGap = frame > 0 ? ticks[frame] - ticks[frame - 1] : null
  const nextGap = frame < max ? ticks[frame + 1] - ticks[frame] : null

  useEffect(() => {
    if (!playing || snapshots.length === 0) return
    const id = window.setInterval(() => {
      setFrame((f) => {
        if (f + 1 > max) {
          setPlaying(false)
          return max
        }
        return f + 1
      })
    }, 400 / speed)
    return () => window.clearInterval(id)
  }, [playing, snapshots.length, speed, max, setFrame, setPlaying])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return
      if (e.code === 'Space') {
        e.preventDefault()
        setPlaying(!playing)
      } else if (e.code === 'ArrowRight') setFrame(Math.min(max, frame + 1))
      else if (e.code === 'ArrowLeft') setFrame(Math.max(0, frame - 1))
      else if (e.code === 'Home') setFrame(0)
      else if (e.code === 'End') setFrame(max)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [frame, max, playing, setFrame, setPlaying])

  const disabled = !replayable || snapshots.length === 0
  const downsampling =
    meta && (meta as { downsampled?: boolean }).downsampled
      ? 'Replay frames were downsampled for delivery.'
      : null
  const frameMeta = meta as {
    delivered_frame_count?: number
    first_observation_tick?: number
    last_observation_tick?: number
    tick_gap_min?: number
    tick_gap_median?: number
    tick_gap_max?: number
    resolution_target_met?: boolean
    target_frame_count?: number
  } | null
  const exportSize = (result?.deterministic as { export_size?: { max_bytes?: number } } | undefined)
    ?.export_size

  return (
    <div className="playback" role="group" aria-label="Playback">
      <button type="button" disabled={disabled || playing} onClick={() => setPlaying(true)}>
        Play
      </button>
      <button type="button" disabled={disabled || !playing} onClick={() => setPlaying(false)}>
        Pause
      </button>
      <button type="button" disabled={disabled} onClick={() => setFrame(0)}>
        Start
      </button>
      <button type="button" disabled={disabled} onClick={() => setFrame(max)}>
        End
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
        Frame {snapshots.length === 0 ? 0 : frame + 1}/{snapshots.length} · tick {tick}
        {prevGap !== null ? ` · −${prevGap}` : ''}
        {nextGap !== null ? ` · +${nextGap}` : ''}
      </span>
      {downsampling && <span className="tick-label replay-note">{downsampling}</span>}
      {frameMeta && snapshots.length > 0 && (
        <span className="tick-label replay-note">
          Observations {frameMeta.delivered_frame_count ?? snapshots.length} · ticks{' '}
          {frameMeta.first_observation_tick ?? ticks[0]}–{frameMeta.last_observation_tick ?? ticks[max]}
          {frameMeta.tick_gap_median != null
            ? ` · gaps min/med/max ${frameMeta.tick_gap_min}/${frameMeta.tick_gap_median}/${frameMeta.tick_gap_max}`
            : ''}
          {frameMeta.resolution_target_met === false
            ? ' · requested replay resolution not fully met'
            : ''}
          {exportSize?.max_bytes ? ` · budget ${exportSize.max_bytes} B` : ''}
        </span>
      )}
    </div>
  )
}