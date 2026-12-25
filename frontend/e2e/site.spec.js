import { readFile } from 'node:fs/promises'
import { expect, test as base } from '@playwright/test'

/* Every test also fails when the page throws an error, breaks the content security policy or becomes wider than the screen. */
const test = base.extend({
  page: async ({ page }, use) => {
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    page.on('console', (m) => /Content Security Policy/i.test(m.text()) && errors.push(m.text()))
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

test('the export choices reach the downloaded file', async ({ page }) => {
  const deck = await guestWithDeck(page)
  await page.goto(`/chat/${deck.chat}`)
  const download = async (button) => {
    const [request, file] = await Promise.all([
      page.waitForRequest((r) => r.url().includes('/download')),
      page.waitForEvent('download'),
      page.getByRole('button', { name: button }).click(),
    ])
    return [new URL(request.url()).searchParams, await readFile(await file.path(), 'latin1')]
  }

  await page.getByRole('button', { name: 'Export', exact: true }).click()
  // nothing, such as the chat box, may lie over the window
  const covered = await page.getByRole('button', { name: 'Download PPTX' }).evaluate((b) => {
    const r = b.getBoundingClientRect()
    return !b.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2))
  })
  expect(covered).toBe(false)
  await page.getByRole('button', { name: /4:3 Standard/ }).click()
  await page.getByLabel('Include speaker notes').uncheck()
  await page.getByLabel(/Full-size pictures/).uncheck()
  const [sent, pptx] = await download('Download PPTX')
  expect(Object.fromEntries(sent)).toEqual({ format: 'pptx', aspect_ratio: '4:3', notes: '0', compact: '1' })
  expect(pptx.slice(0, 2)).toBe('PK')

  await page.getByRole('button', { name: 'Export', exact: true }).click()
  await page.getByRole('button', { name: /PDF Document/ }).click()
  await expect(page.getByLabel('Include speaker notes')).toHaveCount(0)
  const [, pdf] = await download('Download PDF')
  expect(pdf).toMatch(/MediaBox \[ 0 0 959\.\d+ 720 \]/) // still 4:3: 13.33 x 10 inches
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

test('attached files show in the composer and stay on the sent message', async ({ page }) => {
  await guestWithDeck(page)
  await page.goto('/')
  const pixel = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64')
  const picker = page.locator('input[type=file][multiple]')
  const files = page.getByRole('list', { name: 'Attached files' })
  await picker.setInputFiles([
    { name: 'bee-report.txt', mimeType: 'text/plain', buffer: Buffer.from('Bees pollinate one third of the crops people eat.') },
    { name: 'a very long name for a photo of one single bee on a flower.png', mimeType: 'image/png', buffer: pixel },
    { name: 'old-notes.txt', mimeType: 'text/plain', buffer: Buffer.from('These notes were attached by mistake.') },
  ])
  await expect(files.getByRole('listitem')).toHaveCount(3)
  await page.getByRole('button', { name: 'Remove old-notes.txt' }).click()
  await expect(files.getByRole('listitem')).toHaveCount(2)

  await page.getByLabel('Describe your presentation').fill('What do these say?')
  await page.getByRole('button', { name: 'Send', exact: true }).click() // waits until the uploads are done
  await expect(page.getByText('I read your files.')).toBeVisible()
  const onMessage = async () => {
    await expect(files).toHaveCount(1) // on the message, no longer in the composer
    await expect(files.getByText('bee-report.txt')).toBeVisible()
    await expect.poll(() => files.locator('img').evaluate((i) => i.naturalWidth)).toBe(1)
  }
  await onMessage()
  await page.reload()
  await onMessage()

  // a follow-up inside the chat, with a file that cannot be used
  await picker.setInputFiles({ name: 'empty.txt', mimeType: 'text/plain', buffer: Buffer.from(' ') })
  await expect(page.getByText('Not uploaded')).toBeVisible()
  await page.getByRole('button', { name: 'Remove empty.txt' }).click()
  await expect(files).toHaveCount(1)
})

test('the site sends its security headers', async ({ page }) => {
  const response = await page.goto('/templates') // this page loads the preview fonts and every style
  const policy = response.headers()['content-security-policy']
  expect(policy).toContain("script-src 'self' https://challenges.cloudflare.com;")
  expect(policy).toContain("frame-ancestors 'self'")
  await expect(page.getByRole('heading', { name: 'Deck styles' })).toBeVisible()
  await expect.poll(() => page.evaluate(() => document.fonts.check('16px Geist'))).toBe(true)
  expect((await page.request.get('/.well-known/security.txt')).ok()).toBe(true)
})
