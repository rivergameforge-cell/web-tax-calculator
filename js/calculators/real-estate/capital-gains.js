/* ===== 양도소득세 계산기 ===== */
const CalcCapitalGains = (() => {

  // 누진세율표 (2026년 기준, 과세표준 구간, 세율, 누진공제)
  const TAX_BRACKETS = [
    { limit: 14_000_000,  rate: 0.06,  deduction: 0 },
    { limit: 50_000_000,  rate: 0.15,  deduction: 1_260_000 },
    { limit: 88_000_000,  rate: 0.24,  deduction: 5_760_000 },
    { limit: 150_000_000, rate: 0.35,  deduction: 15_440_000 },
    { limit: 300_000_000, rate: 0.38,  deduction: 19_940_000 },
    { limit: 500_000_000, rate: 0.40,  deduction: 25_940_000 },
    { limit: 1_000_000_000, rate: 0.42, deduction: 35_940_000 },
    { limit: Infinity,    rate: 0.45,  deduction: 65_940_000 },
  ];

  function calcProgressiveTax(taxBase) {
    if (taxBase <= 0) return 0;
    for (const bracket of TAX_BRACKETS) {
      if (taxBase <= bracket.limit) {
        return Math.floor(taxBase * Math.round(bracket.rate * 100) / 100) - bracket.deduction;
      }
    }
    return 0;
  }

  // 소득세법 제95조 경과 규정. 2028년에는 일반주택만 보유·거주 중 큰 쪽을 쓴다.
  function deductionPercent(year, held, lived, single) {
    if (held < 3) return 0;
    if (year <= 2027) {
      if (single && lived >= 2) return 4 * (Math.min(10, held) + Math.min(10, lived));
      return 2 * Math.min(15, held);
    }
    if (single && lived >= 2) {
      if (year === 2028) return 6 * Math.min(10, lived) + 2 * Math.min(10, held);
      return 8 * Math.min(10, lived);
    }
    const residence = lived >= 2 ? 2 * Math.min(15, lived) : 0;
    return Math.max(residence, year === 2028 ? Math.min(15, held) : 0);
  }

  function calculate(params) {
    const { salePrice, buyPrice, expenses = 0, holdYears = 0, holdMonths = 0,
      residYears = 0, year = 2026, houseCount = 1, isAdjusted, isOneHousehold,
      related, relocation, filing2027 } = params;
    if (!(salePrice > 0 && buyPrice > 0)) return null;
    if (![salePrice, buyPrice, expenses].every(Number.isSafeInteger)) {
      return { error: '금액을 원 단위 정수로 입력해 주세요.' };
    }
    if (![holdYears, holdMonths, residYears].every(n => Number.isInteger(n) && n >= 0)
        || holdMonths > 11 || residYears > holdYears) {
      return { error: '보유·거주 기간은 만 연수로 입력하고, 거주기간은 보유기간 이내로 입력해 주세요.' };
    }
    const single = isOneHousehold && houseCount === 1;
    const eligible = single && holdYears >= 2 && (!isAdjusted || residYears >= 2);
    const gain = salePrice - buyPrice - expenses;
    const isExempt = eligible && salePrice <= 1_200_000_000;
    const taxableGainBeforeLtc = gain <= 0 || isExempt ? 0 : eligible
      ? Number(BigInt(gain) * BigInt(salePrice - 1_200_000_000) / BigInt(salePrice)) : gain;
    const isHeavy = Boolean(isAdjusted && houseCount >= 2);
    const interim = holdYears >= 2 && (year === 2027 || (year === 2026 && filing2027));
    const surchargePercent = !isHeavy ? 0 : (interim ? [5, 10] :
      year === 2028 && holdYears >= 2 ? [10, 15] : [20, 30])[houseCount >= 3 ? 1 : 0];
    const percent = isHeavy ? 0 : deductionPercent(year, holdYears, residYears, single);
    const limit = year <= 2027 ? Infinity : year === 2028 ? 2_000_000_000 : 1_000_000_000;
    const rawDeduction = Math.floor(taxableGainBeforeLtc * percent / 100);
    const ltcAmount = Math.min(limit, rawDeduction);
    const netGain = taxableGainBeforeLtc - ltcAmount;
    const basicDeduction = year >= 2027 && single && residYears >= 10 && salePrice <= 3_000_000_000
      && !related ? 25_000_000 : 2_500_000;
    const taxBase = Math.max(0, netGain - basicDeduction);
    const surcharge = Math.floor(taxBase * surchargePercent / 100);
    const progressive = calcProgressiveTax(taxBase) + surcharge;
    const shortPercent = holdYears < 1 ? 70 : holdYears < 2 ? 60 : 0;
    const shortTax = Math.floor(taxBase * shortPercent / 100);
    const beforeRelief = Math.max(progressive, shortTax);
    let relief = 0;
    if (single && !related && residYears >= 5 && [2027, 2028].includes(year)
        && ['senior', 'buyer'].includes(relocation)) {
      const senior = relocation === 'senior';
      const [rate, cap] = year === 2027 ? (senior ? [50, 5] : [25, 2]) : (senior ? [30, 3] : [15, 1]);
      relief = Math.min(Math.floor(beforeRelief * rate / 100), cap * 100_000_000);
    }
    const taxAmount = beforeRelief - relief;
    const localTax = Math.floor(taxAmount / 10);
    return { year, gain, taxableGainBeforeLtc, ltcRate: percent / 100, ltcAmount, capped: rawDeduction > limit,
      netGain, basicDeduction, taxBase, taxAmount, relief, surchargeRate: surchargePercent / 100,
      surchargeAmount: progressive >= shortTax ? surcharge : 0, isHeavy, localTax, total: taxAmount + localTax,
      specialRate: shortTax > progressive ? shortPercent / 100 : null, isExempt, params };
  }

  function options(view, prefix) {
    const field = key => view.querySelector(`#${prefix}-${key}`);
    return {
      year: Number(field('year').value),
      related: field('related').checked,
      filing2027: field('filing').checked,
      relocation: field('move').value,
      isAdjusted: field('adjusted').checked,
      residYears: Number(field('resid-years').value),
    };
  }

  function renderResult(result, container) {
    if (!result) {
      container.innerHTML = `<div class="result-empty"><div class="result-empty-icon">🏠</div>양도가액과 취득가액을 입력해주세요</div>`;
      return;
    }

    if (result.error) { container.textContent = result.error; return; }
    if (result.isExempt) {
      container.innerHTML = `
        <div class="breakdown-title">${result.year}년 양도소득세 추정</div>
        <div style="padding:24px 16px;text-align:center">
          <div class="exempt-badge">✅ 1세대1주택 비과세</div>
          <p style="margin-top:12px;font-size:13px;color:var(--text-secondary)">양도가액 12억 이하 1세대1주택으로 양도소득세가 비과세됩니다.</p>
        </div>`;
      return;
    }

    const { gain, ltcRate, ltcAmount, netGain, basicDeduction, taxBase, taxAmount, surchargeRate, surchargeAmount, isHeavy, localTax, total, specialRate } = result;

    // 세율 표시 문자열
    let rateLabel;
    if (specialRate) {
      rateLabel = `${(specialRate * 100).toFixed(0)}% 단기양도세율`;
    } else if (isHeavy) {
      rateLabel = `누진세율 + ${(surchargeRate * 100).toFixed(0)}%p 중과`;
    } else {
      rateLabel = '누진세율';
    }

    container.innerHTML = `
      <div class="breakdown-title">${result.year}년 양도소득세 추정</div>
      ${isHeavy && !specialRate ? `<div class="notice-box warning" style="margin-bottom:8px;font-size:12px">⚠️ 다주택자 중과세율 적용 — 기본세율 +${(surchargeRate*100).toFixed(0)}%p, 장기보유특별공제 배제</div>` : ''}
      <div class="breakdown-row">
        <span class="br-label">양도차익</span>
        <span class="br-value">${UI.fmtWon(gain)}</span>
      </div>
      ${gain !== result.taxableGainBeforeLtc ? `<div class="breakdown-row"><span class="br-label">과세 대상 차익</span><span class="br-value">${UI.fmtWon(result.taxableGainBeforeLtc)}</span></div>` : ''}
      ${ltcRate > 0 ? `
      <div class="breakdown-row">
        <span class="br-label">${result.year >= 2028 ? "장기거주 소득공제" : "장기보유특별공제"} (${(ltcRate*100).toFixed(0)}%${result.capped ? " · 한도 적용" : ""})</span>
        <span class="br-value" style="color:var(--success)">- ${UI.fmtWon(ltcAmount)}</span>
      </div>` : ''}
      ${isHeavy ? `
      <div class="breakdown-row">
        <span class="br-label">장기보유특별공제</span>
        <span class="br-value" style="color:var(--text-muted)">중과 적용으로 배제</span>
      </div>` : ''}
      <div class="breakdown-row">
        <span class="br-label">양도소득금액</span>
        <span class="br-value">${UI.fmtWon(netGain)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">기본공제</span>
        <span class="br-value" style="color:var(--success)">- ${UI.fmtWon(basicDeduction)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">과세표준</span>
        <span class="br-value">${UI.fmtWon(taxBase)}</span>
      </div>
      ${result.relief ? `<div class="breakdown-row"><span class="br-label">비수도권 이주 감면</span><span class="br-value">- ${UI.fmtWon(result.relief)}</span></div>` : ''}
      <div class="breakdown-row">
        <span class="br-label">양도소득세 (${rateLabel})</span>
        <span class="br-value">${UI.fmtWon(taxAmount)}</span>
      </div>
      ${isHeavy && surchargeAmount > 0 ? `
      <div class="breakdown-row" style="padding-left:16px;font-size:12px">
        <span class="br-label" style="color:var(--text-muted)">└ 중과 추가세액 (${(surchargeRate*100).toFixed(0)}%p)</span>
        <span class="br-value" style="color:var(--danger)">${UI.fmtWon(surchargeAmount)}</span>
      </div>` : ''}
      <div class="breakdown-row">
        <span class="br-label">지방소득세 (10%)</span>
        <span class="br-value">${UI.fmtWon(localTax)}</span>
      </div>
      <div class="breakdown-row total">
        <span class="br-label">예상 합계</span>
        <span class="br-value">${UI.fmtWon(total)}</span>
      </div>
    `;
  }

  function init() {
    const view = document.getElementById('view-real-estate-capital-gains');
    if (!view) return;

    const btnCopy = view.querySelector('#cg-copy');
    const btnPrint = view.querySelector('#cg-print');
    const btnReset = view.querySelector('#cg-reset');
    const resultContainer = view.querySelector('#cg-result');

    view.querySelectorAll('input[type="text"]').forEach(el => UI.bindNumInput(el));

    function getParams() {
      const getVal = id => UI.parseNum((view.querySelector(`#${id}`)?.value || '').replace(/,/g, ''));
      const getNum = id => parseFloat(view.querySelector(`#${id}`)?.value || '0') || 0;
      const getCheck = id => view.querySelector(`#${id}`)?.checked || false;

      return {
        salePrice: getVal('cg-sale-price'),
        buyPrice: getVal('cg-buy-price'),
        expenses: getVal('cg-expenses'),
        holdYears: getNum('cg-hold-years'),
        holdMonths: getNum('cg-hold-months'),
        ...options(view, 'cg'),
        isOneHousehold: getCheck('cg-one-household'),
        houseCount: parseInt(view.querySelector('input[name="cg-house-count"]:checked')?.value || '1'),
      };
    }

    const doCalc = UI.debounce(() => {
      const params = getParams();
      const result = calculate(params);
      renderResult(result, resultContainer);
    }, 200);

    view.querySelectorAll('input').forEach(el => el.addEventListener('change', doCalc));
    view.querySelectorAll('input[type="text"], input[type="number"]').forEach(el => el.addEventListener('input', doCalc));
    view.querySelectorAll('select').forEach(el => el.addEventListener('change', doCalc));

    if (btnCopy) {
      btnCopy.addEventListener('click', async () => {
        const result = calculate(getParams());
        if (!result || result.error) return;
        const rows = result.isExempt
          ? [{ label: '과세 여부', value: '1세대1주택 비과세' }]
          : [
            { label: '양도차익', value: UI.fmtWon(result.gain) },
            { label: '양도소득세', value: UI.fmtWon(result.taxAmount) },
            { label: '지방소득세', value: UI.fmtWon(result.localTax) },
            { label: '예상 합계', value: UI.fmtWon(result.total) },
          ];
        await UI.copyText(UI.formatResultForCopy(`${result.year}년 양도소득세 계산`, rows));
        UI.toast('복사되었습니다', 'success');
      });
    }

    if (btnPrint) btnPrint.addEventListener('click', () => UI.printCalc());

    if (btnReset) {
      btnReset.addEventListener('click', () => {
        view.querySelectorAll('input[type="text"]').forEach(el => el.value = '');
        view.querySelectorAll('input[type="number"]').forEach(el => el.value = '');
        view.querySelectorAll('input[type="checkbox"]').forEach(el => el.checked = false);
        view.querySelectorAll('select').forEach(el => el.selectedIndex = 0);
        view.querySelector('input[name="cg-house-count"][value="1"]').checked = true;
        renderResult(null, resultContainer);
      });
    }

    doCalc();
  }

  return { init, calculate, options };
})();
