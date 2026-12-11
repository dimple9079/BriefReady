// Screenshots of key screens in a given colour scheme: node e2e/shots-theme.mjs dark /tmp/out
import { chromium } from 'playwright'
const [scheme = 'dark', out = '/tmp/qa/dark'] = process.argv.slice(2)
const base = process.env.APP_URL ?? 'http://localhost:5173'
const b = await chromium.launch()
for (const [w, h] of [[1280, 900], [360, 780]]) {
  const ctx = await b.newContext({ viewport: { width: w, height: h }, colorScheme: scheme })
  const p = await ctx.newPage()
  const shot = (n) => p.screenshot({ path: `${out}/${w}-${n}.png`, fullPage: true })
  await p.goto(base + '/', { waitUntil: 'networkidle' }); await p.waitForTimeout(1500); await shot('landing')
  await p.goto(base + '/analyze', { waitUntil: 'networkidle' }); await shot('analyze')
  await p.locator('section[aria-labelledby="samples-h"] button').first().click()
  await p.getByRole('button', { name: 'Analyse conversation' }).click(); await p.getByText('Analysis complete').waitFor(); await p.waitForTimeout(1000); await shot('results')
  await p.getByRole('radio', { name: /Brief & export/ }).first().click(); await p.getByText('Confirmed requirements').first().waitFor(); await shot('brief')
  await p.getByRole('button', { name: 'Review in workspace' }).click(); await p.waitForURL(/projects\//); await p.getByRole('button', { name: 'Accept' }).first().waitFor(); await p.waitForTimeout(900); await shot('project')
  await p.goto(base + '/how-it-works', { waitUntil: 'networkidle' }); await p.waitForTimeout(900); await shot('how')
  const overflow = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  console.log(w, scheme, 'theme attr', await p.evaluate(() => document.documentElement.dataset.theme ?? 'light'), 'overflow', overflow)
  await ctx.close()
}
await b.close()
