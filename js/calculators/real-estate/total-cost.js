/* ===== 부동산 총 비용 계산기 (집 살 때 / 집 팔 때) ===== */
const CalcTotalCost = (() => {

  // ── 취득세율 (1주택 기준, 2026년) ──
  function getAcqRate(price, houseCount, isAdjusted) {
    if (houseCount >= 3) return isAdjusted ? 0.12 : 0.08;
    if (houseCount === 2) return isAdjusted ? 0.08 : getOneHouseRate(price);
    return getOneHouseRate(price);
  }

  function getOneHouseRate(price) {
    if (price <= 600_000_000) return 0.01;
    if (price <= 900_000_000) return 0.01 + (price - 600_000_000) / 300_000_000 * 0.02;
    return 0.03;
  }

  function getRuralTaxInfo(houseCount, isAdjusted) {
    if (houseCount === 2 && isAdjusted)  return { rate: 0.006, applyArea: true };
    if (houseCount === 3 && isAdjusted)  return { rate: 0.010, applyArea: true };
    if (houseCount === 3 && !isAdjusted) return { rate: 0.006, applyArea: true };
    if (houseCount >= 4)                 return { rate: 0.010, applyArea: true };
    return { rate: 0.002, applyArea: true };
  }

  function calcAcqEduTax(price, acqTax, acqRate) {
    if (acqRate >= 0.08) return Math.floor(price * 0.004);
    return Math.floor(acqTax * 0.1);
  }

  // ── 중개보수율 (매매) ──
  const COMM_RATES = [
    [50_000_000, 6, 250_000],
    [200_000_000, 5, 800_000],
    [900_000_000, 4],
    [1_200_000_000, 5],
    [1_500_000_000, 6],
    [Infinity, 7],
  ];

  function getCommission(price) {
    const [, perMille, maxFee] = COMM_RATES.find(([limit]) => price < limit);
    return Math.min(Math.floor(price * perMille / 1000), maxFee ?? Infinity);
  }

  // ── 인지세 ──
  function getStampTax(price) {
    if (price <= 100_000_000) return 0;
    if (price <= 1_000_000_000) return 150_000;
    return 350_000;
  }

  // ===== 집 살 때 계산 =====
  function calculateBuying(params) {
    const { price, area, houseCount, isAdjusted } = params;
    if (!price || price <= 0) return null;

    const acqRate = getAcqRate(price, houseCount, isAdjusted);
    const acqTax = Math.floor(price * acqRate);

    const eduTax = calcAcqEduTax(price, acqTax, acqRate);

    const ruralInfo = getRuralTaxInfo(houseCount, isAdjusted);
    const ruralTax = (ruralInfo.applyArea && area <= 85)
      ? 0
      : Math.floor(price * ruralInfo.rate);

    const stampTax = getStampTax(price);
    const commission = getCommission(price);
    const commVat = Math.floor(commission * 0.1);

    // 법무사 비용 (등기 대행, 근사치)
    const legalFee = price <= 300_000_000 ? 400_000 :
                     price <= 600_000_000 ? 500_000 :
                     price <= 1_000_000_000 ? 700_000 : 1_000_000;

    // 국민주택채권 매입할인비 (근사: 매매가 × 비율 × 할인율)
    const bondRate = price <= 200_000_000 ? 0.013 :
                     price <= 500_000_000 ? 0.021 :
                     price <= 1_000_000_000 ? 0.031 : 0.037;
    const bondDiscount = Math.floor(price * bondRate * 0.08); // 할인율 약 8%

    const totalTax = acqTax + eduTax + ruralTax;
    const totalCost = totalTax + stampTax + commission + commVat + legalFee + bondDiscount;

    return {
      price, acqRate, acqTax, eduTax, ruralTax, stampTax,
      commission, commVat, legalFee, bondDiscount,
      totalTax, totalCost,
    };
  }

  // ===== 집 팔 때 계산 =====
  function calculateSelling(params) {
    const { sellPrice, buyPrice, holdYears, houseCount, expenses } = params;
    if (!sellPrice || sellPrice <= 0 || !buyPrice) return null;

    const sale = CalcCapitalGains.calculate({ ...params, salePrice: sellPrice, isOneHousehold: houseCount === 1 });
    if (!sale || sale.error) return sale;
    const commission = getCommission(sellPrice);
    const commVat = Math.floor(commission / 10);
    return {
      sellPrice, buyPrice, gain: sale.gain, holdYears, expenses: expenses || 0, year: sale.year,
      taxableGainBeforeLtc: sale.taxableGainBeforeLtc, longTermDed: sale.ltcRate, longTermAmount: sale.ltcAmount,
      basicDeduction: sale.basicDeduction, taxBase: sale.taxBase, incomeTax: sale.taxAmount, localTax: sale.localTax,
      commission, commVat, totalTax: sale.total, totalCost: sale.total + commission + commVat,
      exempt: sale.isExempt, noGain: sale.gain <= 0,
    };
  }

  function renderBuyResult(r, container) {
    if (!r) {
      container.innerHTML = `<div class="result-empty"><div class="result-empty-icon">🏠</div>매매가격을 입력해주세요</div>`;
      return;
    }
    container.innerHTML = `
      <div class="breakdown-title">집 살 때 예상 비용</div>
      <div class="breakdown-row">
        <span class="br-label">매매가격</span>
        <span class="br-value">${UI.fmtWon(r.price)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">취득세 (${(r.acqRate * 100).toFixed(1)}%)</span>
        <span class="br-value">${UI.fmtWon(r.acqTax)}</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">지방교육세</span>
        <span class="br-value">${UI.fmtWon(r.eduTax)}</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">농어촌특별세</span>
        <span class="br-value">${UI.fmtWon(r.ruralTax)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">세금 소계</span>
        <span class="br-value">${UI.fmtWon(r.totalTax)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">인지세</span>
        <span class="br-value">${UI.fmtWon(r.stampTax)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">중개보수</span>
        <span class="br-value">${UI.fmtWon(r.commission)}</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">중개보수 부가세</span>
        <span class="br-value">${UI.fmtWon(r.commVat)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">법무사·등기 비용 (추정)</span>
        <span class="br-value">≈ ${UI.fmtWon(r.legalFee)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">국민주택채권 할인비 (추정)</span>
        <span class="br-value">≈ ${UI.fmtWon(r.bondDiscount)}</span>
      </div>
      <div class="breakdown-row total">
        <span class="br-label">총 예상 부대비용</span>
        <span class="br-value">${UI.fmtWon(r.totalCost)}</span>
      </div>
    `;
  }

  function renderSellResult(r, container) {
    if (r?.error) { container.textContent = r.error; return; }
    if (!r) {
      container.innerHTML = `<div class="result-empty"><div class="result-empty-icon">💰</div>매도·매수 가격을 입력해주세요</div>`;
      return;
    }

    const exemptBadge = r.exempt ? `<div class="exempt-badge">✅ 1주택 비과세 대상</div>` : '';

    container.innerHTML = `
      <div class="breakdown-title">${r.year}년 집 팔 때 예상 비용</div>
      ${exemptBadge}
      <div class="breakdown-row">
        <span class="br-label">매도가격</span>
        <span class="br-value">${UI.fmtWon(r.sellPrice)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">취득가격</span>
        <span class="br-value" style="color:var(--success)">- ${UI.fmtWon(r.buyPrice)}</span>
      </div>
      ${r.expenses > 0 ? `
      <div class="breakdown-row">
        <span class="br-label">필요경비</span>
        <span class="br-value" style="color:var(--success)">- ${UI.fmtWon(r.expenses)}</span>
      </div>` : ''}
      <div class="breakdown-row">
        <span class="br-label">양도차익</span>
        <span class="br-value">${r.noGain ? '0원 (차익 없음)' : UI.fmtWon(r.gain)}</span>
      </div>
      ${!r.noGain && !r.exempt ? `
      ${r.longTermAmount > 0 ? `
      <div class="breakdown-row">
        <span class="br-label">${r.year >= 2028 ? "장기거주 소득공제" : "장기보유특별공제"} (${(r.longTermDed * 100).toFixed(0)}%)</span>
        <span class="br-value" style="color:var(--success)">- ${UI.fmtWon(r.longTermAmount)}</span>
      </div>` : ''}
      <div class="breakdown-row">
        <span class="br-label">기본공제</span>
        <span class="br-value" style="color:var(--success)">- ${UI.fmtWon(r.basicDeduction)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">과세표준</span>
        <span class="br-value">${UI.fmtWon(r.taxBase)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">양도소득세</span>
        <span class="br-value">${UI.fmtWon(r.incomeTax)}</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">지방소득세 (10%)</span>
        <span class="br-value">${UI.fmtWon(r.localTax)}</span>
      </div>` : ''}
      <div class="breakdown-row">
        <span class="br-label">중개보수</span>
        <span class="br-value">${UI.fmtWon(r.commission)}</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">중개보수 부가세</span>
        <span class="br-value">${UI.fmtWon(r.commVat)}</span>
      </div>
      <div class="breakdown-row total">
        <span class="br-label">총 예상 비용</span>
        <span class="br-value">${UI.fmtWon(r.totalCost)}</span>
      </div>
    `;
  }

  // ===== 초기화 =====
  function init() {
    const view = document.getElementById('view-real-estate-total-cost');
    if (!view) return;

    const buyPanel = view.querySelector('#tc-buy-panel');
    const sellPanel = view.querySelector('#tc-sell-panel');
    const buyResult = view.querySelector('#tc-buy-result');
    const sellResult = view.querySelector('#tc-sell-result');

    // 모드 토글
    const modeRadios = view.querySelectorAll('input[name="tc-mode"]');
    modeRadios.forEach(r => r.addEventListener('change', () => {
      const mode = view.querySelector('input[name="tc-mode"]:checked')?.value;
      if (mode === 'buy') {
        UI.show(buyPanel); UI.hide(sellPanel);
        UI.show(buyResult); UI.hide(sellResult);
      } else {
        UI.hide(buyPanel); UI.show(sellPanel);
        UI.show(sellResult); UI.hide(buyResult);
      }
    }));

    // 숫자 입력 바인딩
    view.querySelectorAll('input[type="text"]').forEach(el => UI.bindNumInput(el));

    function currentPurchase() {
      const getVal = id => UI.parseNum(view.querySelector(`#${id}`)?.value || '');
      return calculateBuying({
        price: getVal('tc-buy-price'),
        area: parseFloat(view.querySelector('#tc-buy-area')?.value || '60'),
        houseCount: parseInt(view.querySelector('#tc-buy-houses')?.value || '1'),
        isAdjusted: view.querySelector('#tc-buy-adjusted')?.checked || false,
      });
    }
    const doBuyCalc = UI.debounce(() => {
      renderBuyResult(currentPurchase(), buyResult);
    }, 200);

    function currentSale() {
      const getVal = id => UI.parseNum(view.querySelector(`#${id}`)?.value || '');
      return calculateSelling({
        ...CalcCapitalGains.options(view, 'tc'),
        sellPrice: getVal('tc-sell-price'),
        buyPrice: getVal('tc-sell-buyprice'),
        holdYears: parseInt(view.querySelector('#tc-sell-years')?.value || '0'),
        houseCount: parseInt(view.querySelector('#tc-sell-houses')?.value || '1'),
        expenses: getVal('tc-sell-expenses'),
      });
    }
    const doSellCalc = UI.debounce(() => {
      renderSellResult(currentSale(), sellResult);
    }, 200);

    // 이벤트 바인딩
    view.querySelectorAll('#tc-buy-panel input, #tc-buy-panel select').forEach(el => {
      el.addEventListener('input', doBuyCalc);
      el.addEventListener('change', doBuyCalc);
    });
    view.querySelectorAll('#tc-sell-panel input, #tc-sell-panel select').forEach(el => {
      el.addEventListener('input', doSellCalc);
      el.addEventListener('change', doSellCalc);
    });

    // 복사·인쇄·초기화
    view.querySelector('#tc-copy')?.addEventListener('click', async () => {
      const mode = view.querySelector('input[name="tc-mode"]:checked')?.value;
      let rows, title;
      if (mode === 'buy') {
        const r = currentPurchase();
        if (!r) return;
        title = '집 살 때 총 비용';
        rows = [
          { label: '매매가격', value: UI.fmtWon(r.price) },
          { label: '세금 소계', value: UI.fmtWon(r.totalTax) },
          { label: '총 예상 부대비용', value: UI.fmtWon(r.totalCost) },
        ];
      } else {
        const r = currentSale();
        if (!r || r.error) return;
        title = `${r.year}년 집 팔 때 총 비용`;
        rows = [
          { label: '양도차익', value: UI.fmtWon(r.gain) },
          { label: '양도소득세', value: UI.fmtWon(r.incomeTax) },
          { label: '총 예상 비용', value: UI.fmtWon(r.totalCost) },
        ];
      }
      await UI.copyText(UI.formatResultForCopy(title, rows));
      UI.toast('복사되었습니다', 'success');
    });
    view.querySelector('#tc-print')?.addEventListener('click', () => UI.printCalc());
    view.querySelector('#tc-reset')?.addEventListener('click', () => {
      view.querySelectorAll('input[type="text"]').forEach(el => el.value = '');
      view.querySelectorAll('input[type="number"]').forEach(el => el.value = el.defaultValue);
      view.querySelectorAll('select').forEach(el => el.selectedIndex = 0);
      view.querySelectorAll('input[type="checkbox"]').forEach(el => el.checked = false);
      renderBuyResult(null, buyResult);
      renderSellResult(null, sellResult);
    });

    // 초기 상태
    UI.show(buyPanel); UI.hide(sellPanel);
    UI.show(buyResult); UI.hide(sellResult);
    doBuyCalc();
    doSellCalc();
  }

  return { init, calculateSelling };
})();
