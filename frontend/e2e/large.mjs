// Rendering cost at the API maximum (200 messages): analyse time, and interaction latency on evidence clicks.
import { chromium } from 'playwright'
const base = process.env.APP_URL ?? 'http://localhost:5173'
const b = await chromium.launch()
const p = await b.newPage({ viewport: { width: 1280, height: 900 } })
const lines = Array.from({ length: 200 }, (_, i) => `[12/03/24, 10:${String(i % 60).padStart(2, '0')}] Priya: Message ${i}: we need a modern website with online ordering, budget is ${40 + (i % 5)}k, login nahi chahiye, photos hum denge.`)
p.on('requestfailed', (r) => console.log('FAILED', r.url(), r.failure()?.errorText))
await p.goto(base + '/analyze', { waitUntil: 'networkidle' })
await p.locator('textarea').first().fill(lines.join('\n'))
let t = Date.now()
await p.getByRole('button', { name: 'Analyse conversation' }).click()
await p.getByText('Analysis complete').waitFor({ timeout: 8000 }).catch(async (e) => { await p.screenshot({ path: '/tmp/qa/large-err.png' }); console.log(await p.locator('[role=alert]').allInnerTexts()); throw e })
await p.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))))
console.log('200 msgs: click -> results painted', Date.now() - t, 'ms', '| DOM nodes', await p.evaluate(() => document.querySelectorAll('*').length))
const marks = p.locator('mark, .evidence-mark')
console.log('evidence marks', await marks.count())
const lat = []
for (let i = 0; i < 5; i++) {
  const ms = await p.evaluate(async (i) => {
    const el = document.querySelectorAll('.evidence-mark')[i * 7]
    const t0 = performance.now(); el.click()
    await new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0)))
    return performance.now() - t0
  }, i)
  lat.push(Math.round(ms))
}
console.log('evidence click -> next frame (ms)', lat.join(', '))
const tl = []
for (const name of ['Client questions', /Brief & export/, 'Findings']) {
  const t1 = Date.now(); await p.getByRole('radio', { name }).first().click(); await p.evaluate(() => new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0)))); tl.push(Date.now() - t1)
}
console.log('tab switches (ms)', tl.join(', '))
await b.close()
