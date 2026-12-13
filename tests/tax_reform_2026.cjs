// Run with node tests/tax_reform_2026.cjs. Exercise the browser modules in one shared realm.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const context = vm.createContext({});
function load(route) {
  const src = fs.readFileSync(path.join(__dirname, '../js/calculators', route + '.js'), 'utf8');
  return vm.runInContext(src + '\n' + src.match(/const (Calc\w+) =/)[1], context);
}
let count = 0;
function eq(actual, expected) { assert.equal(actual, expected); count++; }
const E = 100_000_000;
const house = load('real-estate/comprehensive').calculate;
const home = { assetType: 'house', houseCount: 1, isOneHouse: true, publicPrice: 20 * E };
eq(house(home).taxBase, 480_000_000);
eq(house({ ...home, year: 2027, publicPrice: 14 * E }).totalTax, 0);
eq(house({ ...home, year: 2027, publicPrice: 14 * E + 1 }).taxBase, 140_000_000);
eq(house({ ...home, year: 2027, resident: true }).taxBase, 420_000_000);
eq(house({ ...home, year: 2027, isOneHouse: false, joint: true }).basicDeduction, 6 * E);
eq(house({ ...home, year: 2027, houseCount: 2, residentPrice: 12 * E }).basicDeduction, 7 * E);
eq(house({ ...home, year: 2027, houseCount: 2, publicPrice: 9 * E }).totalTax, 0);
const high = { ...home, publicPrice: 100 * E, age: 71, holdYears: 15, residYears: 15 };
eq(house({ ...high, year: 2027 }).discount, 8_000_000);
eq(house({ ...high, year: 2028 }).discount, 6_000_000);
eq(house({ ...home, year: 2027, holdYears: 15, residYears: 10 }).discount, 1_328_000);
eq(house({ ...home, year: 2028, holdYears: 15 }).discount, 0);
eq(house({ ...home, propertyCredit: 1_000_000 }).comprehensiveTax, 1_760_000);
eq(house({ assetType: 'land-general', publicPrice: 20 * E }).totalTax, 18_000_000);
eq(house({ assetType: 'land-special', publicPrice: 280 * E }).totalTax, 120_000_000);
for (const [year, houseCount, expected] of [[2026, 1, 3_600_000], [2027, 1, 3_600_000],
    [2027, 3, 3_600_000], [2028, 1, 3_600_000]]) {
  const r = house({ ...home, year, houseCount, publicPrice: year === 2026 ? 22 * E :
    (houseCount === 1 ? 18 : 10) * E, ratio: 100 });
  eq(r.grossTax, expected);
}
const sale = load('real-estate/capital-gains').calculate;
const selling = load('real-estate/total-cost').calculateSelling;
const one = { salePrice: 20 * E, buyPrice: 10 * E, isOneHousehold: true, holdYears: 10, residYears: 2 };
for (const [year, pct] of [[2026, 48], [2027, 48], [2028, 32], [2029, 16]]) {
  const r = sale({ ...one, year });
  eq(r.ltcRate, pct / 100);
  eq(r.total, selling({ ...one, year, houseCount: 1, sellPrice: one.salePrice }).totalTax);
}
eq(sale({ ...one, year: 2027, residYears: 10, salePrice: 30 * E }).basicDeduction, 25_000_000);
eq(sale({ ...one, year: 2027, residYears: 10, salePrice: 30 * E + 1 }).basicDeduction, 2_500_000);
eq(sale({ ...one, year: 2027, residYears: 10, related: true }).basicDeduction, 2_500_000);
eq(sale({ ...one, year: 2029, residYears: 10, salePrice: 100 * E }).ltcAmount, 10 * E);
eq(sale({ ...one, year: 2028, residYears: 10, salePrice: 100 * E }).ltcAmount, 20 * E);
eq(sale({ ...one, year: 2027, residYears: 5, relocation: 'senior' }).relief, 19_955_000);
eq(sale({ ...one, year: 2028, houseCount: 2 }).ltcRate, 0.10);
eq(sale({ ...one, year: 2029, houseCount: 2 }).ltcRate, 0.04);
eq(sale({ ...one, salePrice: 12 * E }).isExempt, true);
eq(sale({ ...one, salePrice: 9 * E }).total, 0);
for (const [year, two, three] of [[2026, .2, .3], [2027, .05, .1], [2028, .10, .15], [2029, .2, .3]]) {
  for (const [houseCount, expected] of [[2, two], [3, three]]) {
    const r = sale({ ...one, year, houseCount, isAdjusted: true });
    eq(r.surchargeRate, expected);
    eq(r.ltcAmount, 0);
  }
}
eq(sale({ ...one, houseCount: 2, isAdjusted: true, filing2027: true }).surchargeRate, 0.05);
eq(sale({ ...one, year: 2028, holdYears: 2 }).ltcRate, 0);
eq(sale({ ...one, year: 2029, holdYears: 3 }).ltcRate, .16);
eq(sale({ ...one, year: 2027, holdYears: 1, residYears: 1 }).specialRate, .6);
eq(sale({ ...one, year: 2028, holdYears: 3, residYears: 2 }).ltcRate, .18);
const rent = load('income/rent-credit').calculate;
const lease = { annualSalary: 60_000_000, monthlyRent: 1_500_000, months: 12, youth: true };
eq(rent(lease).taxCredit, 1_500_000);
eq(rent({ ...lease, year: 2027 }).taxCredit, 2_380_000);
eq(rent({ ...lease, year: 2030 }).taxCredit, 2_100_000);
eq(rent({ ...lease, year: 2027, income: 70_000_001 }).taxCredit, 0);
eq(rent({ ...lease, annualSalary: 55_000_000, income: 45_000_001 }).rate, 0.15);
const saving = load('income/pension-saving').calculate;
const emp = load('income/employment').calculate;
const pay = { ...lease, annualPay: lease.annualSalary, pensionAmount: 6_000_000, irpAmount: 3_000_000,
  rent: 18_000_000, spouseDeduction: true, spouseIncome: 7_500_000, wagesOnly: true, isa: 20_000_000 };
