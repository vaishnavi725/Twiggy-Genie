import { expect, test } from '@playwright/test'

const BASE_API = process.env.E2E_API_URL || process.env.E2E_BASE_URL || 'http://localhost:3000'
const DEMO_PW = process.env.VITE_DEMO_USER_PASSWORD || 'TwiggyDemo2026!'

test.describe('Twiggy Genie Chef Orbit Home, Demo Accounts & E2E', () => {
  test('login card: wrong password, show/hide toggle, no fake buttons, and mobile layout', async ({
    browser,
  }) => {
    const desktopCtx = await browser.newContext({ viewport: { width: 1280, height: 800 } })
    const page = await desktopCtx.newPage()
    await page.goto('/')
    await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible()
    await expect(page.getByRole('button', { name: /sign up|forgot|google|github|apple/i })).toHaveCount(0)

    const pwInput = page.locator('#login-password')
    await pwInput.fill('wrong-password-123')
    await expect(pwInput).toHaveAttribute('type', 'password')
    await page.getByRole('button', { name: 'Show password' }).click()
    await expect(pwInput).toHaveAttribute('type', 'text')
    await page.getByRole('button', { name: 'Hide password' }).click()
    await expect(pwInput).toHaveAttribute('type', 'password')

    await page.locator('#login-email').fill('aarav.veg@example.com')
    await page.getByRole('button', { name: 'Sign in' }).click()
    await expect(page.getByTestId('login-error')).toBeVisible()
    await expect(page.getByTestId('login-error')).toContainText(/invalid email or password/i)
    await desktopCtx.close()

    const mobileCtx = await browser.newContext({ viewport: { width: 390, height: 844 } })
    const mp = await mobileCtx.newPage()
    await mp.goto('/')
    await expect(mp.getByRole('heading', { name: 'Welcome back' })).toBeVisible()
    const overflow = await mp.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)
    expect(overflow).toBe(false)
    await mobileCtx.close()
  })

  test('every orbiting safe dish click works for all 3 demo users (and respects diet/allergen safety)', async ({
    browser,
    request,
  }) => {
    test.setTimeout(120_000)
    const demos = [
      { id: 'aarav', name: 'Aarav', email: 'aarav.veg@example.com', hasAllergy: true },
      { id: 'kabir', name: 'Kabir', email: 'kabir.nonveg@example.com', hasAllergy: false },
      { id: 'meera', name: 'Meera', email: 'meera.jain@example.com', hasAllergy: true },
    ]

    for (const demo of demos) {
      const loginResp = await request.post(`${BASE_API}/api/auth/login`, {
        data: { email: demo.email, password: DEMO_PW },
      })
      const tok = (await loginResp.json()).access_token as string

      const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 } })
      const p = await ctx.newPage()
      await p.goto('/')
      await p.getByTestId(`demo-login-${demo.id}`).click()

      // Wait for ~4s intro to settle into the circular home with chef greeting
      await expect(p.getByTestId('chef-orbit-home')).toBeVisible()
      await expect(p.getByTestId('chef-speech-bubble')).toContainText(`Hi ${demo.name}`, { timeout: 7000 })
      const orbitButtons = p.locator('[data-testid^="orbit-item-"]')
      await expect(orbitButtons.first()).toBeVisible({ timeout: 7000 })
      const count = await orbitButtons.count()
      expect(count).toBeGreaterThanOrEqual(6)
      expect(count).toBeLessThanOrEqual(8)

      // Verify EVERY orbiting item is strictly safe against live backend /api/dishes/{id}
      const dishIds: string[] = []
      for (let i = 0; i < count; i++) {
        const did = (await orbitButtons.nth(i).getAttribute('data-dish-id')) as string
        dishIds.push(did)
        const dish = await (await request.get(`${BASE_API}/api/dishes/${did}`, {
          headers: { Authorization: `Bearer ${tok}` },
        })).json()
        expect(dish.allowed_for_user).toBe(true)
        if (demo.hasAllergy) expect(dish.allergens_known).toBe(true)
      }

      // Hover first item -> speech bubble displays its name and ₹ price
      await orbitButtons.first().focus()
      await expect(p.getByTestId('chef-speech-bubble')).toContainText('₹')

      // Click EVERY orbiting item via Home -> focus (pauses orbit) -> click -> assert chat pre-filled without auto-sending
      for (let i = 0; i < dishIds.length; i++) {
        const btn = p.locator(`[data-testid="orbit-item-${i}"]`)
        await expect(btn).toBeVisible()
        const did = (await btn.getAttribute('data-dish-id')) as string
        await btn.focus()
        await btn.click()
        const chatInput = p.getByPlaceholder(/Ask Genie/i)
        await expect(chatInput).toBeVisible()
        await expect(chatInput).toHaveValue(new RegExp(did))
        // Must NOT auto-send
        await expect(p.getByText('What are you craving?')).toBeVisible()
        // Return to Home tab for next item (intro already marked seen, renders settled instantly!)
        if (i < dishIds.length - 1) {
          await p.getByRole('button', { name: 'Home' }).click()
          await expect(p.getByTestId('chef-orbit-home')).toBeVisible()
        }
      }
      await ctx.close()
    }
  })

  test('mobile 390x844 chef home swipe row + full Genie SSE -> Safe Basket Proof -> cancel -> cross-user 403', async ({
    browser,
    request,
  }) => {
    // Mobile 390x844 check
    const mCtx = await browser.newContext({ viewport: { width: 390, height: 844 } })
    const mp = await mCtx.newPage()
    await mp.goto('/')
    await mp.getByTestId('demo-login-meera').click()
    await expect(mp.getByTestId('chef-orbit-home')).toBeVisible()
    await expect(mp.getByTestId('mobile-orbit-item-0')).toBeVisible({ timeout: 7000 })
    const overflow = await mp.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)
    expect(overflow).toBe(false)
    await mp.getByTestId('mobile-orbit-item-0').click()
    await expect(mp.getByPlaceholder(/Ask Genie/i)).toHaveValue(/\(D\d{4}\)/)
    await mCtx.close()

    // Desktop full ordering flow using Kabir (Mumbai has 18:00-02:00 late-night open restaurants!)
    const dCtx = await browser.newContext({ viewport: { width: 1280, height: 800 } })
    const page = await dCtx.newPage()
    await page.goto('/')
    await page.getByTestId('demo-login-kabir').click()
    await expect(page.getByTestId('chef-orbit-home')).toBeVisible()
    await page.getByRole('button', { name: 'Skip' }).click()

    const chatInput = page.getByPlaceholder(/Ask Genie/i)
    await chatInput.fill('a meal under 500')
    await chatInput.press('Enter')

    await expect(page.getByText(/Top verified matches/i)).toBeVisible()
    await expect(page.getByText(/Safe Basket Proof/i)).toBeVisible()
    await expect(page.getByText('VERIFIED', { exact: true })).toBeVisible()
    await page.locator('summary', { hasText: /Real tool trace/i }).first().click()
    await expect(page.getByText(/preview_order/i).first()).toBeVisible()
    await page.getByRole('button', { name: /Yes, place order/i }).click()
    await expect(page.getByText(/Order placed!/i)).toBeVisible()

    await page.getByRole('button', { name: 'Orders' }).first().click()
    await expect(page.getByText('PLACED').first()).toBeVisible()
    await page.getByRole('button', { name: 'Cancel' }).first().click()
    await expect(page.getByText('CANCELLED').first()).toBeVisible()
    await dCtx.close()

    // Cross-user isolation: Aarav cannot view Kabir's order
    const tokK = (await (await request.post(`${BASE_API}/api/auth/login`, { data: { email: 'kabir.nonveg@example.com', password: DEMO_PW } })).json()).access_token as string
    const tokA = (await (await request.post(`${BASE_API}/api/auth/login`, { data: { email: 'aarav.veg@example.com', password: DEMO_PW } })).json()).access_token as string
    const ordersK = (await (await request.get(`${BASE_API}/api/orders`, { headers: { Authorization: `Bearer ${tokK}` } })).json()) as { id: string }[]
    const cross = await request.get(`${BASE_API}/api/orders/${ordersK[0].id}`, { headers: { Authorization: `Bearer ${tokA}` } })
    expect(cross.status()).toBe(403)
  })
})
