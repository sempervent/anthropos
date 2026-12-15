import { expect, test } from '@playwright/test'

test('observatory playback and perspectives', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(String(e)))
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(msg.text())
  })

  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'ANTHROPOS' })).toBeVisible()
  await page.getByRole('button', { name: 'VITA' }).click()
  await page.getByRole('button', { name: 'MUNDUS' }).click()
  await page.locator('select').first().selectOption('baseline')
  await page.getByLabel('Tick limit').fill('35')
  await page.getByRole('checkbox', { name: /Respect scenario preset/ }).check()
  await page.getByRole('button', { name: 'Run experiment' }).click()
  await expect(page.getByText(/Experiment completed|Population became extinct/)).toBeVisible({
    timeout: 60_000,
  })
  await expect(page.locator('.world-canvas')).toBeVisible()
  await page.locator('.world-canvas').click({ position: { x: 120, y: 120 } })
  await page.getByRole('button', { name: 'Step +' }).click()
  await page.getByRole('button', { name: 'Step −' }).click()
  await page.getByRole('button', { name: 'GENEALOGIA' }).click()
  await page.getByRole('button', { name: 'HISTORIA' }).click()
  expect(errors).toEqual([])
})