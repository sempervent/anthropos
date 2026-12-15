import { expect, test } from '@playwright/test'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const outDir = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../docs/artifacts/genealogia',
)

test('capture genealogia UI artifacts', async ({ page }) => {
  test.setTimeout(600_000)
  await page.goto('/')
  await page.getByRole('button', { name: 'Load normalized multigen reference' }).click()
  const responsePromise = page.waitForResponse(
    (r) => r.url().includes('/api/v1/experiments/run') && r.request().method() === 'POST',
    { timeout: 600_000 },
  )
  await page.getByRole('button', { name: 'Run experiment' }).click()
  const response = await responsePromise
  expect(response.ok()).toBeTruthy()
  const body = await response.json()
  const size = JSON.stringify(body).length
  expect(size).toBeLessThanOrEqual(10_000_000)
  await expect(page.getByText(/Experiment completed|Population became extinct/)).toBeVisible({
    timeout: 600_000,
  })
  await page.getByRole('button', { name: 'End' }).click()
  await page.waitForFunction(() => {
    const hit = (window as Window & { __anthroposHitTestAtClient?: unknown }).__anthroposHitTestAtClient
    const click = (window as Window & { __anthroposClickAtClient?: unknown }).__anthroposClickAtClient
    return Boolean(hit && click)
  })
  const bodyJson = body as {
    deterministic: {
      life_history: { individuals: Record<string, { id: number; parent_ids: (number | null)[] }> }
      snapshots: { agents: { id: number; alive: boolean }[] }[]
    }
  }
  const lifeIndividuals = bodyJson.deterministic.life_history.individuals
  const snapshots = bodyJson.deterministic.snapshots
  const aliveAtEnd = new Set(
    snapshots[snapshots.length - 1].agents.filter((a) => a.alive).map((a) => a.id),
  )
  const focalCandidates = Object.values(lifeIndividuals)
    .filter((r) => aliveAtEnd.has(r.id) && (r.parent_ids ?? []).some((p) => p !== null))
    .sort((a, b) => a.id - b.id)
  expect(focalCandidates.length).toBeGreaterThan(0)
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
    const click = (
      window as Window & { __anthroposClickAtClient?: (x: number, y: number) => number | null }
    ).__anthroposClickAtClient
    if (!canvas || !hit || !click || !vp?.agents?.length) return null
    const rect = canvas.getBoundingClientRect()
    const tryId = (id: number) => {
      const seeds = vp.agents.filter((a) => a.id === id)
      for (const seed of seeds.length ? seeds : vp.agents) {
        for (let r = 0; r <= 12; r += 2) {
          for (let a = 0; a < 8; a++) {
            const angle = (a * Math.PI) / 4
            const clientX = seed.clientX + Math.cos(angle) * r
            const clientY = seed.clientY + Math.sin(angle) * r
            if (hit(clientX, clientY) === id) {
              click(clientX, clientY)
              return id
            }
          }
        }
      }
      for (let gy = 0.25; gy <= 0.85; gy += 0.06) {
        for (let gx = 0.2; gx <= 0.85; gx += 0.06) {
          const clientX = rect.left + rect.width * gx
          const clientY = rect.top + rect.height * gy
          if (hit(clientX, clientY) === id) {
            click(clientX, clientY)
            return id
          }
        }
      }
      return null
    }
    for (const id of candidates) {
      const found = tryId(id)
      if (found !== null) return found
    }
    return null
  }, focalCandidates.map((r) => r.id))
  expect(pick).not.toBeNull()

  await page.getByRole('button', { name: 'GENEALOGIA' }).click()
  await expect(page.getByRole('heading', { name: 'GENEALOGIA' })).toBeVisible()
  await page.screenshot({ path: path.join(outDir, 'multigen-ancestry-graph.png'), fullPage: true })

  const relativeId = await page.evaluate(() => {
    const texts = [...document.querySelectorAll('.lineage-graph-svg text')]
    const ids = texts.map((t) => t.textContent).filter((t) => t?.startsWith('#'))
    if (ids.length < 2) return null
    return Number(ids[1]!.slice(1))
  })
  expect(relativeId).not.toBeNull()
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
  await page.screenshot({ path: path.join(outDir, 'multigen-selected-relative.png'), fullPage: true })

  await page.locator('.genealogia').getByRole('heading', { name: 'Life history' }).scrollIntoViewIfNeeded()
  await page.screenshot({ path: path.join(outDir, 'multigen-life-timeline.png'), fullPage: true })

  await page.locator('.genealogia').getByRole('heading', { name: 'Founder lineages' }).scrollIntoViewIfNeeded()
  await page.screenshot({ path: path.join(outDir, 'multigen-founder-lineages.png'), fullPage: true })
})