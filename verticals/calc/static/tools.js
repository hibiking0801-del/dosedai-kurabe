/* 計算ツール群。料率は /static/rates.json(ビルド時にdata/rates.jsonをコピー)から読み込む */
(async function () {
  const root = document.querySelector('[data-tool]');
  if (!root) return;
  const R = await fetch('/static/rates.json').then(r => r.json());
  const yen = n => Math.round(n).toLocaleString('ja-JP') + '円';
  const num = (id) => Number(String(document.getElementById(id).value).replace(/[^\d.]/g, '')) || 0;
  const el = (h) => { root.innerHTML = h; };
  const table = rows => '<table>' + rows.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join('') + '</table>';

  // ---------- 税計算の共通関数 ----------
  function salaryDeduction(gross) {
    if (gross <= 1900000) return Math.max(650000, gross * 0.4 - 100000);
    if (gross <= 3600000) return gross * 0.3 + 80000;
    if (gross <= 6600000) return gross * 0.2 + 440000;
    if (gross <= 8500000) return gross * 0.1 + 1100000;
    return 1950000;
  }
  function basicDeductionIncomeTax(income) {
    for (const b of R.basic_deduction.income_tax) if (b.income_upto === null || income <= b.income_upto) return b.amount;
    return 0;
  }
  function incomeTax(taxable) {
    taxable = Math.max(0, Math.floor(taxable / 1000) * 1000);
    for (const b of R.income_tax_brackets) if (b.upto === null || taxable <= b.upto) return Math.floor((taxable * b.rate - b.deduction) * (1 + R.reconstruction_surtax));
    return 0;
  }
  function socialInsurance(annual, age) {
    const s = R.social_insurance, m = annual / 12;
    const hm = Math.min(m, s.health_cap_monthly), pm = Math.min(m, s.pension_cap_monthly);
    const health = hm * s.health_rate_employee * 12;
    const care = (age >= 40 && age <= 64) ? hm * s.care_rate_employee * 12 : 0;
    const pension = pm * s.pension_rate_employee * 12;
    const emp = annual * s.employment_rate_employee;
    return { health, care, pension, emp, total: health + care + pension + emp };
  }

  // ---------- 手取り ----------
  function tedori() {
    el(`<div class="row">
      <div><label>年収(額面・賞与込み)</label><input id="gross" type="number" value="4500000" step="10000"></div>
      <div><label>年齢</label><input id="age" type="number" value="32"></div>
      <div><label>扶養親族の人数(配偶者除く)</label><input id="dep" type="number" value="0"></div>
      <div><label>配偶者控除</label><select id="spouse"><option value="0">なし</option><option value="380000">あり(配偶者の所得48万円以下)</option></select></div>
    </div><div class="result" id="out"></div>`);
    const calc = () => {
      const gross = num('gross'), age = num('age'), dep = num('dep'), spouse = Number(document.getElementById('spouse').value);
      const si = socialInsurance(gross, age);
      const income = gross - salaryDeduction(gross);
      const depDed = dep * 380000;
      const taxableIT = income - si.total - basicDeductionIncomeTax(income) - depDed - spouse;
      const it = incomeTax(taxableIT);
      const taxableRT = income - si.total - R.basic_deduction.resident_tax - dep * 330000 - (spouse ? 330000 : 0);
      const rt = taxableRT > 0 ? Math.floor(Math.floor(taxableRT / 1000) * 1000 * R.resident_tax.rate) + R.resident_tax.per_capita : 0;
      const net = gross - si.total - it - rt;
      document.getElementById('out').innerHTML = `<div>年間の手取り(概算)</div><div class="big">${yen(net)}</div><div>月あたり約 ${yen(net / 12)} · 手取り率 ${(net / gross * 100).toFixed(1)}%</div>` +
        table([['健康保険料', yen(si.health)], ['介護保険料(40〜64歳)', yen(si.care)], ['厚生年金保険料', yen(si.pension)], ['雇用保険料', yen(si.emp)], ['所得税(復興特別所得税込)', yen(it)], ['住民税(翌年度課税)', yen(rt)], ['控除・税の合計', yen(gross - net)]]) +
        `<p class="muted">${R._meta.effective_year}年分の税制・${R._meta.updated}時点の料率。協会けんぽ全国平均・一般事業・標準報酬月額は実額近似。</p>`;
    };
    root.addEventListener('input', calc); calc();
  }

  // ---------- 年金 ----------
  function nenkin() {
    el(`<div class="row">
      <div><label>国民年金の納付月数(免除・猶予除く、最大480)</label><input id="bm" type="number" value="480"></div>
      <div><label>厚生年金の加入月数</label><input id="km" type="number" value="456"></div>
      <div><label>厚生年金期間の平均年収(賞与込み)</label><input id="avg" type="number" value="5000000" step="100000"></div>
      <div><label>受給開始年齢</label><select id="start">${[60,61,62,63,64,65,66,67,68,69,70,71,72,73,74,75].map(a=>`<option value="${a}" ${a===65?'selected':''}>${a}歳</option>`).join('')}</select></div>
    </div><div class="result" id="out"></div>`);
    const calc = () => {
      const P = R.pension, bm = Math.min(num('bm'), P.basic_months_full), km = num('km'), avg = num('avg'), start = Number(document.getElementById('start').value);
      const basic = P.basic_full_annual * bm / P.basic_months_full;
      const kosei = (avg / 12) * P.kosei_coefficient * km;
      const months = (start - 65) * 12;
      const mult = months >= 0 ? 1 + P.deferral_rate_per_month * months : 1 + P.early_rate_per_month * months;
      const total = (basic + kosei) * mult;
      document.getElementById('out').innerHTML = `<div>${start}歳から受け取る年金額(年額・概算)</div><div class="big">${yen(total)}</div><div>月あたり約 ${yen(total / 12)}</div>` +
        table([['老齢基礎年金(65歳時点)', yen(basic)], ['老齢厚生年金 報酬比例部分(65歳時点)', yen(kosei)], ['繰上げ/繰下げによる増減率', ((mult - 1) * 100).toFixed(1) + '%'], ['65歳受給との損益分岐(受取総額が逆転する年齢)', months > 0 ? `約${((mult * start - 65) / (mult - 1)).toFixed(1)}歳` : months < 0 ? `約${((65 - mult * start) / (1 - mult)).toFixed(1)}歳(これ以降は65歳受給が有利)` : '—']]) +
        `<p class="muted">${R._meta.effective_year}年度の年金額(満額 ${yen(P.basic_full_annual)})。2003年3月以前の加入期間や経過的加算、加給年金は含みません。税・社会保険料控除前の額です。</p>`;
    };
    root.addEventListener('input', calc); calc();
  }

  // ---------- 住宅ローン ----------
  function loan() {
    el(`<div class="row">
      <div><label>借入額(万円)</label><input id="amt" type="number" value="3500"></div>
      <div><label>年利(%)</label><input id="rate" type="number" value="0.8" step="0.01"></div>
      <div><label>返済期間(年)</label><input id="yrs" type="number" value="35"></div>
      <div><label>返済方式</label><select id="type"><option value="ganri">元利均等</option><option value="gankin">元金均等</option></select></div>
    </div><div class="result" id="out"></div>`);
    const calc = () => {
      const P = num('amt') * 10000, r = num('rate') / 100 / 12, n = num('yrs') * 12, type = document.getElementById('type').value;
      let first, last, total;
      if (r === 0) { first = last = P / n; total = P; }
      else if (type === 'ganri') { first = last = P * r * Math.pow(1 + r, n) / (Math.pow(1 + r, n) - 1); total = first * n; }
      else { const pr = P / n; first = pr + P * r; last = pr + pr * r; total = pr * n + P * r * (n + 1) / 2; }
      document.getElementById('out').innerHTML = `<div>${type === 'ganri' ? '毎月の返済額' : '初回の返済額'}</div><div class="big">${yen(first)}</div>` +
        table([['最終回の返済額', yen(last)], ['総返済額', yen(total)], ['利息の総額', yen(total - P)], ['年間返済額(初年度)', yen(first * 12)]]) +
        `<p class="muted">金利が全期間一定の場合。団信特約料・事務手数料・保証料は含みません。</p>`;
    };
    root.addEventListener('input', calc); calc();
  }

  // ---------- 退職金 ----------
  function taishoku() {
    el(`<div class="row">
      <div><label>退職金の額(万円)</label><input id="amt" type="number" value="2000"></div>
      <div><label>勤続年数(1年未満切上げ)</label><input id="yrs" type="number" value="30"></div>
      <div><label>障害が原因の退職</label><select id="dis"><option value="0">いいえ</option><option value="1000000">はい(控除+100万円)</option></select></div>
    </div><div class="result" id="out"></div>`);
    const calc = () => {
      const T = R.retirement, amt = num('amt') * 10000, yrs = Math.max(1, Math.ceil(num('yrs'))), dis = Number(document.getElementById('dis').value);
      let ded = yrs <= 20 ? Math.max(T.deduction_min, T.deduction_per_year_upto20 * yrs) : T.deduction_base_over20 + T.deduction_per_year_over20 * (yrs - 20);
      ded += dis;
      const taxable = Math.max(0, Math.floor((amt - ded) / 2 / 1000) * 1000);
      let it = 0; for (const b of R.income_tax_brackets) if (b.upto === null || taxable <= b.upto) { it = Math.floor((taxable * b.rate - b.deduction) * (1 + R.reconstruction_surtax)); break; }
      const rt = Math.floor(taxable * R.resident_tax.rate);
      document.getElementById('out').innerHTML = `<div>退職金の手取り(概算)</div><div class="big">${yen(amt - it - rt)}</div>` +
        table([['退職所得控除額', yen(ded)], ['課税退職所得金額', yen(taxable)], ['所得税(復興特別所得税込)', yen(it)], ['住民税', yen(rt)], ['税額合計', yen(it + rt)]]) +
        `<p class="muted">「退職所得の受給に関する申告書」を提出している前提。勤続5年以下の短期退職手当等・役員の特例は未対応。</p>`;
    };
    root.addEventListener('input', calc); calc();
  }

  ({ tedori, nenkin, loan, taishoku })[root.dataset.tool]?.();
})();
