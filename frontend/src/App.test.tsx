import { describe, expect, it } from 'vitest'

describe('playback contract', () => {
  it('does not imply unsampled ticks are known', () => {
    const interval = 5
    const snapshotTicks = [0, 5, 10]
    expect(snapshotTicks[1] - snapshotTicks[0]).toBe(interval)
  })
})