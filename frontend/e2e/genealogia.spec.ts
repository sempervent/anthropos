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
  await expect(page.getByText(/Experiment completed|Population became extinct/)).toBeVisible({
    timeout: 120_000,
  })
  await page.waitForFunction(() => {
    const vp = (window as Window & { __anthroposViewport?: { agents: unknown[] } }).__anthroposViewport
    const hit = (window as Window & { __anthroposHitTestAtClient?: unknown }).__anthroposHitTestAtClient
    return Boolean(vp?.agents?.length && hit)
  })

  const pick = await page.evaluate(() => {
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
    if (!canvas || !hit) return null
    if (vp?.agents?.length) {
      for (const agent of vp.agents) {
        if (hit(agent.clientX, agent.clientY) === agent.id) {
          return { id: agent.id, clientX: agent.clientX, clientY: agent.clientY }
        }
      }
    }
    const rect = canvas.getBoundingClientRect()
    for (let gy = 0.25; gy <= 0.85; gy += 0.08) {
      for (let gx = 0.2; gx <= 0.85; gx += 0.08) {
        const clientX = rect.left + rect.width * gx
        const clientY = rect.top + rect.height * gy
        const id = hit(clientX, clientY)
        if (id !== null) return { id, clientX, clientY }
      }
    }
    return null
  })
  expect(pick).not.toBeNull()
  if (!pick) return

  await page.mouse.click(pick.clientX, pick.clientY)
  await expect(page.getByRole('heading', { name: new RegExp(`Individual #${pick.id}`) })).toBeVisible({
    timeout: 15_000,
  })

  await page.getByRole('button', { name: 'GENEALOGIA' }).click()
  await expect(page.getByRole('heading', { name: 'GENEALOGIA' })).toBeVisible()

  const relative = page.locator(`.lineage-graph-svg rect[data-agent-id]:not([data-agent-id="${pick.id}"])`).first()
  await expect(relative).toBeVisible({ timeout: 15_000 })
  const relativeId = await relative.getAttribute('data-agent-id')
  expect(relativeId).toBeTruthy()
  await relative.click()
  await expect(page.getByRole('heading', { name: new RegExp(`Individual #${relativeId}`) })).toBeVisible({
    timeout: 15_000,
  })
})