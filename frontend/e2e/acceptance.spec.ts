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