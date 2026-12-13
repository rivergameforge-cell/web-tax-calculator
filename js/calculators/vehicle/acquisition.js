/* ===== 자동차 취득세 계산기 ===== */
const CalcVehicleAcq = (() => {

  // 차종별 취득세율
  const RATES = {
    'passenger':       0.07,   // 비영업용 승용차 7%
    'passenger-biz':   0.04,   // 영업용 승용차 4%
    'light':           0.04,   // 경차 4%
    'truck':           0.05,   // 화물·특수차 5%
    'van9':            0.05,   // 승합(10인 이하) 5%
    'van10':           0.05,   // 승합(11인 이상) 5%
  };

  // 지방세특례제한법 제66·67조. 공포된 일몰 이후 연장을 가정하지 않는다.
  function calculate(params) {
    const { vehicleType, price, ecoType, year = 2026 } = params;
    if (!(price > 0)) return null;
    const rate = RATES[vehicleType] || 0.07;
    const acqTax = Math.floor(price * Math.round(rate * 100) / 100);
    const electric = ecoType === 'electric' && year <= 2026;
    const hydrogen = ecoType === 'hydrogen' && year <= 2027;
    const light = vehicleType === 'light' && year <= 2027;
    const limit = electric || hydrogen ? 1_400_000 : light ? 750_000 : 0;
    const ecoDiscount = Math.min(acqTax, limit);
    const afterDiscount = acqTax - ecoDiscount;
    // 자동차 취득분에는 지방교육세와 농어촌특별세를 더하지 않는다.
    return { year, price, rate, acqTax, ecoLabel: electric || hydrogen ? '친환경차' : '경차',
      ecoDiscount, afterDiscount, totalTax: afterDiscount, params };
  }

  function renderResult(result, container) {
    if (!result) {
      container.innerHTML = `
        <div class="result-empty">
          <div class="result-empty-icon">🚗</div>
          차량 취득가액을 입력해주세요
        </div>`;
      return;
    }

    const r = result;

    container.innerHTML = `
      <div class="breakdown-title">${r.year}년 자동차 취득세 계산 결과</div>
      <div class="breakdown-row">
        <span class="br-label">취득가액</span>
        <span class="br-value">${UI.fmtWon(r.price)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">취득세율</span>
        <span class="br-value"><span class="rate-display">${(r.rate * 100).toFixed(0)}%</span></span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">취득세 산출</span>
        <span class="br-value">${UI.fmtWon(r.acqTax)}</span>
      </div>
      ${r.ecoDiscount > 0 ? `
      <div class="breakdown-row">
        <span class="br-label" style="color:var(--success)">${r.ecoLabel} 감면</span>
        <span class="br-value" style="color:var(--success)">- ${UI.fmtWon(r.ecoDiscount)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">취득세 (감면 후)</span>
        <span class="br-value">${UI.fmtWon(r.afterDiscount)}</span>
      </div>` : ''}
      <div class="breakdown-row total">
        <span class="br-label">최종 납부세액</span>
        <span class="br-value">${UI.fmtWon(r.totalTax)}</span>
      </div>
    `;
  }

  function init() {
    const view = document.getElementById('view-vehicle-acquisition');
    if (!view) return;

    const resultContainer = view.querySelector('#vacq-result');
    const btnCopy  = view.querySelector('#vacq-copy');
    const btnPrint = view.querySelector('#vacq-print');
    const btnReset = view.querySelector('#vacq-reset');

    view.querySelectorAll('input[type="text"]').forEach(el => UI.bindNumInput(el));

    function getParams() {
      return {
        year: Number(view.querySelector('#vacq-year').value),
        vehicleType: view.querySelector('#vacq-type')?.value || 'passenger',
        price:       UI.parseNum((view.querySelector('#vacq-price')?.value || '').replace(/,/g, '')),
        ecoType:     view.querySelector('#vacq-eco')?.value || 'none',
      };
    }

    const doCalc = UI.debounce(() => {
      const result = calculate(getParams());
      renderResult(result, resultContainer);
    }, 200);

    view.querySelectorAll('input, select').forEach(el => el.addEventListener('change', doCalc));
    view.querySelectorAll('input[type="text"]').forEach(el => el.addEventListener('input', doCalc));

    if (btnCopy) {
      btnCopy.addEventListener('click', async () => {
        const r = calculate(getParams());
        if (!r) return;
        await UI.copyText(UI.formatResultForCopy(`${r.year}년 자동차 취득세 계산`, [
          { label: '취득가액', value: UI.fmtWon(r.price) },
          { label: '취득세', value: UI.fmtWon(r.afterDiscount) },
          { label: '최종 납부세액', value: UI.fmtWon(r.totalTax) },
        ]));
        UI.toast('복사되었습니다', 'success');
      });
    }
    if (btnPrint) btnPrint.addEventListener('click', () => UI.printCalc());
    if (btnReset) {
      btnReset.addEventListener('click', () => {
        view.querySelector('#vacq-year').selectedIndex = 0;
        view.querySelectorAll('input[type="text"]').forEach(el => el.value = '');
        const typeSel = view.querySelector('#vacq-type');
        if (typeSel) typeSel.value = 'passenger';
        const ecoSel = view.querySelector('#vacq-eco');
        if (ecoSel) ecoSel.value = 'none';
        renderResult(null, resultContainer);
      });
    }

    doCalc();
  }

  return { init, calculate };
})();
