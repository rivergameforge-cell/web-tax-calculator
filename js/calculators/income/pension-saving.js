/* ===== 연금저축·IRP 세액공제 계산기 ===== */
const CalcPensionSaving = (() => {

  // 세액공제 한도
  // 연금저축: 최대 600만원 (50세 이상도 동일)
  // IRP 포함 합산 한도: 최대 900만원
  const PENSION_LIMIT = 6_000_000;
  const TOTAL_LIMIT   = 9_000_000;

  // 소득세법 제59조의3. 2027년 청년 우대는 퇴직연금 납입분에만 적용한다.
  function calculate(params) {
    const { annualSalary, pensionAmount = 0, irpAmount = 0, year = 2026, youth, income = 0 } = params;
    if ((!pensionAmount && !irpAmount) || !(annualSalary > 0)) return null;
    const pension = Math.max(0, pensionAmount);
    const irp = Math.max(0, irpAmount);
    const pensionPercent = (income ? income <= 45_000_000 : annualSalary <= 55_000_000) ? 15 : 12;
    const irpPercent = youth && year >= 2027 ? 15 : pensionPercent;
    const pensionEligible = Math.min(pension, PENSION_LIMIT);
    const irpEligible = Math.min(irp, TOTAL_LIMIT - pensionEligible);
    const totalEligible = pensionEligible + irpEligible;
    const pensionExcess = pension - pensionEligible;
    const irpExcess = irp - irpEligible;
    const pensionNational = Math.floor(pensionEligible * pensionPercent / 100);
    const irpNational = Math.floor(irpEligible * irpPercent / 100);
    const nationalCredit = pensionNational + irpNational;
    const pensionCredit = pensionNational + Math.floor(pensionNational / 10);
    const totalCredit = nationalCredit + Math.floor(nationalCredit / 10);
    const label = percent => percent === 15 ? '16.5%' : '13.2%';
    return { year, annualSalary, pension, irp, pensionEligible, irpEligible, totalEligible,
      pensionExcess, irpExcess, totalExcess: pensionExcess + irpExcess,
      rateLabel: label(pensionPercent), irpLabel: label(irpPercent), nationalCredit,
      pensionCredit, irpCredit: totalCredit - pensionCredit, totalCredit, monthlyCredit: Math.floor(totalCredit / 12),
      maxCredit: TOTAL_LIMIT * irpPercent * 11 / 1000, remainingRoom: TOTAL_LIMIT - totalEligible };
  }

  function renderResult(r, container) {
    if (!r) {
      container.innerHTML = `
        <div class="result-empty">
          <div class="result-empty-icon">🏦</div>
          연봉과 납입액을 입력해주세요
        </div>`;
      return;
    }

    container.innerHTML = `
      <div class="breakdown-title">${r.year}년 세액공제 (지방세 포함)</div>
      <div class="breakdown-row">
        <span class="br-label">총급여 (연봉)</span>
        <span class="br-value">${UI.fmtWon(r.annualSalary)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">연금저축 / IRP</span>
        <span class="br-value" style="font-weight:700;color:var(--accent)">${r.rateLabel} / ${r.irpLabel}</span>
      </div>

      <div class="breakdown-row" style="border-top:2px solid var(--border);padding-top:12px;margin-top:8px">
        <span class="br-label" style="font-weight:700">📋 연금저축</span>
        <span class="br-value"></span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">납입액</span>
        <span class="br-value">${UI.fmtWon(r.pension)}</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">공제 대상액 (한도 600만원)</span>
        <span class="br-value">${UI.fmtWon(r.pensionEligible)}</span>
      </div>
      ${r.pensionExcess > 0 ? `
      <div class="breakdown-row indent">
        <span class="br-label" style="color:var(--danger)">한도 초과 (공제 불가)</span>
        <span class="br-value" style="color:var(--danger)">${UI.fmtWon(r.pensionExcess)}</span>
      </div>` : ''}
      <div class="breakdown-row indent">
        <span class="br-label" style="color:var(--success)">세액공제 (${r.rateLabel})</span>
        <span class="br-value" style="color:var(--success);font-weight:700">${UI.fmtWon(r.pensionCredit)}</span>
      </div>

      <div class="breakdown-row" style="border-top:2px solid var(--border);padding-top:12px;margin-top:8px">
        <span class="br-label" style="font-weight:700">📋 IRP (개인형퇴직연금)</span>
        <span class="br-value"></span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">납입액</span>
        <span class="br-value">${UI.fmtWon(r.irp)}</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">공제 대상액 (합산 900만원 한도)</span>
        <span class="br-value">${UI.fmtWon(r.irpEligible)}</span>
      </div>
      ${r.irpExcess > 0 ? `
      <div class="breakdown-row indent">
        <span class="br-label" style="color:var(--danger)">한도 초과 (공제 불가)</span>
        <span class="br-value" style="color:var(--danger)">${UI.fmtWon(r.irpExcess)}</span>
      </div>` : ''}
      <div class="breakdown-row indent">
        <span class="br-label" style="color:var(--success)">세액공제 (${r.irpLabel})</span>
        <span class="br-value" style="color:var(--success);font-weight:700">${UI.fmtWon(r.irpCredit)}</span>
      </div>

      <div class="breakdown-row total" style="margin-top:12px">
        <span class="br-label">총 세액공제</span>
        <span class="br-value">${UI.fmtWon(r.totalCredit)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">월 환산 절세 효과</span>
        <span class="br-value">약 ${UI.fmtWon(r.monthlyCredit)}/월</span>
      </div>
      ${r.remainingRoom > 0 ? `
      <div class="breakdown-row">
        <span class="br-label" style="color:var(--text-muted)">추가 납입 가능 (공제 한도까지)</span>
        <span class="br-value" style="color:var(--text-muted)">${UI.fmtWon(r.remainingRoom)}</span>
      </div>` : ''}
      <div class="breakdown-row">
        <span class="br-label" style="color:var(--text-muted)">IRP만 900만 원 납입 시</span>
        <span class="br-value" style="color:var(--text-muted)">${UI.fmtWon(r.maxCredit)}</span>
      </div>
    `;
  }

  function init() {
    const view = document.getElementById('view-income-pension-saving');
    if (!view) return;

    const resultContainer = view.querySelector('#ps-result');
    view.querySelectorAll('input[type="text"]').forEach(el => UI.bindNumInput(el));

    function getParams() {
      const getVal = id => UI.parseNum(view.querySelector(`#${id}`)?.value || '');
      return {
        year: Number(view.querySelector('#ps-year').value),
        income: getVal('ps-income'),
        youth: view.querySelector('#ps-youth').checked,
        annualSalary: getVal('ps-salary'),
        pensionAmount: getVal('ps-pension'),
        irpAmount: getVal('ps-irp'),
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

    view.querySelector('#ps-copy')?.addEventListener('click', async () => {
      const r = calculate(getParams());
      if (!r) return;
      const rows = [
        { label: '기준 연도', value: `${r.year}년` },
        { label: '총급여', value: UI.fmtWon(r.annualSalary) },
        { label: '연금저축 공제', value: UI.fmtWon(r.pensionCredit) },
        { label: 'IRP 공제', value: UI.fmtWon(r.irpCredit) },
        { label: '총 세액공제', value: UI.fmtWon(r.totalCredit) },
      ];
      await UI.copyText(UI.formatResultForCopy('연금저축·IRP 세액공제', rows));
      UI.toast('복사되었습니다', 'success');
    });
    view.querySelector('#ps-print')?.addEventListener('click', () => UI.printCalc());
    view.querySelector('#ps-reset')?.addEventListener('click', () => {
      view.querySelector('#ps-year').selectedIndex = 0;
      view.querySelectorAll('input[type="checkbox"]').forEach(el => el.checked = false);
      view.querySelectorAll('input[type="text"]').forEach(el => el.value = '');
      renderResult(null, resultContainer);
    });

    doCalc();
  }

  return { init, calculate };
})();
