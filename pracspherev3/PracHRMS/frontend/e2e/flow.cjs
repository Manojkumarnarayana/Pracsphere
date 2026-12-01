/**
 * End-to-end smoke test of PracHRMS against the LOCAL dev stack only (fake PracAuth 8996, fake PracFinance 8997, API 8840, Vite 5841).
 * Start fresh: delete backend/data/dev.db, start tools/dev_stack.py, the API (APP_ENV_FILE=.env.dev) and `npm run dev`,
 * run `python tools/dev_seed.py` once, then:  node e2e/flow.cjs   (needs Playwright with Chromium: npm i -D playwright && npx playwright install chromium)
 * It changes data (check-in, leave, claim, grievance, new hire, walk-in, locks the current month's run), so re-seed before running it again.
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const OUT = process.env.E2E_SHOTS || path.join(__dirname, 'shots');
fs.mkdirSync(OUT, { recursive: true });
const WEB = process.env.E2E_WEB || 'http://127.0.0.1:5841';
const TOKEN = fs.readFileSync(path.join(__dirname, '..', '..', 'backend', 'data', 'dev-kiosk-token.txt'), 'utf8').trim();
let b, step = 0;
// The open run is the current month in India (the seed locks last month and calculates this one).
const MON = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' }).slice(0, 7);
const MON_NAME = new Date(MON + '-15').toLocaleString('en-GB', { month: 'long', year: 'numeric' });
const issues = [];
async function as(user) {
  const ctx = await b.newContext({ viewport: { width: 1366, height: 900 }, acceptDownloads: true });
  const p = await ctx.newPage();
  p.on('console', (m) => { if (m.type() === 'error') issues.push(`${user} console: ${m.text().slice(0, 200)}`); });
  p.on('pageerror', (e) => issues.push(`${user} pageerror: ${e.message.slice(0, 200)}`));
  p.on('response', (r) => { if (r.url().includes('/api/') && r.status() >= 400) issues.push(`${user} HTTP ${r.status()} ${r.request().method()} ${r.url().replace(WEB, '')}`); });
  if (user) {
    await p.goto(`http://127.0.0.1:8996/login?return_to=${encodeURIComponent(WEB + '/login')}&as=${user}@demo.test`);
    await p.waitForURL(WEB + '/');
  }
  return p;
}
const shot = (p, n) => p.screenshot({ path: `${OUT}/flow-${String(++step).padStart(2, '0')}-${n}.png`, fullPage: true });
const ok = (p, t) => p.getByText(t, { exact: false }).first().waitFor({ timeout: 8000 });
const pick = async (p, label, option) => { await p.getByLabel(label, { exact: true }).click(); await p.locator('.ant-select-dropdown:visible .ant-select-item-option').filter({ hasText: option }).first().click(); };

(async () => {
  b = await chromium.launch();
  try {
    // Manoj: check in, apply leave, raise claim, anonymous grievance
    let p = await as('manoj');
    await p.getByRole('button', { name: 'Check in' }).click(); await ok(p, 'Check out'); console.log('manoj checked in');
    await p.goto(WEB + '/leave'); await p.getByRole('tab', { name: 'Apply' }).click();
    await pick(p, 'Leave type', 'Sick leave');
    await p.getByPlaceholder('Start date').click(); await p.getByPlaceholder('Start date').fill('16 Nov 2026'); await p.keyboard.press('Enter');
    await p.getByPlaceholder('End date').fill('16 Nov 2026'); await p.keyboard.press('Enter');
    await p.getByLabel('Reason').fill('Fever');
    await p.getByRole('button', { name: 'Apply' }).last().click(); await ok(p, 'Leave requested'); console.log('manoj applied SL');
    await shot(p, 'manoj-leave');
    await p.goto(WEB + '/claims'); await p.getByRole('button', { name: 'New claim' }).click();
    await p.getByLabel('Title').fill('Courier to ROC');
    await pick(p, 'Category', 'Courier');
    await p.getByLabel('Amount', { exact: true }).fill('300');
    await p.getByLabel('Description').fill('Form filing courier');
    await p.getByRole('button', { name: 'Submit for approval' }).click(); await ok(p, 'Claim saved'); console.log('manoj claim submitted');
    await p.goto(WEB + '/grievances'); await p.getByRole('button', { name: 'Raise a grievance' }).click();
    await p.getByLabel('Subject').fill('Cab late every evening'); await p.getByLabel('What happened').fill('The office cab has been 40 minutes late all week.');
    await p.getByText('Raise anonymously').click(); await p.getByRole('button', { name: 'Submit' }).click(); await ok(p, 'Raised'); console.log('manoj grievance raised (anonymous)');
    await p.context().close();

    // Lucky: approve leave and claim
    p = await as('lucky');
    await p.goto(WEB + '/approvals'); await ok(p, 'Fever').catch(() => {});
    await shot(p, 'lucky-approvals');
    const rows = p.locator('tr', { hasText: 'leave' });
    const n = await rows.count();
    for (let i = 0; i < n; i++) { await p.locator('tr', { hasText: 'leave' }).first().getByRole('button', { name: 'Approve' }).click(); await ok(p, 'Done'); await p.waitForTimeout(500); }
    console.log(`lucky approved ${n} leave request(s)`);
    await p.locator('tr', { hasText: 'Courier to ROC' }).getByRole('button', { name: 'Review' }).click();
    await p.locator('.ant-modal').getByRole('button', { name: 'Approve' }).click(); await ok(p, 'Done'); console.log('lucky approved claim');
    await p.context().close();

    // Hema: grievance visible without name; add a hire; walk-in visitor
    p = await as('hema');
    await p.goto(WEB + '/grievances'); await ok(p, 'Cab late every evening'); await shot(p, 'hema-grievances');
    console.log('hema sees grievance; raised-by cell:', await p.locator('tr', { hasText: 'Cab late' }).locator('td').nth(3).innerText());
    await p.goto(WEB + '/employees'); await p.getByRole('button', { name: 'New employee' }).click();
    await p.getByLabel('First name').fill('Priya'); await p.getByLabel('Last name').fill('Sharma'); await p.getByLabel('Work e-mail').fill('priya@demo.test');
    await pick(p, 'Department', 'Tax'); await pick(p, 'Work location', 'Hyderabad');
    await p.getByRole('button', { name: 'Save' }).click(); await p.waitForURL(/\/employees\/[0-9a-f-]{36}$/); await ok(p, 'Priya Sharma');
    await p.getByRole('tab').first().waitFor(); console.log('hema added Priya; tabs:', (await p.getByRole('tab').allInnerTexts()).join(', ')); await shot(p, 'hema-new-employee');
    await p.getByRole('tab', { name: 'Statutory' }).click(); await p.getByLabel('PAN').fill('ABCPS1234K'); await p.getByLabel('Aadhaar').fill('123412341234');
    await p.getByRole('button', { name: 'Save' }).click(); await ok(p, 'Saved');
    await p.waitForTimeout(1500); console.log('aadhaar field after save:', await p.getByLabel('Aadhaar').inputValue());
    await p.getByRole('button', { name: 'Edit details' }).click();
    await p.locator('.ant-modal').getByLabel('Professional body').click(); await p.locator('.ant-select-dropdown:visible .ant-select-item-option').filter({ hasText: 'ICAI' }).first().click();
    await p.locator('.ant-modal').getByLabel('Membership no.').fill('234567'); await p.locator('.ant-modal').getByRole('button', { name: 'Save' }).click();
    await p.getByRole('tab', { name: 'Overview' }).click(); await ok(p, 'ICAI 234567'); console.log('hema set Priya membership: ICAI 234567');
    await p.goto(WEB + '/visitors'); await p.getByRole('button', { name: 'Add visit' }).click();
    await p.getByLabel('Name').fill('Ravi Teja'); await p.getByLabel('Mobile').fill('9848022338'); await p.getByLabel('Company').fill('Teja Exports');
    await pick(p, 'Host', 'Sai Kumar'); await p.getByText('Walk-in, here now').click();
    await p.locator('.ant-drawer').getByRole('button', { name: 'Save' }).click(); await ok(p, 'Visitor badge'); await shot(p, 'hema-badge');
    console.log('walk-in badge shown');
    await p.context().close();

    // Hema prepares the open run (current month); maker-checker: her Approve is disabled with the reason
    p = await as('hema');
    await p.goto(WEB + '/payroll'); await p.getByRole('link', { name: MON }).click(); await ok(p, 'Net pay');
    await Promise.all([p.waitForResponse((r) => r.url().includes('/calculate') && r.request().method() === 'POST'),
      p.getByRole('button', { name: 'Recalculate' }).click()]);
    await ok(p, 'Calculated');
    if (!(await p.getByRole('button', { name: 'Approve' }).isDisabled())) throw new Error('preparer could approve her own run');
    await ok(p, 'a reviewer other than the preparer'); console.log('hema cannot approve her own run (maker-checker)');
    await p.context().close();

    // Sai: approve as reviewer, lock (early, with a reason, while the month is still running), bank file
    p = await as('sai');
    await p.goto(WEB + '/payroll'); await p.getByRole('link', { name: MON }).click(); await ok(p, 'Net pay');
    await p.getByRole('button', { name: 'Approve' }).click(); await p.locator('.ant-popconfirm').getByRole('button', { name: 'OK' }).click(); await ok(p, 'Approved');
    if (await p.getByRole('button', { name: 'Lock early' }).count()) {
      await p.getByRole('button', { name: 'Lock early' }).click();
      await p.getByLabel('Reason for locking early').fill('Salary paid before month end');
      await p.locator('.ant-modal').getByRole('button', { name: 'Lock early' }).click();
      console.log('locked early with a reason');
    } else {
      await p.getByRole('button', { name: 'Lock', exact: true }).click(); await p.locator('.ant-popconfirm').getByRole('button', { name: 'OK' }).click();
    }
    await ok(p, 'Locked; payslips published');
    await p.waitForTimeout(800); await shot(p, 'sai-run-locked');
    console.log('run checklist:', await p.getByText('/ 4 done').first().innerText());
    await p.getByRole('button', { name: 'Bank file' }).click(); await p.getByPlaceholder(/Reason/).fill('HDFC upload Oct salary');
    const [dl] = await Promise.all([p.waitForEvent('download'), p.locator('.ant-modal').getByRole('button', { name: 'Download' }).click()]);
    const csv = fs.readFileSync(await dl.path(), 'utf8'); console.log('bank file:', dl.suggestedFilename(), csv.split('\n').length - 2, 'rows; header', csv.split('\n')[0]);
    await p.getByRole('tab', { name: 'Journal' }).click(); await ok(p, 'Posted to PracFinance'); await shot(p, 'sai-journal');
    await p.goto(WEB + '/audit'); await ok(p, 'payroll.bank_file'); console.log('audit shows bank file download');
    await p.context().close();

    // Manoj: this month's payslip; restricted pages say so instead of loading forever (UAT D3)
    p = await as('manoj');
    await p.goto(WEB + '/payslips'); await p.getByRole('link', { name: MON_NAME }).click(); await ok(p, 'Net pay');
    await shot(p, 'manoj-payslip'); console.log('manoj payslip:', (await p.getByText(/Paid days/).first().locator('..').innerText()).replace(/\n/g, ' '));
    await p.goto(WEB + '/payroll'); await ok(p, 'Only Payroll Admin can open payroll runs'); console.log('manoj sees the no-access notice on /payroll');
    await p.context().close();

    // Kiosk
    p = await as(null);
    await p.goto(WEB + '/kiosk'); await p.getByLabel('Kiosk token').fill(TOKEN); await p.getByRole('button', { name: 'Save' }).click();
    await ok(p, 'Employee code'); await shot(p, 'kiosk');
    await p.getByLabel('Employee code').fill('E004'); await p.getByLabel('PIN').fill('9999'); await p.getByRole('button', { name: 'Check in / out' }).click();
    await ok(p, 'wrong'); console.log('kiosk wrong pin rejected');
    await p.context().close();
  } catch (e) { console.log('FLOW FAILED at step', step, e.message.split('\n')[0]); process.exitCode = 1; }
  await b.close();
  const unexpected = issues.filter((x) => !x.includes('/api/kiosk/punch') && !x.includes('status of 401'));  // kiosk wrong PIN is expected
  console.log('issues:\n' + (unexpected.join('\n') || 'none'));
  if (unexpected.length) process.exitCode = 1;
})();
