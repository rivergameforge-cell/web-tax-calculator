/* ===== 종합부동산세 계산기 (2026년 및 국회 의결분) ===== */
const CalcComprehensive = (() => {

  // 국회예산정책처 나보포커스 187호 표 2. 구간은 억 원, 세율은 만분율.
  const houseLimits = [3, 6, 12, 25, 50, 94];
  const rates = {
    general: [50, 70, 100, 130, 150, 200, 270],
    heavy:   [50, 70, 100, 200, 300, 400, 500],
    interim: [50, 70, 130, 150, 200, 270, 350],
    unified: [50, 70, 130, 200, 300, 400, 500],
  };

  function bracketTax(base, limits, table) {
    let prev = 0, tax = 0;
    for (const [i, rate] of table.entries()) {
      const end = Math.min(base, (limits[i] ?? Infinity) * 100_000_000);
      tax += (end - prev) * rate;
      if (end === base) break;
      prev = end;
    }
    return Math.floor(tax / 10000);
  }

  const durationRate = years => years >= 15 ? 50 : years >= 10 ? 40 : years >= 5 ? 20 : 0;

  function calculate(params) {
    const { assetType, publicPrice, houseCount = 1, age, holdYears, residYears,
            year = 2026, resident = false, residentPrice = 0, joint = false } = params;
    if (!(publicPrice > 0)) return null;
    const house = assetType === 'house';
    const single = house && houseCount === 1 && params.isOneHouse;
    const couple = house && houseCount === 1 && !single && joint;
    const revised = house && year >= 2027;
    // 시행령 확정 전에는 법정 하한을 기본 가정으로 표시한다.
    const ratio = !house ? 100 : !revised ? 60 : (params.ratio ?? 70);
    if (revised && (!Number.isFinite(ratio) || ratio < 70 || ratio > 100)) return { error: '공정시장가액비율은 70~100%로 입력해 주세요.' };
    let threshold, basicDeduction, limits, table;
    if (house) {
      threshold = single ? (revised ? 1_400_000_000 : 1_200_000_000) : 900_000_000;
      basicDeduction = threshold;
      if (revised) {
        if (single) basicDeduction = resident ? 1_400_000_000 : 1_200_000_000;
        else if (couple) basicDeduction = resident ? 900_000_000 : 600_000_000;
        else {
          if (residentPrice > publicPrice) return { error: '거주주택 가액이 공시가격 합계를 초과합니다.' };
          basicDeduction = 400_000_000 + Math.floor(500_000_000 * residentPrice / publicPrice);
        }
      }
      limits = houseLimits;
      table = year >= 2028 || (year === 2027 && houseCount >= 3) ? rates.unified
        : year === 2027 ? rates.interim : houseCount >= 3 ? rates.heavy : rates.general;
    } else {
      const general = assetType === 'land-general';
      threshold = basicDeduction = general ? 500_000_000 : 8_000_000_000;
      limits = general ? [15, 45] : [200, 400];
      table = general ? [100, 200, 300] : [50, 60, 70];
    }
    // 납세의무 기준과 과세표준에서 빼는 금액은 다를 수 있다.
    const taxBase = publicPrice <= threshold ? 0 : Math.floor((publicPrice - basicDeduction) * ratio / 100);
    const grossTax = bracketTax(taxBase, limits, table);
    const propertyCredit = Math.min(grossTax, params.propertyCredit || 0);
    const netTax = grossTax - propertyCredit;
    const ageRate = age >= 70 ? 40 : age >= 65 ? 30 : age >= 60 ? 20 : 0;
    const holdRate = durationRate(holdYears);
    const duration = !revised ? holdRate : Math.max(durationRate(residYears), year === 2027 ? holdRate / 2 : 0);
    const cap = !revised ? Infinity : year === 2027 ? 8_000_000 : 6_000_000;
    const discount = single ? Math.min(cap, Math.floor(netTax * Math.min(80, ageRate + duration) / 100)) : 0;
    const comprehensiveTax = netTax - discount;
    const ruralTax = Math.floor(comprehensiveTax / 5);
    return { year, revised, threshold, publicPrice, ratio, basicDeduction, taxBase, grossTax, propertyCredit,
      discount, comprehensiveTax, ruralTax, totalTax: comprehensiveTax + ruralTax, params };
  }

  function renderResult(result, container) {
    if (!result) {
      container.innerHTML = `
        <div class="result-empty">
          <div class="result-empty-icon">🏠</div>
          공시가격을 입력하면 종부세가 계산됩니다
        </div>`;
      return;
    }

    if (result.error) { container.textContent = result.error; return; }
    const { publicPrice, basicDeduction, taxBase, comprehensiveTax, ruralTax, totalTax, discount } = result;

    if (publicPrice <= result.threshold) {
      container.innerHTML = `
        <div class="breakdown-title">${result.year}년 종합부동산세 추정</div>
        <div style="padding:24px 16px;text-align:center">
          <div class="exempt-badge">✅ 종부세 비해당</div>
          <p style="margin-top:12px;font-size:13px;color:var(--text-secondary)">
            공시가격 합산이 과세 기준(${UI.fmtWon(result.threshold)}) 이하이므로<br>종합부동산세 과세 대상이 아닙니다.
          </p>
        </div>`;
      return;
    }

    container.innerHTML = `
      <div class="breakdown-title">${result.year}년 종합부동산세 추정</div>
      <div class="breakdown-row">
        <span class="br-label">공시가격 합산</span>
        <span class="br-value">${UI.fmtWon(publicPrice)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">기본공제</span>
        <span class="br-value" style="color:var(--success)">- ${UI.fmtWon(basicDeduction)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">과세표준 (${result.ratio}%${result.revised ? " 가정" : ""})</span>
        <span class="br-value">${UI.fmtWon(taxBase)}</span>
      </div>
      <div class="breakdown-row"><span class="br-label">누진세액</span><span class="br-value">${UI.fmtWon(result.grossTax)}</span></div>
      <div class="breakdown-row"><span class="br-label">재산세 중복분 공제</span><span class="br-value">- ${UI.fmtWon(result.propertyCredit)}</span></div>
      ${discount > 0 ? `
      <div class="breakdown-row">
        <span class="br-label" style="color:var(--success)">고령·보유·거주 합산공제</span>
        <span class="br-value" style="color:var(--success)">- ${UI.fmtWon(discount)}</span>
      </div>` : ''}
      <div class="breakdown-row">
        <span class="br-label">종합부동산세</span>
        <span class="br-value">${UI.fmtWon(comprehensiveTax)}</span>
      </div>
      <div class="breakdown-row">
        <span class="br-label">농어촌특별세 (20%)</span>
        <span class="br-value">${UI.fmtWon(ruralTax)}</span>
      </div>
      <div class="breakdown-row total">
        <span class="br-label">세부담 상한 적용 전 합계</span>
        <span class="br-value">${UI.fmtWon(totalTax)}</span>
      </div>
    `;
  }

  function init() {
    const view = document.getElementById('view-real-estate-comprehensive');
    if (!view) return;

    const resultContainer = view.querySelector('#comp-result');
    const btnCopy  = view.querySelector('#comp-copy');
    const btnPrint = view.querySelector('#comp-print');
    const btnReset = view.querySelector('#comp-reset');

    view.querySelectorAll('input[type="text"]').forEach(el => UI.bindNumInput(el));

    function getParams() {
      const getVal = id => UI.parseNum((view.querySelector(`#${id}`)?.value || '').replace(/,/g, ''));
      const getNum = id => parseInt(view.querySelector(`#${id}`)?.value || '0') || 0;

      return {
        year: getNum('comp-year'),
        ratio: getNum('comp-ratio'),
        resident: view.querySelector('#comp-live').checked,
        joint: view.querySelector('#comp-joint').checked,
        residentPrice: getVal('comp-live-price'),
        residYears: getNum('comp-resid'),
        propertyCredit: getVal('comp-property'),
        assetType:  [...view.querySelectorAll('input[name="comp-type"]')].find(r => r.checked)?.value || 'house',
        publicPrice: getVal('comp-price'),
        houseCount: parseInt([...view.querySelectorAll('input[name="comp-count"]')].find(r => r.checked)?.value || '1'),
        isOneHouse:  view.querySelector('#comp-one-house')?.checked || false,
        age:         getNum('comp-age'),
        holdYears:   getNum('comp-hold-years'),
      };
    }

    const doCalc = UI.debounce(() => {
      const params = getParams();
      const result = calculate(params);
      renderResult(result, resultContainer);

      // 주택 전용 옵션 토글
      const single = params.houseCount === 1 && params.isOneHouse;
      const couple = params.houseCount === 1 && !single && params.joint;
      view.querySelector('#comp-one-house').disabled = params.houseCount !== 1;
      view.querySelector('#comp-joint').disabled = params.houseCount !== 1 || single;
      if (params.houseCount !== 1) view.querySelector('#comp-one-house').checked = false;
      if (params.houseCount !== 1 || single) view.querySelector('#comp-joint').checked = false;
      view.querySelector('#comp-reform').hidden = params.year < 2027;
      view.querySelector('#comp-live-kind').hidden = !single && !couple;
      view.querySelector('#comp-proportion').hidden = single || couple;
      view.querySelector('#comp-residence').hidden = !single;
      const houseOnly = view.querySelectorAll('.comp-house-only');
      const isHouse   = params.assetType === 'house';
      houseOnly.forEach(el => el.style.display = isHouse ? '' : 'none');
    }, 200);

    view.querySelectorAll('input, select').forEach(el => el.addEventListener('change', doCalc));
    view.querySelectorAll('input[type="text"], input[type="number"]').forEach(el => el.addEventListener('input', doCalc));

    if (btnCopy) {
      btnCopy.addEventListener('click', async () => {
        const result = calculate(getParams());
        if (!result || result.error) return;
        const rows = [
          { label: '과세연도 및 비율', value: `${result.year}년 ${result.ratio}%${result.revised ? ' 가정' : ''}` },
          { label: '공시가격 합산', value: UI.fmtWon(result.publicPrice) },
          { label: '과세표준', value: UI.fmtWon(result.taxBase) },
          { label: '종합부동산세', value: UI.fmtWon(result.comprehensiveTax) },
          { label: '농어촌특별세', value: UI.fmtWon(result.ruralTax) },
          { label: '세부담 상한 적용 전 합계', value: UI.fmtWon(result.totalTax) },
        ];
        await UI.copyText(UI.formatResultForCopy('종합부동산세 계산', rows));
        UI.toast('복사되었습니다', 'success');
      });
    }
    if (btnPrint) btnPrint.addEventListener('click', () => UI.printCalc());
    if (btnReset) {
      btnReset.addEventListener('click', () => {
        view.querySelectorAll('input[type="text"], input[type="number"]').forEach(el => el.value = '');
        view.querySelectorAll('input[type="checkbox"]').forEach(el => el.checked = false);
        view.querySelector('#comp-year').selectedIndex = 0;
        view.querySelector('#comp-ratio').value = '70';
        doCalc();
        const firstType = view.querySelector('input[name="comp-type"][value="house"]');
        if (firstType) firstType.checked = true;
        const firstCount = view.querySelector('input[name="comp-count"][value="1"]');
        if (firstCount) firstCount.checked = true;
        renderResult(null, resultContainer);
      });
    }

    doCalc();
  }

  return { init, calculate };
})();
