// End-to-end journey against a running frontend (APP_URL, default http://localhost:5173) and the real backend.
// Run: npm run build && npx vite preview --port 5173 & (backend on :8000) then `node e2e/journey.mjs`.
// Playwright is not a package dependency; install it ad hoc (`npx playwright install chromium`) to run this.
import { chromium } from 'playwright'
import { mkdirSync, readFileSync } from 'node:fs'

const base = process.env.APP_URL ?? 'http://localhost:5173'
const out = process.env.OUT_DIR ?? '/tmp/briefready-e2e'
mkdirSync(out, { recursive: true })
const results = []
const check = (name, ok, detail = '') => {
  results.push({ name, ok: !!ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ` - ${detail}` : ''}`)
}
const jsonOf = (p, pred) => p.waitForResponse((r) => pred(r) && r.request().method() !== 'OPTIONS').then((r) => r.json())

/** The confirmed-only rule: everything in confirmed sections is confirmed (or a resolved conflict) and not rejected. */
function confirmedOnly(brief, findings) {
  const byId = new Map(findings.map((f) => [f.id, f]))
  const items = Object.values(brief.confirmed_requirements).flat().concat(brief.exclusions)
  const bad = items.filter((it) => {
    const f = byId.get(it.finding_id)
    if (!f) return it.review_state !== 'added_by_user'
    return f.review_state === 'rejected' || !(f.status === 'confirmed' || f.resolution)
  })
  return { count: items.length, bad }
}

/** Every evidence quote must be an exact substring of its message at the stated offsets. */
function evidenceExact(analysis) {
  const msgs = new Map(analysis.messages.map((m) => [m.id, m.text]))
  return analysis.evidence.filter((e) => msgs.get(e.message_id)?.slice(e.start, e.end) !== e.quote)
}

const browser = await chromium.launch()
const errors = []
const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, acceptDownloads: true, permissions: ['clipboard-read', 'clipboard-write'] })
const p = await ctx.newPage()
p.on('pageerror', (e) => errors.push(`pageerror ${e.message}`))
p.on('console', (m) => m.type() === 'error' && !/Failed to load resource/.test(m.text()) && errors.push(`console ${m.text()}`))

// ---------- A. Anonymous instant workflow ----------
await p.goto(base + '/analyze', { waitUntil: 'networkidle' })
check('A1 no login required for /analyze', !p.url().includes('/login'))
await p.locator('section[aria-labelledby="samples-h"] button').first().click()
const analyzeResp = jsonOf(p, (r) => r.url().endsWith('/api/v1/analyze'))
await p.getByRole('button', { name: 'Analyse conversation' }).click()
const a = await analyzeResp
await p.getByText('Analysis complete').waitFor()
check('A2 analysis runs rules-only', a.analysis_mode === 'rules_only' && a.llm?.used !== true, a.analysis_mode)
const statuses = new Set(a.findings.map((f) => f.status))
check('A3 four statuses only', [...statuses].every((s) => ['confirmed', 'unclear', 'missing', 'conflict'].includes(s)), [...statuses].join(','))
check('A3b sample shows all four statuses', statuses.size === 4)
check('A4 every evidence quote is exact', evidenceExact(a).length === 0, `${a.evidence.length} quotes`)
const withEv = a.findings.filter((f) => f.status !== 'missing')
check('A4b non-missing findings cite evidence; missing cite none', withEv.every((f) => f.evidence_ids.length > 0) && a.findings.filter((f) => f.status === 'missing').every((f) => f.evidence_ids.length === 0))
const firstQuote = a.evidence[0].quote
check('A5 evidence quote visible in UI', (await p.getByText(firstQuote, { exact: false }).count()) > 0, firstQuote)
check('A6 V1-V5 per finding + V6 report', a.findings.every((f) => ['V1', 'V2', 'V3', 'V4', 'V5'].every((k) => f.verification?.[k]?.result)) && a.verification.stages.length >= 6, a.verification.stages.map((s) => s.stage).join(','))
const missingSlots = a.findings.filter((f) => f.type === 'missing_decision').map((f) => f.slot)
check('A7 India/payment checks present when unstated', ['advance_payment', 'gst_invoice'].every((s) => missingSlots.includes(s)), missingSlots.join(','))

await p.getByRole('radio', { name: 'Client questions' }).click()
check('A8 client questions shown', (await p.locator('ol li, ul li').filter({ hasText: '?' }).count()) > 0)
const briefResp = jsonOf(p, (r) => r.url().endsWith('/api/v1/briefs/generate'))
await p.getByRole('radio', { name: /Brief & export/ }).click()
const b1 = await briefResp
await p.getByText('Confirmed requirements').first().waitFor()
const co = confirmedOnly(b1.brief, a.findings)
check('A9 confirmed-only brief (unreviewed)', co.bad.length === 0 && co.count > 0, `${co.count} items`)
check('A10 deliverables checklist + not stated + questions', b1.brief.deliverables_checklist.length > 0 && b1.brief.not_stated.length > 0 && b1.brief.client_questions.length > 0)
check('A10b UI shows checklist and Not stated', (await p.getByText('Deliverables checklist').count()) > 0 && (await p.getByText(/Not stated/).count()) > 0)

await p.getByRole('button', { name: 'Copy brief' }).click()
await p.getByText('Copied').first().waitFor({ timeout: 3000 }).catch(() => {})
const clip = await p.evaluate(() => navigator.clipboard.readText()).catch(() => '')
check('A11 copy brief copies Markdown', clip.startsWith('#') && clip === b1.markdown, `${clip.length} chars`)
for (const kind of ['Markdown', 'PDF']) {
  const dl = p.waitForEvent('download')
  await p.getByRole('button', { name: kind, exact: true }).click()
  const d = await dl
  const path = `${out}/instant.${kind === 'PDF' ? 'pdf' : 'md'}`
  await d.saveAs(path)
  const buf = readFileSync(path)
  const ok = kind === 'PDF' ? buf.subarray(0, 5).toString() === '%PDF-' : buf.toString('utf8').includes('Confirmed requirements')
  check(`A12 ${kind} export downloads`, ok, `${d.suggestedFilename()} ${buf.length} bytes`)
}

// Autosave + Clear data
await p.getByRole('button', { name: 'Edit input' }).click()
await p.waitForTimeout(700)
await p.reload({ waitUntil: 'networkidle' })
check('A13 draft restored after reload (autosave)', (await p.getByText('Restored your last draft').count()) === 1)
p.once('dialog', (d) => d.accept())
await p.getByRole('button', { name: 'Clear data' }).click()
await p.waitForTimeout(600)
const stored = await p.evaluate(() => localStorage.getItem('briefready.instant.v1'))
const ta = await p.locator('textarea').first().inputValue().catch(() => '')
check('A14 Clear data wipes draft and storage', stored === null && ta === '', `stored=${stored === null ? 'null' : 'present'}`)

// ---------- B. Authenticated project workflow ----------
const email = `e2e-${Date.now()}@example.com`
await p.goto(base + '/register', { waitUntil: 'networkidle' })
await p.getByLabel('Your name').fill('E2E Tester')
await p.getByLabel('Email').fill(email)
await p.getByLabel('Password').fill('correct-horse-9')
await p.getByRole('button', { name: 'Create account' }).click()
await p.waitForURL(/\/projects$/)
check('B1 register -> projects', true, email)
await p.getByRole('button', { name: 'New project' }).click()
await p.getByLabel('Project name').fill('Sharma Bakery – हिंदी test')
const sample = (await (await fetch('http://localhost:8000/api/v1/samples')).json()).items[0]
const raw = sample.conversation.raw_text ?? sample.conversation.messages.map((m) => `${m.sender ?? 'Client'}: ${m.text}`).join('\n')
await p.locator('dialog textarea[placeholder*="WhatsApp"]').fill(raw)
await p.getByRole('button', { name: 'Create project' }).click()
await p.waitForURL(/\/projects\/[0-9a-f]+/)
const projectId = p.url().split('/projects/')[1].split(/[?#]/)[0]
await p.getByRole('button', { name: 'Accept' }).first().waitFor()
const token = await p.evaluate(() => JSON.parse(localStorage.getItem('briefready.session') ?? '{}').access_token)
const api = (path, init = {}) => fetch(`http://localhost:8000/api/v1${path}`, { ...init, headers: { authorization: `Bearer ${token}`, 'content-type': 'application/json', ...(init.headers ?? {}) } })
check('B2 project created and analysed', !!projectId && !!token)

// accept first, reject second pending, edit third
const cards = () => p.locator('section[aria-label="Findings"] article')
await cards().nth(0).getByRole('button', { name: 'Accept' }).click()
await p.waitForTimeout(500)
await cards().nth(1).getByRole('button', { name: 'Reject' }).click()
await p.waitForTimeout(500)
await cards().nth(2).getByRole('button', { name: 'Edit' }).click()
await p.getByLabel('Title').fill('Edited title by reviewer')
await p.getByRole('button', { name: 'Save changes' }).click()
await p.waitForTimeout(700)
// add a user finding with an exact quote
await p.getByRole('button', { name: 'Add finding' }).first().click()
await p.locator('dialog').getByLabel('Title').fill('Reviewer-added requirement')
const getAnalysis = async () => (await (await api(`/projects/${projectId}/analysis`)).json()).analysis
const firstMsg = (await getAnalysis()).messages[0]
const quote = firstMsg.text.split(/[.!?]/)[0].trim().slice(0, 40)
await p.locator('dialog').getByLabel('Exact quote').fill(quote)
await p.locator('dialog').getByRole('button', { name: 'Add finding' }).click()
await p.waitForTimeout(800)
let an = await getAnalysis()
const states = an.findings.map((f) => f.review_state)
check('B3 accept/reject/edit/add recorded', ['accepted', 'rejected', 'edited', 'added_by_user'].every((s) => states.includes(s)), [...new Set(states)].join(','))
// resolve a conflict if present
const conflictCard = cards().filter({ has: p.getByRole('button', { name: 'Resolve conflict' }) }).first()
if (await conflictCard.count()) {
  await conflictCard.getByRole('button', { name: 'Resolve conflict' }).click()
  await p.locator('dialog input[type=radio]').first().check()
  await p.locator('dialog').getByRole('button', { name: 'Resolve' }).click()
  await p.waitForTimeout(700)
}
an = await getAnalysis()
check('B4 conflict resolution recorded', an.findings.some((f) => f.resolution), '')

await p.getByRole('button', { name: 'Brief & export', exact: true }).click()
const pb = await (await api(`/projects/${projectId}/brief`, { method: 'POST', body: JSON.stringify({ tone: null, include_markdown: true }) })).json()
const co2 = confirmedOnly(pb.brief, an.findings)
check('B5 project brief confirmed-only after review', co2.bad.length === 0, `${co2.count} items`)
const rejectedTitle = an.findings.find((f) => f.review_state === 'rejected')?.title
check('B5b rejected finding not in confirmed sections', !Object.values(pb.brief.confirmed_requirements).flat().some((i) => i.title === rejectedTitle))
await p.getByRole('button', { name: 'Copy brief' }).waitFor()
for (const kind of ['Markdown', 'PDF']) {
  const dl = p.waitForEvent('download')
  await p.getByRole('button', { name: kind, exact: true }).click()
  const d = await dl
  const path = `${out}/project.${kind === 'PDF' ? 'pdf' : 'md'}`
  await d.saveAs(path)
  check(`B6 project ${kind} export`, readFileSync(path).length > 200, d.suggestedFilename())
}

// Re-analysis preserves review decisions
const before = new Map(an.findings.filter((f) => f.review_state !== 'pending').map((f) => [f.title, f.review_state]))
await p.getByRole('button', { name: 'Conversation', exact: true }).click()
const reanalyse = p.waitForResponse((r) => r.url().endsWith(`/projects/${projectId}/analyze`) && r.request().method() === 'POST')
await p.getByRole('button', { name: 'Re-analyse conversation' }).click()
const ra = await (await reanalyse).json()
await p.waitForTimeout(800)
await p.screenshot({ path: `${out}/reanalyse.png` })
check('B7a re-analysis reports carried-over reviews in UI', (await p.getByText(new RegExp(`${ra.carried_over_reviews} review decisions? carried over`)).count()) > 0, `carried_over_reviews=${ra.carried_over_reviews}`)
const an2 = await getAnalysis()
const kept = [...before].filter(([t, s]) => an2.findings.some((f) => f.title === t && f.review_state === s)).length
check('B7 re-analysis keeps review decisions', kept === before.size, `${kept}/${before.size}`)
const versions = await (await api(`/projects/${projectId}/versions`)).json()
check('B8 versions tracked', (versions.items ?? versions).length >= 2, `${(versions.items ?? versions).length} versions`)
const cov = await (await api(`/projects/${projectId}/coverage`)).json()
const list = await (await api(`/projects`)).json()
const row = (list.items ?? list).find((x) => x.id === projectId)
check('B9 list coverage matches /coverage', row && row.resolution_percent === cov.resolution_percent, `${row?.resolution_percent} vs ${cov.resolution_percent}`)

// Ownership: a second user cannot read this project
const other = await (await fetch('http://localhost:8000/api/v1/auth/register', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ email: `x-${Date.now()}@example.com`, password: 'correct-horse-9', display_name: 'X' }) })).json()
const peek = await fetch(`http://localhost:8000/api/v1/projects/${projectId}`, { headers: { authorization: `Bearer ${other.access_token}` } })
check('B10 other user gets 404', peek.status === 404, String(peek.status))

// ---------- C. Responsive smoke ----------
for (const [w, h] of [[360, 780], [768, 1024], [1280, 900]]) {
  await p.setViewportSize({ width: w, height: h })
  for (const path of ['/', '/analyze', '/how-it-works', `/projects/${projectId}`, '/projects']) {
    await p.goto(base + path, { waitUntil: 'networkidle' })
    await p.waitForTimeout(300)
    const ov = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    if (ov > 0) check(`C overflow ${w} ${path}`, false, `${ov}px`)
  }
  await p.screenshot({ path: `${out}/project-${w}.png`, fullPage: false })
  check(`C1 no horizontal overflow at ${w}px`, !results.some((r) => r.name.startsWith(`C overflow ${w} `)))
}

check('Z no page errors', errors.length === 0, errors.slice(0, 3).join(' | '))
await browser.close()
const failed = results.filter((r) => !r.ok)
console.log(`\n${results.length - failed.length}/${results.length} checks passed`)
process.exit(failed.length ? 1 : 0)
