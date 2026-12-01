/**
 * gap1 P2-03 UAT (Pass A): pracROC corporate transactions, as a fresher would do them.
 *
 * Throwaway stack only: API on 127.0.0.1:47610, web on 127.0.0.1:47620, database seeded by seed_uat.py.
 * Run (from pracROC/frontend):
 *   $env:UAT_BASE='http://127.0.0.1:47620'; $env:UAT_PASSWORD='<throwaway password>'; $env:UAT_SHOTS='<this folder>\screenshots'
 *   npx playwright test --config .uat-p203/playwright.config.ts
 * Records only on the UAT company "UAT-GAP1-P2-03 Pvt Ltd". Nothing is sent to the MCA portal: SRNs are UAT values.
 */
import { expect, test, type APIRequestContext, type Page } from '@playwright/test'
import * as fs from 'node:fs'
import * as path from 'node:path'

const BASE = process.env.UAT_BASE ?? 'http://127.0.0.1:47620'
const PASSWORD = process.env.UAT_PASSWORD ?? 'Uat-P203-throwaway-only'
// Screenshots go to this folder's screenshots/ (UAT_SHOTS overrides; the spec may be copied next to the frontend to run).
const SHOTS = process.env.UAT_SHOTS ?? path.resolve('screenshots')
const COMPANY = 'UAT-GAP1-P2-03 Pvt Ltd'
const USERS = { preparer: 'uat.preparer@example.test', reviewer: 'uat.reviewer@example.test', viewer: 'uat.viewer@example.test' }
type Who = keyof typeof USERS

type Row = { step: string; action: string; expected: string; actual: string; pass: boolean; screenshot: string }
const results: Row[] = []
const consoleErrors: string[] = []
const badResponses: string[] = []
// Denials and consistency refusals the script provokes on purpose.
const EXPECTED = [/\/corporate-transactions$/, /\/generate$/, /\/review$/, /\/auth\/refresh$/, /\/auth\/me$/]

test.describe.configure({ mode: 'serial' })
test.use({ viewport: { width: 1440, height: 900 }, baseURL: BASE })

let tenantId = ''
let entityId = ''
const tokens: Partial<Record<Who, string>> = {}

async function token(request: APIRequestContext, who: Who) {
  if (!tokens[who]) {
    const response = await request.post('/api/v1/auth/login', { data: { email: USERS[who], password: PASSWORD } })
    expect(response.ok()).toBeTruthy()
    tokens[who] = (await response.json()).access_token
  }
  return tokens[who]!
}

async function api(request: APIRequestContext, who: Who, method: string, url: string, data?: unknown, multipart?: Record<string, unknown>) {
  const headers = { Authorization: `Bearer ${await token(request, who)}`, 'X-Tenant-ID': tenantId }
  return request.fetch(`/api/v1${url}`, { method, headers, ...(multipart ? { multipart: multipart as never } : data !== undefined ? { data } : {}) })
}

async function shot(page: Page, name: string) {
  const file = `${name}.png`
  await page.screenshot({ path: path.join(SHOTS, file), fullPage: false })
  return `uat/screenshots/${file}`
}

function record(step: string, action: string, expected: string, actual: string, pass: boolean, screenshot = '') {
  results.push({ step, action, expected, actual, pass, screenshot })
  expect(pass, `${step}: ${actual}`).toBeTruthy()
}

function watch(page: Page) {
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text().slice(0, 300))
  })
  page.on('response', (response) => {
    const url = response.url()
    if (response.status() >= 400 && url.includes('/api/') && !EXPECTED.some((pattern) => pattern.test(url.split('?')[0]))) {
      badResponses.push(`${response.status()} ${response.request().method()} ${url.replace(BASE, '')}`)
    }
  })
}

async function signIn(page: Page, who: Who) {
  await page.goto('/')
  await page.getByLabel('Email address').fill(USERS[who])
  await page.getByLabel('Password').fill(PASSWORD)
  await page.locator('button[type=submit]').click()
  await expect(page.locator('#main-content')).toBeVisible({ timeout: 30000 })
}

