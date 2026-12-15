import { expect, test } from '@playwright/test'

test('canvas selection and genealogia relative navigation', async ({ page }) => {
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
    const hit = (
      window as Window & { __anthroposHitTestAtClient?: (x: number, y: number) => number | null }
    ).__anthroposHitTestAtClient
    if (!canvas || !hit) return null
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

  const node = page.locator('.lineage-graph-svg rect').first()
  if (await node.isVisible()) {
    await node.click()
    await expect(page.getByRole('heading', { name: /Individual #/ })).toBeVisible()
  }
})