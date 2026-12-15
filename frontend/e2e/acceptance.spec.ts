import { expect, test } from '@playwright/test'

test.describe('USABILITAS acceptance', () => {
  test('meaningful replay for demonstration run', async ({ page }) => {
    await page.goto('/')
    await page.getByRole('button', { name: 'Quick demonstration preset' }).click()
    const responsePromise = page.waitForResponse(
      (r) => r.url().includes('/api/v1/experiments/run') && r.request().method() === 'POST',
    )
    await page.getByRole('button', { name: 'Run experiment' }).click()
    const response = await responsePromise
    expect(response.ok()).toBeTruthy()
    const body = await response.json()
    const snaps = body.deterministic.snapshots as { tick: number }[]
    expect(snaps.length).toBeGreaterThanOrEqual(40)
    expect(snaps[0].tick).toBeLessThanOrEqual(snaps[snaps.length - 1].tick)
    await expect(page.getByText(/Frame \d+\/\d+/)).toBeVisible()
  })

  test('individual reproductive drive visible through playback', async ({ page }) => {
    await page.goto('/')
    await page.getByRole('button', { name: 'Quick demonstration preset' }).click()
    const responsePromise = page.waitForResponse(
      (r) => r.url().includes('/api/v1/experiments/run') && r.request().method() === 'POST',
    )
    await page.getByRole('button', { name: 'Run experiment' }).click()
    const response = await responsePromise
    expect(response.ok()).toBeTruthy()
    const body = await response.json()
    const firstAgents = body.deterministic.snapshots[0].agents as { reproductive_drive?: number }[]
    expect(firstAgents.some((a) => a.reproductive_drive !== undefined)).toBeTruthy()
    await page.getByRole('button', { name: 'MUNDUS' }).click()
    const canvas = page.locator('.world-canvas')
    const box = await canvas.boundingBox()
    if (!box) throw new Error('no canvas')
    for (const xFrac of [0.35, 0.5, 0.65, 0.8]) {
      await canvas.click({ position: { x: box.width * xFrac, y: box.height * 0.45 } })
      if (await page.getByRole('heading', { name: /Individual #/ }).isVisible()) break
    }
    await expect(page.getByRole('heading', { name: /Individual #/ })).toBeVisible()
    await expect(page.getByText('Reproductive drive')).toBeVisible()
    await page.getByRole('button', { name: 'Step +' }).click()
    await expect(page.getByText(/range 0–/)).toBeVisible({ timeout: 10_000 })
  })

  test('export detail selection is executed', async ({ page }) => {
    await page.goto('/')
    await page.getByLabel('Detail level').selectOption('full')
    await page.getByLabel('Tick limit').fill('30')
    const responsePromise = page.waitForResponse(
      (r) => r.url().includes('/api/v1/experiments/run') && r.request().method() === 'POST',
    )
    await page.getByRole('button', { name: 'Run experiment' }).click()
    await responsePromise
    await expect(page.getByText('Last run executed as: full')).toBeVisible({ timeout: 120_000 })
  })

  test('long baseline request retains more than two frames', async ({ page }) => {
    await page.goto('/')
    await page.getByRole('button', { name: 'Scientific baseline (legacy)' }).click()
    await page.getByLabel('Tick limit').fill('200')
    const responsePromise = page.waitForResponse(
      (r) => r.url().includes('/api/v1/experiments/run') && r.request().method() === 'POST',
    )
    await page.getByRole('button', { name: 'Run experiment' }).click()
    const response = await responsePromise
    expect(response.ok()).toBeTruthy()
    const body = await response.json()
    const snaps = body.deterministic.snapshots as unknown[]
    expect(snaps.length).toBeGreaterThanOrEqual(20)
  })
})