async function pickSelect(page: Page, id: string, text: string) {
  const dialog = page.getByRole('dialog')
  await dialog.locator(`#${id}`).click()
  await page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden) .ant-select-item-option', { hasText: text }).first().click()
  await expect(page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden)')).toHaveCount(0)
}

async function typeDate(page: Page, id: string, ddmmyyyy: string) {
  const input = page.getByRole('dialog').locator(`#${id}`)
  await input.fill(ddmmyyyy)
  await input.press('Tab')
}

async function job(request: APIRequestContext, workspaceId: string) {
  const response = await api(request, 'preparer', 'GET', `/event-filings/${workspaceId}/work-order`)
  return response.json()
}

const PDF = { name: 'signed.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4 UAT signed scan') }

/** Every enabled pre-review item, in reverse order (any order is allowed). */
async function workPreReview(request: APIRequestContext, workspaceId: string) {
  let order = await job(request, workspaceId)
  const review = order.steps.find((step: { step_type: string }) => step.step_type === 'REVIEW').sort_order
  const todo = order.steps.filter((step: { enabled: boolean; completed: boolean; sort_order: number }) => step.enabled && !step.completed && step.sort_order < review)
  for (const step of [...todo].reverse()) {
    const base = `/event-filings/${workspaceId}/steps/${step.id}`
    if (step.step_type === 'GENERATE_DOCUMENT' || step.step_type === 'MEETING') {
      for (const code of step.template_codes) {
        const generated = await api(request, 'preparer', 'POST', `${base}/generate`, { template_code: code, confirm_past_dates: true })
        expect(generated.status(), `${step.step_code} ${code}: ${await generated.text()}`).toBe(201)
      }
    }
    if (step.step_type === 'UPLOAD_EVIDENCE') {
      const uploaded = await api(request, 'preparer', 'POST', `${base}/evidence`, undefined, { file: PDF })
      expect(uploaded.status(), await uploaded.text()).toBe(201)
    }
    const done = await api(request, 'preparer', 'POST', `${base}/complete`)
    expect(done.status(), `${step.step_code}: ${await done.text()}`).toBe(200)
  }
  order = await job(request, workspaceId)
  return order
}

async function finishPostReview(request: APIRequestContext, workspaceId: string, srn: string, filedOn: string) {
  const order = await job(request, workspaceId)
  const review = order.steps.find((step: { step_type: string }) => step.step_type === 'REVIEW').sort_order
  for (const step of order.steps) {
    if (!step.enabled || step.completed || step.sort_order <= review || step.step_code === 'UPDATE_REGISTERS') continue
    const base = `/event-filings/${workspaceId}/steps/${step.id}`
    let response
    if (step.step_type === 'FILE_FORM') response = await api(request, 'preparer', 'POST', `${base}/record-filing`, { srn, filed_on: filedOn })
    else if (step.step_type === 'INFO') response = await api(request, 'preparer', 'POST', `${base}/acknowledge`)
    else {
      if (step.step_type === 'UPLOAD_EVIDENCE') expect((await api(request, 'preparer', 'POST', `${base}/evidence`, undefined, { file: PDF })).status()).toBe(201)
      response = await api(request, 'preparer', 'POST', `${base}/complete`)
    }
    expect(response.status(), `${step.step_code}: ${await response.text()}`).toBe(200)
  }
}

test.beforeAll(async ({ request }) => {
  fs.mkdirSync(SHOTS, { recursive: true })
  const tenants = await (await request.get('/api/v1/tenants', { headers: { Authorization: `Bearer ${await token(request, 'preparer')}` } })).json()
  tenantId = tenants[0].id
  const entities = await (await api(request, 'preparer', 'GET', '/entities')).json()
  entityId = (Array.isArray(entities) ? entities : entities.items).find((row: { legal_name: string }) => row.legal_name === COMPANY).id
})

test.afterAll(() => {
  fs.writeFileSync(path.join(SHOTS, '..', 'results.json'), JSON.stringify({ results, consoleErrors, badResponses }, null, 2))
})

let capital: { id: string; workspace_id: string }
let allotment: { id: string; workspace_id: string }

