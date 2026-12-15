import { expect, test } from '@playwright/test'

const baseURL = process.env.ANTHROPOS_E2E_BASE_URL ?? 'http://127.0.0.1:18080'

test.use({ baseURL })

test('production container observatory smoke', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(String(e)))
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'ANTHROPOS' })).toBeVisible()
  await page.getByRole('button', { name: 'Quick demonstration preset' }).click()
  await page.getByLabel('Tick limit').fill('40')
  await page.getByRole('button', { name: 'Run experiment' }).click()
  await expect(page.getByText(/Experiment completed|Population became extinct/)).toBeVisible({
    timeout: 120_000,
  })
  await expect(page.locator('.world-canvas')).toBeVisible()
  await page.getByRole('button', { name: 'VITA' }).click()
  await page.getByRole('button', { name: 'MUNDUS' }).click()
  expect(errors).toEqual([])
})