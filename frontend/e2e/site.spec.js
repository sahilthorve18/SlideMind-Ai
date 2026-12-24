import { expect, test as base } from '@playwright/test'

/* Every test also fails when the page throws an error or becomes wider than the screen. */
const test = base.extend({
  page: async ({ page }, use) => {
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    await use(page)
    expect(errors).toEqual([])
    const [content, screen] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth])
    expect(content).toBeLessThanOrEqual(screen)
  },
})

const session = (page) => page.evaluate(() => localStorage.getItem('sm_token'))

async function guestWithDeck(page) {
  await page.goto('/login')
  await page.getByRole('button', { name: /continue as guest/i }).click()
  await expect.poll(() => session(page)).toBeTruthy()
  const r = await page.request.post('/api/e2e/deck', { headers: { Authorization: `Bearer ${await session(page)}` } })
  return r.json()
}

test('the start page loads', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Turn your ideas into')
  await expect(page.getByLabel('Describe your presentation')).toBeVisible()
})

test('styles, privacy and terms open', async ({ page }) => {
  await page.goto('/templates')
  await expect(page.getByRole('heading', { name: 'Deck styles' })).toBeVisible()
  await page.goto('/privacy')
  await expect(page.getByText('human reviewers may read it')).toBeVisible()
  await page.goto('/terms')
  await expect(page.getByRole('heading', { name: 'Terms of Service' })).toBeVisible()
})

test('a guest opens a deck', async ({ page }) => {
  const deck = await guestWithDeck(page)
  await page.goto('/presentations')
  await expect(page.getByText('Why bees matter')).toBeVisible()
  await page.goto(`/presentations/${deck.id}`)
  await expect(page.getByText('Food depends on bees').first()).toBeVisible()
})

test('a guest signs in with an email code and keeps the deck', async ({ page }, info) => {
  await guestWithDeck(page)
  const email = `keeper-${info.project.name}-${Date.now()}@example.com`
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByRole('button', { name: 'Email me a code' }).click()
  const field = page.getByLabel(/6-digit code/)
  await expect(field).toBeVisible()
  const code = await (await page.request.get(`/api/e2e/code/${email}`)).json()
  await field.fill(code === '000000' ? '111111' : '000000')
  await expect(page.getByRole('alert')).toContainText('wrong or has expired')
  await field.fill(code)
  await expect(page.getByText('Your guest decks are now in this account.')).toBeVisible()
  await page.goto('/presentations')
  await expect(page.getByText('Why bees matter')).toBeVisible()
})

test('a shared deck opens without an account', async ({ page, browser }) => {
  const deck = await guestWithDeck(page)
  const visitor = await browser.newContext({ baseURL: 'http://localhost:4173' })
  const shared = await visitor.newPage()
  await shared.goto(`/share/${deck.share}`)
  await expect(shared.getByText('Why bees matter').first()).toBeVisible()
  await visitor.close()
})

test('an unknown address says so', async ({ page }) => {
  await page.goto('/no-such-page')
  await expect(page.getByRole('heading', { name: 'This page does not exist.' })).toBeVisible()
})
