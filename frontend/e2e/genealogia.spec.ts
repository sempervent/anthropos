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

  const target = await page.evaluate(() => {
    const vp = (
      window as Window & {
        __anthroposViewport?: { agents: { id: number; clientX: number; clientY: number }[] }
      }
    ).__anthroposViewport
    if (!vp?.agents?.length) return null
    return vp.agents[0]
  })
  expect(target).not.toBeNull()
  if (!target) return

  await page.mouse.click(target.clientX, target.clientY)
  await expect(page.getByRole('heading', { name: new RegExp(`Individual #${target.id}`) })).toBeVisible({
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