test('S1-S5 capital increase: planted EGM-after-filing error caught, then fixed', async ({ page, request }) => {
  watch(page)
  await signIn(page, 'preparer')
  record('S1', 'Sign in as the preparer (local auth on the throwaway stack)', 'The app opens', 'Signed in, page shown', true, await shot(page, '01-signed-in'))

  await page.goto(`/#company/${entityId}/corporate-actions/transactions`)
  await expect(page.getByText('No transactions yet')).toBeVisible()
  record('S2', 'Company workspace > Corporate Actions > Transactions', 'Empty state, New transaction button', 'Empty state shown', true, await shot(page, '02-transactions-empty'))

  await page.getByRole('button', { name: 'New transaction' }).click()
  await pickSelect(page, 'transaction_type', 'Increase in authorised capital')
  await pickSelect(page, 'assigned_user_id', 'UAT Preparer')
  await pickSelect(page, 'reviewer_user_id', 'UAT Reviewer')
  const dialog = page.getByRole('dialog')
  await dialog.locator('#details_new_authorised_capital').fill('500000')
  await dialog.locator('#details_face_value').fill('10')
  await typeDate(page, 'details_egm_date', '23/10/2026')
  await typeDate(page, 'details_planned_filing_date', '15/10/2026')
  await shot(page, '03-new-capital-increase')
  await dialog.getByRole('button', { name: 'Start transaction' }).click()
  await expect(page.getByRole('heading', { name: /TXN-00001/ })).toBeVisible({ timeout: 30000 })
  const failing = page.getByLabel('Consistency checks').locator('li', { hasText: 'Meeting and event before filing SH-7' })
  await expect(failing).toContainText('Error')
  await expect(failing).toContainText('must be on or before the filing date')
  capital = await (await api(request, 'preparer', 'GET', `/corporate-transactions?entity_id=${entityId}`)).json().then((rows) => rows[0])
  record('S3', 'Start an increase to Rs. 5,00,000 with EGM 23/10/2026 and planned filing 15/10/2026 (planted error)', 'Transaction and checklist job created; "Meeting and event before filing SH-7" fails with the rule and section',
    'Error shown with explanation and section', true, await shot(page, '04-planted-error-caught'))

  const order = await job(request, capital.workspace_id)
  await page.goto(`/#company/${entityId}/open/event-filings/${capital.workspace_id}`)
  await page.getByRole('button', { name: /Board notice, resolution and minutes/ }).first().click()
  await page.getByRole('button', { name: /Generate Capital board notice/i }).click()
  await page.getByRole('button', { name: 'Generate anyway' }).click()
  await expect(page.getByText(/held back until these checks pass/)).toBeVisible({ timeout: 15000 })
  const refused = await api(request, 'preparer', 'POST', `/event-filings/${capital.workspace_id}/steps/${order.steps[1].id}/generate`, { confirm_past_dates: true })
  const detail = (await refused.json()).detail
  record('S4', 'On the checklist job, try to generate the Board notice', 'Refused (409) with each failing check explained', `${refused.status()} ${detail.code}`,
    refused.status() === 409 && detail.code === 'CONSISTENCY_CHECK_FAILED', await shot(page, '05-generation-held-back'))

  await page.goto(`/#company/${entityId}/open/transactions/${capital.id}`)
  await page.getByRole('button', { name: 'Edit particulars' }).click()
  await typeDate(page, 'details_planned_filing_date', '02/11/2026')
  await page.getByRole('dialog').getByRole('button', { name: 'Save' }).click()
  await expect(page.getByLabel('Consistency checks').locator('li', { hasText: 'Meeting and event before filing SH-7' })).toContainText('Pass', { timeout: 15000 })
  record('S5', 'Edit particulars: planned filing 02/11/2026', 'The check passes', 'Pass', true, await shot(page, '06-error-fixed'))
})

