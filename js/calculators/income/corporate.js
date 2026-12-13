/* ===== 법인세 계산기 ===== */
const CalcCorporate = (() => {

  // 2026년 기준 법인세 누진 구간 (2025년 세법개정, 전 구간 1%p 인상)
  const BRACKETS = [
    { limit: 200_000_000,         rate: 0.10, deduction: 0 },
    { limit: 20_000_000_000,      rate: 0.20, deduction: 20_000_000 },
    { limit: 300_000_000_000,     rate: 0.22, deduction: 420_000_000 },
    { limit: Infinity,            rate: 0.25, deduction: 9_420_000_000 },
  ];

  const BRACKET_LABELS = ['2억 이하 (10%)', '200억 이하 (20%)', '3,000억 이하 (22%)', '3,000억 초과 (25%)'];

  // 지방소득세: 법인세의 10%
  const LOCAL_TAX_RATE = 0.10;

  function calculate(params) {
    const { income, isSme } = params;
    if (!income || income <= 0) return null;

    // 적용 구간 찾기
    let bracketIdx = 0;
    for (let i = 0; i < BRACKETS.length; i++) {
      if (income <= BRACKETS[i].limit) { bracketIdx = i; break; }
      if (i === BRACKETS.length - 1) bracketIdx = i;
    }

    const bracket = BRACKETS[bracketIdx];
    const corpTax = Math.floor(income * bracket.rate - bracket.deduction);
    const localTax = Math.floor(corpTax * LOCAL_TAX_RATE);
    // 지방우대는 기본공제분에만 적용하고 지방소득세 과세표준은 그대로 둔다.
    const factor = params.year >= 2027 && [11, 13, 15].includes(params.region) ? params.region : 10;
    const credit = Math.min(corpTax, Math.floor((params.base || 0) * factor / 10) + (params.extra || 0));
    const totalTax = corpTax - credit + localTax;
    const effectiveRate = income > 0 ? totalTax / income : 0;

    return {
      income, credit,
      isSme,
      bracketLabel: BRACKET_LABELS[bracketIdx],
      appliedRate: bracket.rate,
      corpTax,
      localTax,
      totalTax,
      effectiveRate,
    };
  }

  function renderResult(result, container) {
    if (!result) {
      container.innerHTML = `
        <div class="result-empty">
          <div class="result-empty-icon">🏢</div>
          과세표준을 입력하면 법인세가 계산됩니다
        </div>`;
      return;
    }

    const {
      income, isSme, bracketLabel, appliedRate,
      corpTax, localTax, totalTax, effectiveRate,
    } = result;

    container.innerHTML = `
      <div class="breakdown-title">법인세 계산 결과</div>
      <div class="breakdown-row">
        <span class="br-label">과세표준</span>
        <span class="br-value">${UI.fmtWon(income)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">적용 세율 구간</span>
        <span class="br-value"><span class="rate-display">${bracketLabel}</span></span>
      </div>
      ${isSme ? `
      <div class="breakdown-row sub">
        <span class="br-label" style="color:var(--text-muted);font-size:0.85em">중소기업 해당</span>
        <span class="br-value"></span>
      </div>` : ''}
      <div class="breakdown-row">
        <span class="br-label">법인세 산출세액</span>
        <span class="br-value">${UI.fmtWon(corpTax)}</span>
      </div>
      ${result.credit ? `<div class="breakdown-row"><span class="br-label">법인세 세액공제</span><span class="br-value">- ${UI.fmtWon(result.credit)}</span></div>` : ''}
      <div class="breakdown-row">
        <span class="br-label">법인지방소득세</span>
        <span class="br-value">${UI.fmtWon(localTax)}</span>
      </div>
      <div class="breakdown-row total">
        <span class="br-label">공제 후 추정 합계</span>
        <span class="br-value">${UI.fmtWon(totalTax)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">실효세율</span>
        <span class="br-value"><span class="rate-display">${(effectiveRate * 100).toFixed(2)}%</span></span>
      </div>
    `;
  }

  function init() {
    const view = document.getElementById('view-income-corporate');
    if (!view) return;

    const elIncome = view.querySelector('#corp-income');
    const elSme    = view.querySelector('#corp-is-sme');
    const resultContainer = view.querySelector('#corp-result');
    const btnCopy  = view.querySelector('#corp-copy');
    const btnPrint = view.querySelector('#corp-print');
    const btnReset = view.querySelector('#corp-reset');

    view.querySelectorAll('input[type="text"]').forEach(el => UI.bindNumInput(el));

    function getParams() {
      return {
        year: Number(view.querySelector('#corp-year').value),
        region: Number(view.querySelector('#corp-region').value),
        base: UI.parseNum(view.querySelector('#corp-base').value),
        extra: UI.parseNum(view.querySelector('#corp-extra').value),
        income: UI.parseNum((elIncome?.value || '').replace(/,/g, '')),
        isSme:  elSme?.checked || false,
      };
    }

    const doCalc = UI.debounce(() => {
      renderResult(calculate(getParams()), resultContainer);
    }, 200);

    view.querySelectorAll('input, select').forEach(el =>
      el.addEventListener(el.type === 'checkbox' ? 'change' : 'input', doCalc)
    );

    if (btnCopy) {
      btnCopy.addEventListener('click', async () => {
        const result = calculate(getParams());
        if (!result) return;
        await UI.copyText(UI.formatResultForCopy('법인세', [
          { label: '과세표준', value: UI.fmtWon(result.income) },
          { label: '적용 세율', value: result.bracketLabel },
          { label: '법인세 산출세액', value: UI.fmtWon(result.corpTax) },
          { label: '법인세 세액공제', value: UI.fmtWon(result.credit) },
          { label: '법인지방소득세', value: UI.fmtWon(result.localTax) },
          { label: '공제 후 추정 합계', value: UI.fmtWon(result.totalTax) },
          { label: '실효세율', value: (result.effectiveRate * 100).toFixed(2) + '%' },
        ]));
        UI.toast('계산 결과가 복사되었습니다', 'success');
      });
    }

    if (btnPrint) btnPrint.addEventListener('click', () => UI.printCalc());

    if (btnReset) {
      btnReset.addEventListener('click', () => {
        view.querySelectorAll('input[type="text"]').forEach(el => el.value = '');
        view.querySelectorAll('select').forEach(el => el.selectedIndex = 0);
        if (elSme) elSme.checked = false;
        renderResult(null, resultContainer);
      });
    }

    doCalc();
  }

  return { init, calculate };
})();
