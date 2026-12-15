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
    return Boolean(vp?.agents?.length)
  })

  const canvas = page.locator('.world-canvas')
  const pick = await page.evaluate(() => {
    const c = document.querySelector('.world-canvas') as HTMLCanvasElement | null
    const vp = (
      window as Window & {
        __anthroposViewport?: { agents: { id: number; clientX: number; clientY: number }[] }
      }
    ).__anthroposViewport
    if (!c || !vp?.agents?.length) return null
    const rect = c.getBoundingClientRect()
    const agent = vp.agents[0]
    return {
      id: agent.id,
      x: agent.clientX - rect.left,
      y: agent.clientY - rect.top,
    }
  })
  expect(pick).not.toBeNull()
  if (!pick) return

  await canvas.click({ position: { x: pick.x, y: pick.y }, force: true })
  await expect(page.getByRole('heading', { name: new RegExp(`Individual #${pick.id}`) })).toBeVisible({
    timeout: 10_000,
  })

  await page.getByRole('button', { name: 'GENEALOGIA' }).click()
  await expect(page.getByRole('heading', { name: 'GENEALOGIA' })).toBeVisible()

  const relative = page.locator('.lineage-graph-svg rect').first()
  if (await relative.isVisible()) {
    await relative.click()
    await expect(page.getByRole('heading', { name: /Individual #/ })).toBeVisible()
  }
})