eq(saving(pay).totalCredit, 1_188_000);
eq(saving({ ...pay, year: 2027 }).totalCredit, 1_287_000);
eq(emp(pay).personalCount, 1);
const e = emp({ ...pay, year: 2027 });
eq(e.personalCount, 2);
eq(e.otherDeduction, 2_000_000);
eq(e.rentCredit, 2_380_000);
eq(e.pensionCredit, 1_170_000);
const free = load('income/freelancer').calculate;
const fee = { revenue: 1_000_000, familyCount: 1, expenseType: 'it' };
eq(free(fee).totalWithholding, 33_000);
eq(free({ ...fee, year: 2027 }).totalWithholding, 22_000);
eq(free({ ...fee, year: 2027, yearEnd: true }).totalWithholding, 33_000);
const vat = load('income/vat').calculate;
const retail = { taxType: 'general', salesAmount: 10 * E, cardSales: 10 * E, year: 2027 };
eq(vat(retail).cardCredit, 10_000_000);
eq(vat({ ...retail, usedCredit: 9_000_000 }).cardCredit, 1_000_000);
eq(vat({ ...retail, year: 2028 }).cardCredit, 5_000_000);
eq(vat({ ...retail, purchaseAmount: 11 * E }).vatPayable, -10_000_000);
eq(vat({ ...retail, taxType: 'simplified', salesAmount: 40_000_000 }).cardCredit, 0);
const corp = load('income/corporate').calculate;
eq(corp({ income: 2 * E, year: 2027, region: 13, base: 10_000_000, extra: 2_000_000 }).totalTax, 7_000_000);
const inherit = load('inherit/inheritance').calculate;
const biz = { totalAsset: 1500 * E, businessAsset: 1300 * E, businessYears: 19 };
eq(inherit(biz).businessDeduction, 300 * E);
eq(inherit({ ...biz, reformed: true }).businessDeduction, 0);
eq(inherit({ ...biz, reformed: true, businessYears: 20 }).businessDeduction, 400 * E);
eq(inherit({ ...biz, reformed: true, businessYears: 60 }).businessDeduction, 1000 * E);
const gift = load('inherit/gift').calculate;
eq(gift({ giftAmount: 11 * E, trust: 11 * E, year: 2027, trustUsed: 4 * E }).trustExcluded, 6 * E);
const rental = load('real-estate/rental-income').calculate;
const landlord = { rentalIncome: 10_000_000, taxMethod: 'separate', singleExempt: true, nonresident: true };
eq(rental(landlord).totalTax, 0);
eq(rental({ ...landlord, year: 2027 }).totalTax, 770_000);
eq(load('income/interest-dividend').calculate({ isa: true, interestAmount: E }).totalTax, 0);
eq(load('stocks/dividend').calculate({ isa: true, dividendAmount: E, source: 'domestic' }).totalTax, 0);
const car = load('vehicle/excise');
const acq = load('vehicle/acquisition').calculate;
const purchase = load('vehicle/buying').calculate;
for (const [year, electric, hydrogen, hybrid] of [[2026, 300, 400, 70], [2027, 200, 300, 0],
    [2028, 100, 150, 0], [2029, 0, 0, 0]]) {
  for (const [ecoType, cap] of Object.entries({ electric, hydrogen, hybrid })) {
    const detail = car.forwardCalc(E, ecoType, year);
    const salePrice = detail.finalPrice;
    eq(detail.ecoDiscount, cap * 10_000);
    eq(car.calculate({ purchasePrice: salePrice, ecoType, year }).factoryPrice, E);
    const cost = purchase({ salePrice, year, ecoType, vehicleType: 'passenger' });
    eq(cost.exciseDiscount, detail.ecoDiscount);
    eq(cost.grandTotal, salePrice + cost.totalExtraCost);
    eq(cost.totalAcqTax, acq({ price: salePrice - detail.vat, year, ecoType, vehicleType: 'passenger' }).totalTax);
  }
}
console.log(`${count} tax reform assertions passed`);
