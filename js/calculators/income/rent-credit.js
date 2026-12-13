/* ===== 월세 세액공제 계산기 ===== */
const CalcRentCredit = (() => {

  // 조세특례제한법 제95조의2. 종합소득 미입력은 근로소득만 있는 경우.
  function calculate(params) {
    const { annualSalary, monthlyRent, months = 12, year = 2026, youth, income = 0 } = params;
    if (!(annualSalary > 0 && monthlyRent > 0)) return null;
    const annualRent = monthlyRent * months;
    if (annualSalary > 80_000_000 || income > 70_000_000) {
      return { year, annualSalary, monthlyRent, months, annualRent, eligible: false, taxCredit: 0,
        reason: '총급여 8천만 원 또는 종합소득금액 7천만 원을 초과합니다.' };
    }
    const preferential = youth && year >= 2027 && year <= 2029;
    const percent = preferential || (annualSalary <= 55_000_000 && income <= 45_000_000) ? 17 : 15;
    const limit = year >= 2027 ? 14_000_000 : 10_000_000;
    const eligibleAmount = Math.min(annualRent, limit);
    const taxCredit = Math.floor(eligibleAmount * percent / 100);
    return { year, annualSalary, monthlyRent, months, annualRent, eligible: true,
      limit, rate: percent / 100, rateLabel: `${percent}%`, eligibleAmount, excessAmount: annualRent - eligibleAmount,
      taxCredit, monthlyCredit: Math.floor(taxCredit / 12), maxCredit: limit * percent / 100 };
  }

  function renderResult(r, container) {
    if (!r) {
      container.innerHTML = `
        <div class="result-empty">
          <div class="result-empty-icon">🏠</div>
          총급여와 월세를 입력해주세요
        </div>`;
      return;
    }

    if (!r.eligible) {
      container.innerHTML = `
        <div class="breakdown-title">${r.year}년 월세 세액공제</div>
        <div class="breakdown-row">
          <span class="br-label">총급여</span>
          <span class="br-value">${UI.fmtWon(r.annualSalary)}</span>
        </div>
        <div class="breakdown-row">
          <span class="br-label">연간 월세</span>
          <span class="br-value">${UI.fmtWon(r.annualRent)}</span>
        </div>
        <div class="notice-box" style="margin-top:16px;border-left-color:var(--danger)">
          <strong style="color:var(--danger)">공제 불가:</strong> ${r.reason}
        </div>`;
      return;
    }

    container.innerHTML = `
      <div class="breakdown-title">${r.year}년 월세 세액공제</div>

      <div class="breakdown-row">
        <span class="br-label">총급여 (연봉)</span>
        <span class="br-value">${UI.fmtWon(r.annualSalary)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">적용 공제율</span>
        <span class="br-value" style="font-weight:700;color:var(--accent)">${r.rateLabel}</span>
      </div>

      <div class="breakdown-row" style="border-top:2px solid var(--border);padding-top:12px;margin-top:8px">
        <span class="br-label" style="font-weight:700">📋 월세 납입 내역</span>
        <span class="br-value"></span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">월 임대료</span>
        <span class="br-value">${UI.fmtWon(r.monthlyRent)}</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">납입 개월수</span>
        <span class="br-value">${r.months}개월</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">연간 월세 합계</span>
        <span class="br-value">${UI.fmtWon(r.annualRent)}</span>
      </div>

      <div class="breakdown-row" style="border-top:2px solid var(--border);padding-top:12px;margin-top:8px">
        <span class="br-label" style="font-weight:700">📋 공제 계산</span>
        <span class="br-value"></span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">공제 대상액 (한도 ${UI.fmtWon(r.limit)})</span>
        <span class="br-value">${UI.fmtWon(r.eligibleAmount)}</span>
      </div>
      ${r.excessAmount > 0 ? `
      <div class="breakdown-row indent">
        <span class="br-label" style="color:var(--danger)">한도 초과 (공제 불가)</span>
        <span class="br-value" style="color:var(--danger)">${UI.fmtWon(r.excessAmount)}</span>
      </div>` : ''}

      <div class="breakdown-row total" style="margin-top:12px">
        <span class="br-label">월세 세액공제</span>
        <span class="br-value">${UI.fmtWon(r.taxCredit)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">월 환산 절세 효과</span>
        <span class="br-value">약 ${UI.fmtWon(r.monthlyCredit)}/월</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label" style="color:var(--text-muted)">최대 공제 가능액 (${UI.fmtWon(r.limit)} 납입 시)</span>
        <span class="br-value" style="color:var(--text-muted)">${UI.fmtWon(r.maxCredit)}</span>
      </div>

      <div class="notice-box" style="margin-top:16px">
        <strong>공제 요건:</strong> 무주택 세대주(또는 세대원), 국민주택규모(85㎡) 이하 또는 기준시가 4억원 이하 주택
      </div>
    `;
  }

  function init() {
    const view = document.getElementById('view-income-rent-credit');
    if (!view) return;

    const resultContainer = view.querySelector('#rent-credit-result');
    view.querySelectorAll('input[type="text"]').forEach(el => UI.bindNumInput(el));

    function getParams() {
      const getVal = id => UI.parseNum(view.querySelector(`#${id}`)?.value || '');
      return {
        year: Number(view.querySelector('#rc-year').value),
        income: getVal('rc-income'),
        youth: view.querySelector('#rc-youth').checked,
        annualSalary: getVal('rc-salary'),
        monthlyRent: getVal('rc-rent'),
        months: Math.max(1, Math.min(12, parseInt(view.querySelector('#rc-months')?.value) || 12)),
      };
    }

    const doCalc = UI.debounce(() => {
      const result = calculate(getParams());
      renderResult(result, resultContainer);
    }, 200);

    view.querySelectorAll('input, select').forEach(el => {
      el.addEventListener('input', doCalc);
      el.addEventListener('change', doCalc);
    });

    view.querySelector('#rent-credit-copy')?.addEventListener('click', async () => {
      const r = calculate(getParams());
      if (!r || !r.eligible) return;
      const rows = [
        { label: '기준 연도', value: `${r.year}년` },
        { label: '총급여', value: UI.fmtWon(r.annualSalary) },
        { label: '연간 월세', value: UI.fmtWon(r.annualRent) },
        { label: '공제율', value: r.rateLabel },
        { label: '월세 세액공제', value: UI.fmtWon(r.taxCredit) },
      ];
      await UI.copyText(UI.formatResultForCopy('월세 세액공제', rows));
      UI.toast('복사되었습니다', 'success');
    });
    view.querySelector('#rent-credit-print')?.addEventListener('click', () => UI.printCalc());
    view.querySelector('#rent-credit-reset')?.addEventListener('click', () => {
      view.querySelector('#rc-year').selectedIndex = 0;
      view.querySelectorAll('input[type="checkbox"]').forEach(el => el.checked = false);
      view.querySelectorAll('input[type="text"]').forEach(el => el.value = '');
      const monthsInput = view.querySelector('#rc-months');
      if (monthsInput) monthsInput.value = '12';
      renderResult(null, resultContainer);
    });

    doCalc();
  }

  return { init, calculate };
})();
