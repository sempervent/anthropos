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
    await page.locator('select').first().selectOption('baseline')
    await page.getByLabel('Tick limit').fill('35')
    await page.getByRole('checkbox', { name: /Respect scenario preset/ }).check()
    const responsePromise = page.waitForResponse(
      (r) => r.url().includes('/api/v1/experiments/run') && r.request().method() === 'POST',
    )
    await page.getByRole('button', { name: 'Run experiment' }).click()
    const response = await responsePromise
    expect(response.ok()).toBeTruthy()
    const body = await response.json()
    const firstAgents = body.deterministic.snapshots[0].agents as {
      reproductive_drive?: number
      intention_kind?: string
    }[]
    expect(firstAgents.some((a) => a.reproductive_drive !== undefined || a.intention_kind)).toBeTruthy()
    await expect(page.getByText(/Experiment completed|Population became extinct/)).toBeVisible({
      timeout: 120_000,
    })
    const canvas = page.locator('.world-canvas')
    const heading = page.getByRole('heading', { name: /Individual #/ })
    for (const [x, y] of [
      [120, 120],
      [90, 90],
      [150, 130],
      [200, 100],
    ]) {
      await canvas.click({ position: { x, y } })
      if (await heading.isVisible()) break
    }
    await expect(heading).toBeVisible({ timeout: 5000 })
    await expect(page.getByText('Reproductive drive')).toBeVisible()
    await page.getByRole('button', { name: 'Step +' }).click()
    await expect(page.getByText(/Mechanism disabled|range 0–|Not recorded/)).toBeVisible()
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