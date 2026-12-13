/* ===== 자동차 살 때 총 비용 계산기 ===== */
const CalcVehicleBuying = (() => {

  function calculate(params) {
    const { salePrice, vehicleType, isUsed, year = 2026 } = params;
    if (!(salePrice > 0)) return null;
    const ecoType = vehicleType === 'electric' ? 'electric' : params.ecoType;
    const isLight = vehicleType === 'light';
    const hasExcise = !isUsed && ['passenger', 'electric'].includes(vehicleType);
    const reduced = year === 2026 && params.exciseRate === 0.035;
    // 입력한 신차가는 세금·감면 반영 후 가격. 이미 적용된 감면을 두 번 빼지 않는다.
    const detail = hasExcise ? CalcVehicleExcise.calculate({ purchasePrice: salePrice, ecoType, year, reduced }) : null;
    const vat = isUsed ? 0 : detail?.vat ?? Math.floor(salePrice / 11);
    const factoryPrice = detail?.factoryPrice ?? salePrice - vat;
    const acq = CalcVehicleAcq.calculate({ price: salePrice - vat, ecoType, year,
      vehicleType: vehicleType === 'van' ? 'van10' : vehicleType });
    const totalAcqTax = acq.totalTax;

    // ── 3단계: 공채·등록 비용 (근사치) ──
    const bondRate = isLight ? 0.01 : (vehicleType === 'passenger' || vehicleType === 'electric') ? 0.05 : 0.03;
    const bondFace = Math.floor(salePrice * bondRate);
    const bondDiscount = Math.floor(bondFace * 0.07);

    const registrationFee = 15_000;
    const plateFee = 12_000;

    // ── 합계: 판매가 + 추가 비용 ──
    const totalExtraCost = totalAcqTax + bondDiscount + registrationFee + plateFee;

    return {
      year, salePrice, vehicleType, ecoType, isUsed, factoryPrice, vat,
      exciseRate: reduced ? 0.035 : 0.05, exciseTax: detail?.exciseTax, cut: detail?.cut,
      exciseDiscount: detail?.ecoDiscount, exciseAfter: detail?.exciseAfter, eduTax: detail?.educationTax,
      acqRate: acq.rate, acqTax: acq.acqTax, acqDiscount: acq.ecoDiscount, totalAcqTax,
      bondDiscount, registrationFee, plateFee, totalExtraCost, grandTotal: salePrice + totalExtraCost,
      isLight, hasExcise, noExcise: !hasExcise,
    };
  }

  function renderResult(r, container) {
    if (!r) {
      container.innerHTML = `<div class="result-empty"><div class="result-empty-icon">🚗</div>차량 가격을 입력해주세요</div>`;
      return;
    }

    const exciseLabel = `${(r.exciseRate * 100).toFixed(1)}%`;

    container.innerHTML = `
      <div class="breakdown-title">${r.year}년 자동차 구매 총 비용</div>
      <div class="breakdown-row">
        <span class="br-label">${r.isUsed ? '매입가격' : '차량 판매가격'}</span>
        <span class="br-value">${UI.fmtWon(r.salePrice)}</span>
      </div>
      ${!r.isUsed && r.hasExcise ? `
      <div class="breakdown-row" style="border-top:1px dashed var(--border);padding-top:8px;margin-top:4px">
        <span class="br-label" style="color:var(--text-muted);font-size:13px">↳ 판매가 내역 (이미 포함)</span>
        <span class="br-value"></span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">공장출고가</span>
        <span class="br-value">${UI.fmtWon(r.factoryPrice)}</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">개별소비세 (${r.cut ? "한시 인하 반영" : exciseLabel})</span>
        <span class="br-value">${UI.fmtWon(r.exciseTax)}</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">교육세 (개소세의 30%)</span>
        <span class="br-value">${UI.fmtWon(r.eduTax)}</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">부가가치세 (10%)</span>
        <span class="br-value">${UI.fmtWon(r.vat)}</span>
      </div>
      ${r.exciseDiscount > 0 ? `
      <div class="breakdown-row" style="border-top:1px dashed var(--border);padding-top:8px">
        <span class="br-label" style="color:var(--success)">친환경차 개소세 감면</span>
        <span class="br-value" style="color:var(--success)">- ${UI.fmtWon(r.exciseDiscount)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">감면 후 개별소비세</span>
        <span class="br-value" style="font-weight:700">${UI.fmtWon(r.exciseAfter)}</span>
      </div>` : ''}` : ''}
      ${!r.isUsed && r.noExcise ? `
      <div class="breakdown-row indent" style="border-top:1px dashed var(--border);padding-top:8px">
        <span class="br-label" style="color:var(--text-muted);font-size:13px">↳ 개소세 면제 차종</span>
        <span class="br-value"></span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">공장출고가 (부가세 전)</span>
        <span class="br-value">${UI.fmtWon(r.factoryPrice)}</span>
      </div>
      <div class="breakdown-row indent">
        <span class="br-label">부가가치세 (10%)</span>
        <span class="br-value">${UI.fmtWon(r.vat)}</span>
      </div>` : ''}
      <div class="breakdown-row" style="border-top:2px solid var(--border);padding-top:12px;margin-top:8px">
        <span class="br-label" style="font-weight:700">📋 추가로 내야 할 비용</span>
        <span class="br-value"></span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">취득세 (${(r.acqRate * 100).toFixed(0)}%)</span>
        <span class="br-value">${UI.fmtWon(r.acqTax)}</span>
      </div>
      ${r.acqDiscount > 0 ? `
      <div class="breakdown-row indent">
        <span class="br-label">취득세 감면</span>
        <span class="br-value" style="color:var(--success)">- ${UI.fmtWon(r.acqDiscount)}</span>
      </div>` : ''}
      <div class="breakdown-row">
        <span class="br-label">취득세 소계</span>
        <span class="br-value">${UI.fmtWon(r.totalAcqTax)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">공채할인비 (추정)</span>
        <span class="br-value">≈ ${UI.fmtWon(r.bondDiscount)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">등록수수료 + 번호판</span>
        <span class="br-value">${UI.fmtWon(r.registrationFee + r.plateFee)}</span>
      </div>
      <div class="breakdown-row total">
        <span class="br-label">총 예상 비용 (차량가 + 등록비)</span>
        <span class="br-value">${UI.fmtWon(r.grandTotal)}</span>
      </div>
    `;
  }

  function init() {
    const view = document.getElementById('view-vehicle-buying');
    if (!view) return;

    const resultContainer = view.querySelector('#vbuy-result');
    view.querySelectorAll('input[type="text"]').forEach(el => UI.bindNumInput(el));

    function getParams() {
      const getVal = id => UI.parseNum(view.querySelector(`#${id}`)?.value || '');
      const exciseRate = view.querySelector('#vbuy-excise-cut')?.checked ? 0.035 : 0.05;
      return {
        year: Number(view.querySelector('#vbuy-year').value),
        salePrice: getVal('vbuy-price'),
        vehicleType: view.querySelector('#vbuy-type')?.value || 'passenger',
        ecoType: view.querySelector('#vbuy-eco')?.value || 'none',
        isUsed: view.querySelector('#vbuy-used')?.checked || false,
        exciseRate,
      };
    }

    function updateType() {
      view.querySelector('#vbuy-excise-cut').disabled = view.querySelector('#vbuy-year').value !== '2026';
      const electric = view.querySelector('#vbuy-type').value === 'electric';
      const eco = view.querySelector('#vbuy-eco');
      if (eco.disabled && !electric) eco.value = 'none';
      eco.disabled = electric;
      if (electric) eco.value = 'electric';
    }
    view.querySelector('#vbuy-type').addEventListener('change', updateType);
    view.querySelector('#vbuy-year').addEventListener('change', updateType);
    const doCalc = UI.debounce(() => {
      const result = calculate(getParams());
      renderResult(result, resultContainer);
    }, 200);

    view.querySelectorAll('input, select').forEach(el => {
      el.addEventListener('input', doCalc);
      el.addEventListener('change', doCalc);
    });

    // 복사·인쇄·초기화
    view.querySelector('#vbuy-copy')?.addEventListener('click', async () => {
      const r = calculate(getParams());
      if (!r) return;
      const rows = [
        { label: '기준 연도', value: `${r.year}년` },
        { label: '차량 판매가격', value: UI.fmtWon(r.salePrice) },
        { label: '추가 등록비용', value: UI.fmtWon(r.totalExtraCost) },
        { label: '총 예상 비용', value: UI.fmtWon(r.grandTotal) },
      ];
      await UI.copyText(UI.formatResultForCopy('자동차 구매 총 비용', rows));
      UI.toast('복사되었습니다', 'success');
    });
    view.querySelector('#vbuy-print')?.addEventListener('click', () => UI.printCalc());
    view.querySelector('#vbuy-reset')?.addEventListener('click', () => {
      view.querySelectorAll('input[type="text"]').forEach(el => el.value = '');
      view.querySelectorAll('select').forEach(el => el.selectedIndex = 0);
      view.querySelector('#vbuy-eco').disabled = false;
      view.querySelector('#vbuy-excise-cut').disabled = false;
      view.querySelectorAll('input[type="checkbox"]').forEach(el => el.checked = false);
      renderResult(null, resultContainer);
    });

    doCalc();
  }

  return { init, calculate };
})();
