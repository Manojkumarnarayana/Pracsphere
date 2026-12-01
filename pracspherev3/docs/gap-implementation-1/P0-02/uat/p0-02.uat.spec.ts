/**
 * gap1 P0-02 UAT, Pass A (local): PracBilling invoice maker-checker, actor from the session, header auth refused, ledger and bank load cleanly.
 *
 * Needs the Pass A stack from UAT.md: API (token mode, synthetic DB) at UAT_API_URL, PracBilling / PracLedger / PracBank Vite servers, and the seeded
 * users uat-preparer, uat-approver, uat-nogrant whose password is in PRACFINANCE_UAT_PASSWORD (never written to a file in the repository).
 * Every step appends {step, action, expected, actual, result, screenshot} to uat/results.json, which UAT.md's table is built from.
 */
import { expect, test, type APIRequestContext, type Browser, type Page } from '@playwright/test';
import * as fs from 'node:fs';
import * as path from 'node:path';

const BILLING = process.env.UAT_BILLING_URL ?? 'http://127.0.0.1:47622';
const LEDGER = process.env.UAT_LEDGER_URL ?? 'http://127.0.0.1:47623';
const BANK = process.env.UAT_BANK_URL ?? 'http://127.0.0.1:47624';
const API = process.env.UAT_API_URL ?? 'http://127.0.0.1:47621';
const PASSWORD = process.env.PRACFINANCE_UAT_PASSWORD ?? '';
const SHOTS = path.join(__dirname, 'screenshots');
const RESULTS = path.join(__dirname, 'results.json');
const INV1 = 'UAT-GAP1-P0-02-INV1';

type Row = { step: string; action: string; expected: string; actual: string; result: 'pass' | 'fail'; screenshot: string };
const rows: Row[] = [];

async function record(step: string, action: string, expected: string, check: () => Promise<string>, page?: Page) {
  let actual = '';
  let result: Row['result'] = 'pass';
  try {
    actual = await check();
  } catch (e) {
    actual = (e as Error).message.split('\n')[0];
    result = 'fail';
  }
  let screenshot = '';
  if (page) {
    screenshot = `screenshots/${step}.png`;
    await page.screenshot({ path: path.join(SHOTS, `${step}.png`), fullPage: false });
  }
  rows.push({ step, action, expected, actual, result, screenshot });
  fs.writeFileSync(RESULTS, JSON.stringify(rows, null, 2));
  expect(result, `${step}: ${actual}`).toBe('pass');
}

/** Console errors and unexpected 4xx/5xx of a page. Expected denials are listed by the caller. */
function watch(page: Page) {
  const problems: string[] = [];
  page.on('console', (m) => { if (m.type() === 'error') problems.push(`console: ${m.text()}`); });
  page.on('response', (r) => {
    const url = r.url();
    if (r.status() >= 400 && url.includes('/api/') && !url.endsWith('/api/auth/refresh')) problems.push(`${r.status()} ${r.request().method()} ${new URL(url).pathname}`);
  });
  return problems;
}

async function signIn(page: Page, base: string, user: string) {
  await page.goto(base + '/', { waitUntil: 'domcontentloaded', timeout: 90_000 });
  const form = page.getByRole('form', { name: 'Sign in' });
  const shell = page.locator('.pr-sider, aside, nav').first();
  await form.or(shell).first().waitFor({ timeout: 90_000 });  // the dev server compiles on first load
  if (await form.isVisible()) {
    await page.getByLabel('User name').fill(user);
    await page.getByLabel('Password').fill(PASSWORD);
    await page.getByRole('button', { name: 'Sign in' }).click();
  }
}

async function token(request: APIRequestContext, user: string): Promise<{ token: string; id: string }> {
  const r = await request.post(`${API}/api/auth/login`, { data: { username: user, password: PASSWORD } });
  expect(r.status(), `login ${user}`).toBe(200);
  const body = await r.json();
  return { token: body.access_token, id: body.user.id };
}