test('S6-S9 capital increase worked out of order, reviewed, SH-7 recorded, registers updated', async ({ page, request }) => {
  watch(page)
  const inputs = {
    meeting_date: '2026-10-01', meeting_time: '11:00 A.M.', meeting_end_time: '11:30 A.M.', meeting_venue: 'the registered office',
    board_notice_date: '2026-09-22', egm_notice_date: '2026-10-01', egm_notice_dispatched_on: '2026-10-01', notice_dispatch_mode: 'By hand',
    egm_time: '11:00 A.M.', egm_end_time: '11:30 A.M.', egm_venue: 'the registered office', place: 'Hyderabad',
    authorised_capital: '100000', aoa_has_power: 'Yes', capital_clause_ref: 'V', aoa_capital_article: '35',
    director_name: 'UAT DIRECTOR ONE', director_din: '90000001', second_director_name: 'UAT DIRECTOR TWO', second_director_din: '90000002',
    board_meeting_held: 'Yes', board_directors_present: 'UAT DIRECTOR ONE (DIN 90000001)\nUAT DIRECTOR TWO (DIN 90000002)', board_chairperson: 'UAT DIRECTOR ONE',
    board_quorum_confirmed: 'Yes', board_voting_result: 'Unanimously by all directors present', egm_meeting_held: 'Yes',
    egm_members_present: 'UAT MEMBER ONE\nUAT MEMBER TWO', egm_directors_present: 'UAT DIRECTOR ONE\nUAT DIRECTOR TWO', egm_chairperson: 'UAT DIRECTOR ONE',
    egm_quorum_confirmed: 'Yes', egm_voting_method: 'Show of hands', egm_votes_for: '2', egm_votes_against: '0',
  }
  const patched = await api(request, 'preparer', 'PATCH', `/event-filings/${capital.workspace_id}/inputs`, { inputs })
  expect(patched.status(), await patched.text()).toBe(200)
  const worked = await workPreReview(request, capital.workspace_id)
  await signIn(page, 'preparer')
  await page.goto(`/#company/${entityId}/open/transactions/${capital.id}`)
  await expect(page.getByLabel('Transaction checklist')).toContainText('done')
  record('S6', 'Record the meeting facts, then do the pre-review items in reverse order', 'Every item can be done in any order; progress shows n / total done',
    `${worked.steps.filter((s: { completed: boolean }) => s.completed).length} items done in reverse order`, true, await shot(page, '07-capital-items-out-of-order'))

  expect((await api(request, 'preparer', 'POST', `/event-filings/${capital.workspace_id}/submit-review`)).status()).toBe(200)
  const self = await api(request, 'preparer', 'POST', `/event-filings/${capital.workspace_id}/review`, { decision: 'APPROVE' })
  const approved = await api(request, 'reviewer', 'POST', `/event-filings/${capital.workspace_id}/review`, { decision: 'APPROVE' })
  record('S7', 'Preparer submits and tries to approve; the reviewer approves', 'Self-approval 403; reviewer 200', `${self.status()} / ${approved.status()}`,
    self.status() === 403 && approved.status() === 200)

  await finishPostReview(request, capital.workspace_id, 'T90000001', '2026-11-02')
  await page.reload()
  const button = page.getByRole('button', { name: 'Complete and update registers' })
  await expect(button).toBeEnabled({ timeout: 15000 })
  record('S8', 'Record SH-7 (UAT SRN, no portal) and the post-review items', 'Complete and update registers becomes available', 'Enabled', true, await shot(page, '08-capital-ready'))

  await button.click()
  await expect(page.getByLabel('Register changes')).toContainText('500000', { timeout: 15000 })
  const shot9 = await shot(page, '09-capital-registers-updated')
  await page.goto(`/#company/${entityId}/masters/capital`)
  await expect(page.locator('#main-content')).toContainText(/5,00,000|500,000/, { timeout: 15000 })
  record('S9', 'Complete the transaction; open Masters > Capital Structure', 'Authorised capital Rs. 5,00,000 in the registers, once', 'Register changes listed; capital shows 5,00,000', true, shot9)
  await shot(page, '10-capital-structure')
})

