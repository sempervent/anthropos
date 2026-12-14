import { expect, test } from '@playwright/test'

test('observatory smoke flow', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'ANTHROPOS' })).toBeVisible()
  await page.locator('select').first().selectOption('baseline')
  await page.getByLabel('Ticks').fill('40')
  await page.getByRole('button', { name: 'Run experiment' }).click()
  await expect(page.getByText('Termination:')).toBeVisible({ timeout: 60_000 })
  await expect(page.locator('.world-canvas')).toBeVisible()
  await expect(page.locator('.chart-title', { hasText: 'Population' })).toBeVisible()
  await page.locator('.world-canvas').click({ position: { x: 120, y: 120 } })
  await page.getByRole('button', { name: 'Step +' }).click()
  await expect(page.locator('.tick-label')).toBeVisible()
})