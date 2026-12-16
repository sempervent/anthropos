import { expect, test } from '@playwright/test'

test('canvas selection and genealogia relative navigation', async ({ page }) => {
  test.setTimeout(240_000)

  await page.goto('/')
  await page.getByRole('button', { name: 'Quick demonstration preset' }).click()
  const responsePromise = page.waitForResponse(
    (r) => r.url().includes('/api/v1/experiments/run') && r.request().method() === 'POST',
  )
  await page.getByRole('button', { name: 'Run experiment' }).click()
  const response = await responsePromise
  expect(response.ok()).toBeTruthy()
  const body = await response.json()
  const lifeIndividuals = body.deterministic?.life_history?.individuals as
    | Record<string, { id: number; parent_ids: (number | null)[] }>
    | undefined
  const snapshots = body.deterministic?.snapshots as { agents: { id: number; alive: boolean }[] }[]
  expect(lifeIndividuals).toBeTruthy()
  expect(snapshots?.length).toBeGreaterThan(0)
  const aliveAtEnd = new Set(
    snapshots![snapshots!.length - 1].agents.filter((a) => a.alive).map((a) => a.id),
  )
  const focalCandidates = Object.values(lifeIndividuals!)
    .filter((r) => aliveAtEnd.has(r.id) && (r.parent_ids ?? []).some((p) => p !== null))
    .sort((a, b) => a.id - b.id)
  expect(focalCandidates.length).toBeGreaterThan(0)

  await expect(page.getByText(/Experiment completed|Population became extinct/)).toBeVisible({
    timeout: 120_000,
  })
  await page.getByRole('button', { name: 'End' }).click()
  await expect(page.getByText(/tick 1\d\d|tick 120/)).toBeVisible({ timeout: 15_000 })

  await page.waitForFunction(() => {
    const hit = (window as Window & { __anthroposHitTestAtClient?: unknown }).__anthroposHitTestAtClient
    return Boolean(hit)
  })

  const pick = await page.evaluate((candidates) => {
    const canvas = document.querySelector('.world-canvas') as HTMLCanvasElement | null
    const vp = (
      window as Window & {
        __anthroposViewport?: { agents: { id: number; clientX: number; clientY: number }[] }
        __anthroposHitTestAtClient?: (x: number, y: number) => number | null
      }
    ).__anthroposViewport
    const hit = (
      window as Window & { __anthroposHitTestAtClient?: (x: number, y: number) => number | null }
    ).__anthroposHitTestAtClient
    if (!canvas || !hit || !vp?.agents?.length) return null
    const rect = canvas.getBoundingClientRect()
    const tryId = (id: number) => {
      const seeds = vp!.agents.filter((a) => a.id === id)
      for (const seed of seeds.length ? seeds : vp!.agents) {
        for (let r = 0; r <= 12; r += 2) {
          for (let a = 0; a < 8; a++) {
            const angle = (a * Math.PI) / 4
            const clientX = seed.clientX + Math.cos(angle) * r
            const clientY = seed.clientY + Math.sin(angle) * r
            if (hit(clientX, clientY) === id) {
              return { id, clientX, clientY }
            }
          }
        }
      }
      for (let gy = 0.25; gy <= 0.85; gy += 0.06) {
        for (let gx = 0.2; gx <= 0.85; gx += 0.06) {
          const clientX = rect.left + rect.width * gx
          const clientY = rect.top + rect.height * gy
          if (hit(clientX, clientY) === id) {
            return { id, clientX, clientY }
          }
        }
      }
      return null
    }
    for (const id of candidates) {
      const found = tryId(id)
      if (found) return found
    }
    return null
  }, focalCandidates.map((r) => r.id))
  expect(pick).not.toBeNull()
  if (!pick) return
  const targetId = pick.id
  const focal = focalCandidates.find((r) => r.id === targetId)!
  const relativeId = (focal.parent_ids ?? []).find((p): p is number => p !== null)
  expect(relativeId).toBeTruthy()

  await page.mouse.move(pick.clientX, pick.clientY)
  const selected = await page.evaluate(({ clientX, clientY }) => {
    const click = (
      window as Window & { __anthroposClickAtClient?: (x: number, y: number) => number | null }
    ).__anthroposClickAtClient
    return click?.(clientX, clientY) ?? null
  }, pick)
  expect(selected).toBe(targetId)
  if (!relativeId) return
  await expect(page.getByRole('heading', { name: new RegExp(`Individual #${targetId}`) })).toBeVisible({
    timeout: 15_000,
  })

  await page.getByRole('button', { name: 'GENEALOGIA' }).click()
  await expect(page.getByRole('heading', { name: 'GENEALOGIA' })).toBeVisible()

  await expect(
    page.locator('.lineage-graph-svg').getByText(`#${relativeId}`, { exact: true }),
  ).toBeVisible({ timeout: 15_000 })
  const graphClicked = await page.evaluate((rid) => {
    for (const g of document.querySelectorAll('.lineage-graph-svg g')) {
      const label = g.querySelector('text')?.textContent
      if (label !== `#${rid}`) continue
      const rect = g.querySelector('rect')
      if (!rect) continue
      rect.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }))
      return true
    }
    return false
  }, relativeId)
  expect(graphClicked).toBe(true)
  await expect(page.getByRole('heading', { name: new RegExp(`Individual #${relativeId}`) })).toBeVisible({
    timeout: 15_000,
  })
})