test('S10-S14 allotment: planted capital mismatch caught, items in any order, PAS-3 data, members updated', async ({ page, request }) => {
  watch(page)
  await signIn(page, 'preparer')
  await page.goto(`/#company/${entityId}/corporate-actions/transactions`)
  await page.getByRole('button', { name: 'New transaction' }).click()
  await pickSelect(page, 'transaction_type', 'Allotment of shares')
  await pickSelect(page, 'assigned_user_id', 'UAT Preparer')
  await pickSelect(page, 'reviewer_user_id', 'UAT Reviewer')
  await pickSelect(page, 'details_allotment_kind', 'Rights')
  const dialog = page.getByRole('dialog')
  await typeDate(page, 'details_allotment_date', '04/11/2026')
  await dialog.locator('#details_face_value').fill('10')
  await dialog.locator('#details_issue_price').fill('10')
  await dialog.locator('#details_total_shares').fill('25000')
  await dialog.locator('#details_allottees_0_name').fill('UAT MEMBER ONE')
  await dialog.locator('#details_allottees_0_shares').fill('12000')
  await dialog.getByRole('button', { name: 'Add row' }).click()
  await dialog.locator('#details_allottees_1_name').fill('UAT NEW ALLOTTEE')
  await dialog.locator('#details_allottees_1_shares').fill('8000')
  await typeDate(page, 'details_planned_filing_date', '04/11/2026')
  await dialog.getByRole('button', { name: 'Start transaction' }).click()
  await expect(page.getByRole('heading', { name: /TXN-00002/ })).toBeVisible({ timeout: 30000 })
  const totals = page.getByLabel('Consistency checks').locator('li', { hasText: 'Allotment figures add up' })
  await expect(totals).toContainText('but the total allotted is 25,000')
  record('S10', 'Start a rights allotment with total 25,000 but allottees 12,000 + 8,000 (planted mismatch)', 'Capital mismatch caught with the rule', 'Error shown', true, await shot(page, '11-allotment-mismatch-caught'))
  allotment = (await (await api(request, 'preparer', 'GET', `/corporate-transactions?entity_id=${entityId}`)).json()).find((row: { reference: string }) => row.reference === 'TXN-00002')

  await page.getByRole('button', { name: 'Edit particulars' }).click()
  await page.getByRole('dialog').locator('#details_total_shares').fill('20000')
  await page.getByRole('dialog').getByRole('button', { name: 'Save' }).click()
  await expect(totals).toContainText('Pass', { timeout: 15000 })
  await expect(page.getByLabel('Consistency checks').locator('li', { hasText: 'Within the authorised capital' })).toContainText('Pass')
  record('S11', 'Correct the total to 20,000', 'Totals pass; paid-up after allotment (Rs. 3,00,000) within authorised (Rs. 5,00,000)', 'Both pass', true, await shot(page, '12-allotment-fixed'))

  const inputs = { meeting_date: '2026-11-03', meeting_time: '11:00 A.M.', meeting_venue: 'the registered office', board_notice_date: '2026-10-27',
    place: 'Hyderabad', authorised_signatory_name: 'UAT DIRECTOR ONE', designation: 'Director', board_directors_present: 'UAT DIRECTOR ONE\nUAT DIRECTOR TWO' }
  expect((await api(request, 'preparer', 'PATCH', `/event-filings/${allotment.workspace_id}/inputs`, { inputs })).status()).toBe(200)
  await page.goto(`/#company/${entityId}/open/event-filings/${allotment.workspace_id}`)
  await page.getByRole('button', { name: /Form data sheet/ }).first().click()
  await page.getByRole('button', { name: /Generate Txn form data/i }).click()
  await page.getByRole('button', { name: 'Generate anyway' }).click()
  await expect(page.getByText('Document generated')).toBeVisible({ timeout: 15000 })
  await page.getByRole('button', { name: 'Complete Step' }).click()
  await expect(page.getByText('Step completed')).toBeVisible({ timeout: 15000 })
  record('S12', 'On the job, generate the form data sheet (PAS-3 data) and tick it before the Board notice', 'Allowed in any order; the item turns green', 'Generated and completed first', true, await shot(page, '13-form-data-first'))

  await page.goto(`/#company/${entityId}/open/transactions/${allotment.id}`)
  await expect(page.getByText('PAS-3', { exact: true })).toBeVisible()
  await expect(page.locator('#main-content')).toContainText('paid-up capital after allotment')
  record('S13', 'Transaction page: form data', 'PAS-3 data: allotment date, shares, amount paid, list of allottees', 'Shown', true, await shot(page, '14-pas3-data'))

  await workPreReview(request, allotment.workspace_id)
  expect((await api(request, 'preparer', 'POST', `/event-filings/${allotment.workspace_id}/submit-review`)).status()).toBe(200)
  expect((await api(request, 'reviewer', 'POST', `/event-filings/${allotment.workspace_id}/review`, { decision: 'APPROVE' })).status()).toBe(200)
  await finishPostReview(request, allotment.workspace_id, 'T90000002', '2026-11-04')
  await page.reload()
  await page.getByRole('button', { name: 'Complete and update registers' }).click()
  await expect(page.getByLabel('Register changes')).toContainText('100000 -> 300000', { timeout: 15000 })
  const shot14 = await shot(page, '15-allotment-registers-updated')
  await page.goto(`/#company/${entityId}/masters/shareholders`)
  await expect(page.locator('#main-content')).toContainText('UAT NEW ALLOTTEE', { timeout: 15000 })
  await shot(page, '16-members-after-allotment')
  const again = await api(request, 'preparer', 'POST', `/corporate-transactions/${allotment.id}/complete`)
  record('S14', 'Review, record PAS-3 (UAT SRN), complete; open Masters > Shareholders; complete again', 'Paid-up Rs. 3,00,000, new member listed; second completion 409',
    `registers updated; second call ${again.status()}`, again.status() === 409, shot14)
})

