// PLAYWRIGHT_CHANNEL=chrome node tests/tax_reform_browser.cjs [base URL]
const { chromium, expect } = require('playwright/test');
const assert = require('node:assert/strict');
const base = process.argv[2] || 'http://127.0.0.1:8736';
const cases = [
  ['income/rent-credit', 'rent-credit', { 'rc-year': 2027, 'rc-salary': 60000000, 'rc-rent': 1500000, 'rc-youth': true }, '2,380,000원'],
  ['income/pension-saving', 'ps', { year: 2027, salary: 60000000, pension: 6000000, irp: 3000000, youth: true }, '1,287,000원'],
  ['income/employment', 'emp', { year: 2027, 'annual-pay': 60000000, rent: 16000000, irp: 3000000, youth: true }, '2,380,000원'],
  ['income/freelancer', 'freelancer', { 'fl-year': 2027, 'fl-revenue': 1000000 }, '22,000원'],
  ['income/corporate', 'corp', { year: 2027, income: 200000000, region: 13, base: 10000000, extra: 2000000 }, '7,000,000원'],
  ['income/vat', 'vat', { year: 2027, sales: 10000000, card: 10000000 }, '870,000원'],
  ['real-estate/comprehensive', 'comp', { year: 2027, price: 2000000000, 'one-house': true }, '560,000,000원'],
  ['real-estate/capital-gains', 'cg', { year: 2028, 'sale-price': 2000000000, 'buy-price': 1000000000, 'hold-years': 10, 'resid-years': 2, 'one-household': true }, '128,000,000원'],
  ['real-estate/total-cost', 'tc', { year: 2028, 'sell-price': 2000000000, 'sell-buyprice': 1000000000, 'sell-years': 10, 'resid-years': 2 }, '128,000,000원'],
  ['real-estate/rental-income', 'rental', { year: 2027, income: 10000000, single: true }, '비과세'],
  ['vehicle/excise', 'vexcise', { year: 2027, price: 114290000, eco: 'electric' }, '2,000,000원'],
  ['vehicle/acquisition', 'vacq', { year: 2026, price: 30000000, eco: 'electric' }, '700,000원'],
  ['vehicle/buying', 'vbuy', { year: 2027, price: 114290000, type: 'electric' }, '2,000,000원'],
  ['inherit/gift', 'gift', { year: 2027, amount: 1100000000, trust: 1100000000 }, '1,000,000,000원'],
  ['inherit/inheritance', 'inh', { period: 'new', 'total-asset': 50000000000, business: 50000000000, years: 20 }, '40,000,000,000원'],
  ['income/interest-dividend', 'intdiv', { isa: true, interest: 40000000 }, '비과세 수익'],
  ['stocks/dividend', 'sdiv', { isa: true, amount: 40000000 }, '비과세 수익'],
];
async function main() {
  const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL });
  const errors = [];
  const page = await browser.newPage({ viewport: { width: 390, height: 880 } });
  page.setDefaultTimeout(4500);
  page.on('pageerror', err => errors.push(err.message));
  await page.route('**/*', r => r.request().url().startsWith(base) ? r.continue() : r.abort());
  try {
    for (const [route, id, fields, target] of cases) {
      let expected;
      for (const url of [`${base}/${route}.html`, `${base}/#${route}`]) {
        await page.goto(url, { waitUntil: 'domcontentloaded' });
        const result = page.locator(`#${id}${id === 'tc' ? '-sell' : ''}-result`);
        if (id === 'tc') await page.locator('[name="tc-mode"][value="sell"]').check({ force: true });
        for (const [key, val] of Object.entries(fields)) {
          const field = page.locator('#' + (['rent-credit', 'freelancer'].includes(id) ? key : id + '-' + key));
          if (val === true) await field.check({ force: true });
          else if (await field.evaluate(el => el.tagName === 'SELECT')) await field.selectOption(String(val));
          else await field.fill(String(val));
        }
        await expect(result).toContainText(target);
        const text = await result.innerText();
        assert.doesNotMatch(text, /NaN|undefined|Infinity/);
        if (expected) assert.equal(text, expected, route);
        expected = text;
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false, route);
        await page.locator('#' + id + '-reset').click();
        await expect(result).not.toContainText(target);
        assert.deepEqual(errors, []);
      }
      console.log('PASS', route);
    }
  } finally {
    await browser.close();
  }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
