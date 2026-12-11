// Measures transfer size, API calls and timings for key screens against a running preview + backend.
import { chromium } from 'playwright'
const base = process.env.APP_URL ?? 'http://localhost:5173'
const b = await chromium.launch()
const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } })
const p = await ctx.newPage()
let api = [], bytes = { js: 0, css: 0, font: 0, other: 0 }
p.on('request', (r) => { if (r.url().includes(':8000')) api.push(`${r.method()} ${new URL(r.url()).pathname.replace(/[0-9a-f]{32}/g, ':id')}`) })
p.on('response', async (r) => {
  const t = r.request().resourceType(); if (r.url().includes(':8000')) return
  const len = Number((await r.allHeaders())['content-length'] ?? 0) || (await r.body().catch(() => Buffer.alloc(0))).length
  if (t === 'script') bytes.js += len; else if (t === 'stylesheet') bytes.css += len; else if (t === 'font') bytes.font += len; else bytes.other += len
})
const reset = () => { const out = { api: [...api], bytes: { ...bytes } }; api = []; bytes = { js: 0, css: 0, font: 0, other: 0 }; return out }
const kb = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, Math.round(v / 1024) + 'KB']))
const report = (name, r, extra = '') => console.log(`${name}: ${JSON.stringify(kb(r.bytes))} api=${r.api.length} ${extra}\n   ${r.api.join(', ')}`)

let t = Date.now(); await p.goto(base + '/', { waitUntil: 'networkidle' })
const nav = await p.evaluate(() => { const n = performance.getEntriesByType('navigation')[0]; const fcp = performance.getEntriesByName('first-contentful-paint')[0]; return { dcl: Math.round(n.domContentLoadedEventEnd), fcp: Math.round(fcp?.startTime ?? -1) } })
report('landing', reset(), `DCL=${nav.dcl}ms FCP=${nav.fcp}ms`)
await p.getByRole('link', { name: 'Analyse a conversation' }).first().click(); await p.locator('section[aria-labelledby="samples-h"] button').first().waitFor()
report('-> /analyze (client nav)', reset())
await p.locator('section[aria-labelledby="samples-h"] button').first().click()
t = Date.now(); const btn = p.getByRole('button', { name: 'Analyse conversation' }); await btn.dblclick(); await p.getByText('Analysis complete').waitFor()
report('analyse (double-click)', reset(), `click->results ${Date.now() - t}ms`)
await p.getByRole('radio', { name: /Brief & export/ }).first().click(); await p.getByText('Confirmed requirements').first().waitFor()
report('brief tab', reset())
t = Date.now(); await p.getByRole('button', { name: 'Review in workspace' }).click(); await p.waitForURL(/projects\//); await p.getByRole('button', { name: 'Accept' }).first().waitFor()
report('review in workspace', reset(), `${Date.now() - t}ms`)
t = Date.now(); await p.getByRole('button', { name: 'Accept' }).first().click(); await p.waitForTimeout(600)
report('accept one finding', reset())
for (const tab of ['Brief & export', 'Questions & checklist', 'Review']) { await p.getByRole('button', { name: tab, exact: true }).first().click(); await p.waitForTimeout(700); report('tab ' + tab, reset()) }
await p.goto(base + '/projects', { waitUntil: 'networkidle' }); report('/projects (hard load)', reset())
await b.close()