test('S15-S16 access denied without the grant, then sign out', async ({ page, request }) => {
  watch(page)
  const created = await api(request, 'viewer', 'POST', '/corporate-transactions', { entity_id: entityId, transaction_type: 'CHARGE_CREATE', details: { charge_holder: 'UAT BANK' } })
  const completed = await api(request, 'viewer', 'POST', `/corporate-transactions/${allotment.id}/complete`)
  await signIn(page, 'viewer')
  await page.goto(`/#company/${entityId}/corporate-actions/transactions`)
  await page.getByRole('button', { name: 'New transaction' }).click()
  await pickSelect(page, 'transaction_type', 'Creation of a charge')
  await pickSelect(page, 'assigned_user_id', 'UAT Viewer')
  await pickSelect(page, 'reviewer_user_id', 'UAT Reviewer')
  await page.getByRole('dialog').locator('#details_charge_holder').fill('UAT BANK')
  await page.getByRole('dialog').locator('#details_amount_secured').fill('100000')
  await typeDate(page, 'details_creation_date', '01/11/2026')
  await page.getByRole('dialog').getByRole('button', { name: 'Start transaction' }).click()
  await expect(page.getByText('Event filing administration permission required')).toBeVisible({ timeout: 15000 })
  record('S15', 'A member without the event-filing grant starts a transaction (screen and API) and tries to complete one', 'Refused: 403 on screen and API',
    `create ${created.status()}, complete ${completed.status()}`, created.status() === 403 && completed.status() === 403, await shot(page, '17-viewer-denied'))

  await page.keyboard.press('Escape')
  await page.goto('/#logout')
  await expect(page.getByLabel('Email address')).toBeVisible({ timeout: 15000 })
  record('S16', 'Sign out', 'Back on the sign-in page', 'Sign-in page shown', true, await shot(page, '18-signed-out'))
})

test('S17 no console errors and no unexpected 4xx/5xx', async () => {
  // The provoked 403 / 409 responses log 'Failed to load resource'; the antd Spin `tip` warning comes from the existing
  // Suspense fallback in App.tsx (pre-existing, development build only).
  const errors = consoleErrors.filter((text) => !/status of (403|409)|\[antd: Spin\] `tip`/.test(text))
  record('S17', 'Review the console and the network log of the whole run', 'No console errors; no 4xx/5xx except the provoked denials and refusals',
    `${errors.length} console error(s), ${badResponses.length} unexpected response(s)${badResponses.length ? `: ${badResponses.join('; ')}` : ''}`,
    errors.length === 0 && badResponses.length === 0)
})