async function scope(request: APIRequestContext, bearer: string) {
  const auth = { Authorization: `Bearer ${bearer}` };
  const orgs = await (await request.get(`${API}/api/v1/finance-home/context`, { headers: auth })).json();
  const org = orgs[0].id as string;
  const entities = await (await request.get(`${API}/api/v1/setup/entities`, { headers: { ...auth, 'X-Organisation-Id': org }, params: { organisation_id: org } })).json();
  return { org, entity: entities[0].id as string };
}

function headers(bearer: string, s: { org: string; entity: string }) {
  return { Authorization: `Bearer ${bearer}`, 'X-Organisation-Id': s.org, 'X-Legal-Entity-Id': s.entity };
}

async function newPage(browser: Browser) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  return context.newPage();
}

test.describe.configure({ mode: 'serial' });

test('P0-02 Pass A: invoice maker-checker, session actor, header auth refused', async ({ browser, request }) => {
  test.setTimeout(600_000);
  fs.mkdirSync(SHOTS, { recursive: true });
  expect(PASSWORD, 'PRACFINANCE_UAT_PASSWORD must be set').not.toBe('');

  // 1. sign in -> PracBilling in the AppShell
  const maker = await newPage(browser);
  const makerProblems = watch(maker);
  await signIn(maker, BILLING, 'uat-preparer');
  await record('01-sign-in-shell', 'Sign in as the UAT preparer on PracBilling', 'PracBilling opens in the AppShell (navy sidebar, top bar with the person)', async () => {
    await expect(maker.getByText('PracBilling').first()).toBeVisible({ timeout: 60_000 });
    await expect(maker.getByRole('button', { name: /UAT Preparer/ })).toBeVisible();
    return 'Shell shown with sidebar and "UAT Preparer" in the top bar';
  }, maker);

  // 2. create draft UAT-GAP1-P0-02-INV1 and submit it for approval
  await record('02-create-and-submit', `Create draft ${INV1} in the invoice form, then Submit for Approval`, 'Draft saved; after submit the status tag reads Submitted and a lock notice gives the reason', async () => {
    await maker.goto(`${BILLING}/#/invoices/new`, { waitUntil: 'domcontentloaded' });
    const customer = maker.locator('select').filter({ has: maker.locator('option', { hasText: 'UAT-GAP1-P0-02 Customer' }) }).first();
    await customer.selectOption({ label: 'UAT-GAP1-P0-02 Customer' });
    await maker.getByPlaceholder(/^Auto/).fill(INV1);
    await maker.getByLabel('Item 1').fill('UAT consulting service');
    await maker.getByLabel('HSN 1').fill('998311');
    await maker.getByLabel('Rate 1').fill('10000');
    await maker.getByRole('button', { name: 'Save Draft' }).click();
    await expect(maker.getByRole('heading', { name: INV1 })).toBeVisible({ timeout: 30_000 });
    await maker.getByRole('button', { name: 'Submit for Approval' }).click();
    await expect(maker.getByTestId('approval-lock')).toBeVisible({ timeout: 30_000 });
    await expect(maker.getByText('Submitted').first()).toBeVisible();
    return 'Draft saved, submitted; tag "Submitted"; lock notice shown';
  }, maker);
  const invoiceUrl = maker.url();

  // 3. the preparer cannot approve: disabled button with tooltip, lock reason on screen, API 403
  const makerAuth = await token(request, 'uat-preparer');
  const s = await scope(request, makerAuth.token);
  const invoiceId = invoiceUrl.split('/invoices/')[1].split(/[/?]/)[0];
  await record('03-preparer-blocked', 'As the preparer: look at Approve and Issue; then POST /approve directly', 'Approve and Issue disabled with the maker-checker reason as tooltip and on screen; API answers 403 self_approval_forbidden', async () => {
    const approve = maker.getByRole('button', { name: 'Approve', exact: true });
    await expect(approve).toBeDisabled();
    await expect(approve).toHaveAttribute('title', /maker-checker/);
    await expect(maker.getByRole('button', { name: 'Issue Invoice' })).toBeDisabled();
    await expect(maker.getByTestId('approval-lock')).toContainText('reviewer other than the preparer');
    const r = await request.post(`${API}/api/v1/billing/invoices/${invoiceId}/approve`, { headers: headers(makerAuth.token, s), data: {} });
    const body = await r.json();
    if (r.status() !== 403 || body.error.code !== 'self_approval_forbidden') throw new Error(`API answered ${r.status()} ${body.error?.code}`);
    return 'Buttons disabled with tooltip; notice shows the reason; API 403 self_approval_forbidden';
  }, maker);

  // 4. a second person approves; the tag changes; the approval card names both people
  const checker = await newPage(browser);
  const checkerProblems = watch(checker);
  await signIn(checker, BILLING, 'uat-approver');
  await checker.waitForTimeout(1500);
  await checker.goto(`${BILLING}/#/invoices/${invoiceId}`, { waitUntil: 'domcontentloaded' });
  await record('04-approver-approves', 'Sign in as the UAT approver, open the invoice, click Approve', 'Tag changes to Approved; Approval card lists the preparer (submitted, refused) and the approver (approved)', async () => {
    const approve = checker.getByRole('button', { name: 'Approve', exact: true });
    await expect(approve).toBeEnabled({ timeout: 60_000 });
    await approve.click();
    await expect(checker.getByText(/Approved for issue by UAT Approver/)).toBeVisible({ timeout: 30_000 });
    const events = checker.getByTestId('approval-events');
    await expect(events).toContainText('UAT Preparer');
    await expect(events).toContainText('UAT Approver');
    await expect(events).toContainText('Approval refused');
    return 'Tag Approved; approval card shows UAT Preparer (submitted, refused attempt) and UAT Approver (approved)';
  }, checker);

  // 5. forged approver in the body is ignored
  const checkerAuth = await token(request, 'uat-approver');
  await record('05-forged-approver', 'Second invoice: preparer submits; approver replays approve with decided_by_user_id / approved_by naming the preparer', 'Recorded approver is the signed-in approver, not the body value', async () => {
    const customers = await (await request.get(`${API}/api/v1/billing/customers`, { headers: headers(makerAuth.token, s), params: { legal_entity_id: s.entity } })).json();
    const list = Array.isArray(customers) ? customers : customers.items;
    const cust = list.find((c: { name: string }) => c.name === 'UAT-GAP1-P0-02 Customer');
    const today = new Date().toISOString().slice(0, 10);
    const created = await request.post(`${API}/api/v1/billing/invoices`, { headers: headers(makerAuth.token, s), data: {
      organisation_id: s.org, legal_entity_id: s.entity, customer_id: cust.id, invoice_date: today, number: 'UAT-GAP1-P0-02-INV2',
      lines: [{ item_name: 'UAT service', hsn_sac: '998311', unit: 'LS', quantity: '1', unit_price: '5000', tax_rate: '18' }] } });
    expect(created.status()).toBe(201);
    const inv2 = await created.json();
    expect((await request.post(`${API}/api/v1/billing/invoices/${inv2.id}/submit`, { headers: headers(makerAuth.token, s), data: {} })).status()).toBe(200);
    const r = await request.post(`${API}/api/v1/billing/invoices/${inv2.id}/approve`, { headers: headers(checkerAuth.token, s),
      data: { decided_by_user_id: makerAuth.id, approved_by: 'UAT Preparer' } });
    const body = await r.json();
    if (r.status() !== 200) throw new Error(`approve answered ${r.status()}`);
    if (body.approval.decided_by !== 'UAT Approver') throw new Error(`decided_by is ${body.approval.decided_by}`);
    const last = body.approval.events[body.approval.events.length - 1];
    if (last.actor_user_id !== checkerAuth.id) throw new Error('audit actor is not the signed-in approver');
    await checker.goto(`${BILLING}/#/invoices/${inv2.id}`, { waitUntil: 'domcontentloaded' });
    await expect(checker.getByText(/Approved for issue by UAT Approver/)).toBeVisible({ timeout: 30_000 });
    return 'Approve 200; decided_by "UAT Approver"; audit actor = approver id';
  }, checker);

  // 6. ledger and bank load without console errors
  for (const [step, base, title] of [['06a-ledger', LEDGER, 'PracLedger'], ['06b-bank', BANK, 'PracBank']] as const) {
    const p = await newPage(browser);
    const problems = watch(p);
    await signIn(p, base, 'uat-approver');
    await p.waitForTimeout(6000);
    await record(step, `Open ${title} as the approver`, 'Screen loads, no console errors, no 4xx/5xx', async () => {
      await expect(p.locator('body')).not.toContainText('Sign in to PracFinance');
      if (problems.length) throw new Error(problems.join('; '));
      return 'Loaded; no console errors; no failed API calls';
    }, p);
    await p.context().close();
  }

  // 7. header-only request refused; a person without the grant refused (API and screen)
  await record('07a-header-refused', 'GET /api/v1/billing/invoices with only X-User-Subject / X-Organisation-Id headers', '401 header_auth_disabled', async () => {
    const r = await request.get(`${API}/api/v1/billing/invoices`, { headers: { 'X-User-Subject': 'uat-approver', 'X-Organisation-Id': s.org, 'X-Legal-Entity-Id': s.entity }, params: { legal_entity_id: s.entity } });
    const body = await r.json();
    if (r.status() !== 401 || body.error.code !== 'header_auth_disabled') throw new Error(`${r.status()} ${body.error?.code}`);
    return '401 header_auth_disabled';
  });
  const nograntAuth = await token(request, 'uat-nogrant');
  const denied = await newPage(browser);
  await signIn(denied, BILLING, 'uat-nogrant');
  await denied.waitForTimeout(5000);
  await denied.goto(`${BILLING}/#/invoices/${invoiceId}`, { waitUntil: 'domcontentloaded' });
  await denied.waitForTimeout(5000);
  await record('07b-no-grant-refused', 'Person without any role: API GET of the invoice, and the invoice screen', 'API 403 permission_denied; the screen shows no invoice data', async () => {
    const r = await request.get(`${API}/api/v1/billing/invoices/${invoiceId}`, { headers: headers(nograntAuth.token, s) });
    if (r.status() !== 403) throw new Error(`API answered ${r.status()}`);
    await expect(denied.getByRole('heading', { name: INV1 })).toHaveCount(0);
    return 'API 403; screen does not show the invoice';
  }, denied);
  await denied.context().close();

  // 8. sign-out returns to the sign-in form; no unexpected errors on the maker/checker pages
  await record('08-sign-out', 'Preparer: user menu -> Sign out', 'The sign-in form is shown again', async () => {
    await maker.getByRole('button', { name: /UAT Preparer/ }).click();
    await maker.getByText('Sign out', { exact: true }).filter({ visible: true }).first().click();
    await expect(maker.getByRole('form', { name: 'Sign in' })).toBeVisible({ timeout: 30_000 });
    return 'Sign-in form shown';
  }, maker);
  const expected = (x: string) => /403 POST \/api\/v1\/billing\/invoices\/[^/]+\/approve/.test(x);
  await record('09-console-network', 'Collect console errors and API 4xx/5xx of the preparer and approver pages', 'None, except the expected 403 denial', async () => {
    const all = [...makerProblems, ...checkerProblems].filter((x) => !expected(x));
    if (all.length) throw new Error(all.join('; '));
    return 'None besides expected denials';
  });
});
