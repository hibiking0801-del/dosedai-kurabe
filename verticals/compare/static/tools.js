/* 同世代くらべ 診断ツール
 * 設計方針(GUARDRAILS.md): 数字は統計からの推計のまま、演出と導線だけで気持ちよくする。
 * - 位置の明かし方: 照合 → カウント → バー → 「100人中◯番目」→ 次の一手
 * - 上位層にはスポットライト、中央値未満には中央値の事実と次の一手
 * - シェアURLには金額を入れない(バケットのみ・実際より控えめ)。ステータス画像の金額は本人が選んだときだけ
 * - prefers-reduced-motion では演出を省く */
(async function () {
  const SITE = window.SITE || { buckets: [1, 3, 5, 10, 15, 20, 25, 30, 40, 50], ageRange: [20, 39], aff: {}, share: {} };
  const root = document.querySelector('[data-tool]');
  if (!root && !document.querySelector('[data-vs]')) return;
  const [S, M] = await Promise.all([fetch('/static/stats.json').then(r => r.json()), fetch('/static/model.json').then(r => r.json())]);
  const erf = x => { const t = 1 / (1 + 0.3275911 * Math.abs(x)); const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x); return x >= 0 ? y : -y; };
  const Phi = z => 0.5 * (1 + erf(z / Math.SQRT2));
  const man = v => Math.round(v).toLocaleString('ja-JP') + '万円';
  const yen = v => Math.round(v).toLocaleString('ja-JP') + '円';
  const G = { all: '男女計', male: '男性', female: '女性' }, GW = { all: '', male: '男性', female: '女性' };
  const opt = (arr, sel) => arr.map(([v, l]) => `<option value="${v}" ${String(v) === String(sel) ? 'selected' : ''}>${l}</option>`).join('');
  const seg = (name, items, sel) => `<div class="seg" role="radiogroup">${items.map(([v, l]) => `<label><input type="radio" name="${name}" value="${v}" ${String(v) === String(sel) ? 'checked' : ''}><span>${l}</span></label>`).join('')}</div>`;
  const reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  const sleep = ms => new Promise(r => setTimeout(r, reduce ? 0 : ms));
  const track = (name, params) => { try { window.gtag && gtag('event', name, Object.assign({ hero: localStorage.getItem('hv') || '' }, params)); } catch (e) {} };
  const bucketOf = top => SITE.buckets.find(b => top <= b) || null;
  const bracketOf = age => age < 25 ? '20〜24歳' : age < 30 ? '25〜29歳' : age < 35 ? '30〜34歳' : age < 40 ? '35〜39歳' : null;
  const bIndex = age => Math.min(11, Math.max(0, 1 + Math.floor((age - 20) / 5)));
  const val = sel => { const e = root.querySelector(sel); return e ? e.value : ''; };
  const radio = name => (root.querySelector(`input[name=${name}]:checked`) || {}).value;
  const scrollToResult = () => requestAnimationFrame(() => { const b = root.querySelector('#out .result'); b && b.scrollIntoView({ block: 'center', behavior: reduce ? 'auto' : 'smooth' }); });

  // ---------- 演出 ----------
  // 演出の途中で入力が変わったら、古い演出は何も書かずに止める(最新の結果だけを残す)
  async function reveal(box, { scan, cdf, fmt }) {
    const tok = box._tok = (box._tok || 0) + 1, live = () => box._tok === tok;
    const big = box.querySelector('.big'), bar = box.querySelector('.pos b'), later = [...box.querySelectorAll('.tier,.actions')];
    later.forEach(e => e.classList.add('hidden'));
    if (!reduce) {
      big.textContent = '照合中…'; box.querySelector('.scan').textContent = scan; bar.style.left = '0%'; await sleep(900);
      if (!live()) return;
      const t0 = performance.now(), dur = 1300;
      await new Promise(res => { const step = now => { if (!live()) return res(); const k = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - k, 3);
        big.textContent = fmt(e); bar.style.left = `${(cdf * 100 * e).toFixed(1)}%`; k < 1 ? requestAnimationFrame(step) : res(); }; requestAnimationFrame(step); });
      if (!live()) return;
      box.querySelector('.scan').textContent = '';
    }
    big.textContent = fmt(1); bar.style.left = `${(cdf * 100).toFixed(1)}%`;
    for (const e of later) { await sleep(220); if (!live()) return; e.classList.remove('hidden'); }
  }
  // 演出なしで即座に反映(入力変更時)。進行中の演出は止める
  const instant = (box, cdf, fmt) => { box._tok = (box._tok || 0) + 1; box.querySelector('.scan').textContent = ''; box.querySelectorAll('.tier,.actions').forEach(e => e.classList.remove('hidden'));
    box.querySelector('.big').textContent = fmt(1); box.querySelector('.pos b').style.left = `${(cdf * 100).toFixed(1)}%`; };
  const shell = (lo = '下位', hi = '上位') => `<div class="result reveal"><div class="who"></div><div class="big">—</div><div class="rank"></div><div class="scan muted"></div>
      <div class="pos"><b style="left:0%"></b><span style="left:0">${lo}</span><span style="right:0">${hi}</span></div>
      <div class="tier"></div><div class="detail"></div><div class="actions"><div class="status"></div><div class="share"></div></div></div>`;

  // ---------- シェア(控えめなリンク行) ----------
  function shareBlock(el, { url, text, kind }) {
    const tag = SITE.share.hashtag ? ` #${SITE.share.hashtag}` : '';
    el.innerHTML = `<div class="share-row"><span class="share-label">結果をシェア</span>
      <a class="sbtn x" target="_blank" rel="noopener" href="https://twitter.com/intent/tweet?text=${encodeURIComponent(text + tag)}&url=${encodeURIComponent(url)}" aria-label="Xでシェア">X</a>
      <a class="sbtn line" target="_blank" rel="noopener" href="https://social-plugins.line.me/lineit/share?url=${encodeURIComponent(url)}" aria-label="LINEで送る">LINE</a>
      <button class="sbtn copy" type="button">リンクをコピー</button></div>`;
    el.querySelectorAll('.sbtn.x,.sbtn.line').forEach(a => a.addEventListener('click', () => track('share', { method: a.classList.contains('x') ? 'x' : 'line', kind })));
    el.querySelector('.copy').addEventListener('click', async e => { try { await navigator.clipboard.writeText(url); window.toast && toast('リンクをコピーしました'); track('share', { method: 'copy', kind }); } catch (_) { prompt('このURLをコピーしてください', url); } });
  }

  // ---------- ステータス画像(本人が保存して見返す用) ----------
  function drawStatus({ label, big, sub, gauge, gaugeL = '下位', gaugeR = '上位', rows }) {
    const W = 1080, H = 1350, c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d');
    const F = '"Zen Kaku Gothic New","Hiragino Sans","Noto Sans JP",sans-serif';
    const g = x.createLinearGradient(0, 0, W, H); g.addColorStop(0, '#163a5c'); g.addColorStop(0.6, '#1f4e79'); g.addColorStop(1, '#2c6aa3'); x.fillStyle = g; x.fillRect(0, 0, W, H);
    x.globalAlpha = .07; x.fillStyle = '#fff'; [[0, 0, 420, 0, 180, 300], [700, 0, 1080, 0, 1080, 260], [0, 900, 360, 1100, 0, 1350], [760, 1350, 1080, 1000, 1080, 1350]].forEach(p => { x.beginPath(); x.moveTo(p[0], p[1]); x.lineTo(p[2], p[3]); x.lineTo(p[4], p[5]); x.fill(); }); x.globalAlpha = 1;
    const fit = (t, s, w, wt = 700) => { do { x.font = `${wt} ${s}px ${F}`; s -= 2; } while (x.measureText(t).width > w && s > 16); };
    x.fillStyle = '#9cc1e3'; x.font = `700 34px ${F}`; x.fillText('M Y   S T A T U S', 80, 120);
    x.fillStyle = '#fff'; fit(label, 40, 920, 500); x.fillText(label, 80, 190);
    x.fillStyle = '#f2c14e'; fit(big, 150, 920); x.fillText(big, 80, 360);
    if (sub) { x.fillStyle = '#fff'; fit(sub, 50, 920); x.fillText(sub, 80, 450); }
    // ゲージ
    const gy = 520; x.fillStyle = 'rgba(255,255,255,.18)'; x.beginPath(); x.roundRect(80, gy, 920, 26, 13); x.fill();
    const gg = x.createLinearGradient(80, 0, 1000, 0); gg.addColorStop(0, '#9cc1e3'); gg.addColorStop(1, '#f2c14e'); x.fillStyle = gg; x.beginPath(); x.roundRect(80, gy, Math.max(26, 920 * gauge), 26, 13); x.fill();
    x.fillStyle = '#fff'; x.beginPath(); x.arc(80 + 920 * gauge, gy + 13, 22, 0, Math.PI * 2); x.fill(); x.fillStyle = '#f2c14e'; x.beginPath(); x.arc(80 + 920 * gauge, gy + 13, 13, 0, Math.PI * 2); x.fill();
    x.fillStyle = '#cfe0f2'; x.font = `500 28px ${F}`; x.fillText(gaugeL, 80, gy + 72); const rw = x.measureText(gaugeR).width; x.fillText(gaugeR, 1000 - rw, gy + 72);
    // 行
    let y = 660; x.fillStyle = '#fff'; x.beginPath(); x.roundRect(60, y - 20, 960, rows.length * 92 + 40, 28); x.fill();
    rows.forEach(([k, v], i) => { const yy = y + 50 + i * 92; x.fillStyle = '#5b6070'; x.font = `500 32px ${F}`; x.fillText(k, 110, yy);
      x.fillStyle = '#1c1d2b'; fit(v, 40, 520); const vw = x.measureText(v).width; x.fillText(v, 970 - vw, yy);
      if (i < rows.length - 1) { x.fillStyle = '#dde2ea'; x.fillRect(110, yy + 34, 860, 2); } });
    const d = new Date(); x.fillStyle = '#cfe0f2'; x.font = `500 26px ${F}`;
    x.fillText(`${SITE.name || '同世代くらべ'}  |  ${d.getFullYear()}.${d.getMonth() + 1}.${d.getDate()}`, 80, H - 90);
    x.fillText('国税庁・厚生労働省・J-FLECの公的統計からの推計', 80, H - 50);
    return c;
  }
  function statusBlock(el, build, kind) {
    el.innerHTML = `<div class="status-row"><button class="btn sun status-go" type="button">ステータスを画像で保存</button>
      <label class="status-opt"><input type="checkbox" class="with-amount"> 金額も画像に入れる</label></div>`;
    el.querySelector('.status-go').addEventListener('click', () => {
      const withAmt = el.querySelector('.with-amount').checked, cv = drawStatus(build(withAmt));
      openImage(cv, kind); track('status_image', { kind, amount: withAmt ? 1 : 0 });
    });
  }
  function openImage(cv, kind) {
    const url = cv.toDataURL('image/png');
    const html = `<img class="simg-img" src="${url}" alt="あなたのステータス"><p class="simg-hint">スマホは画像を長押しで写真に保存できます</p>
      <div class="simg-btns"><button class="btn sun simg-share" type="button">保存・共有</button><a class="btn ghost simg-dl" href="${url}" download="my-status.png">ダウンロード</a><button class="btn ghost" type="button" data-close>閉じる</button></div>`;
    const sh = window.sheet ? window.sheet(html, { label: 'ステータス画像' }) : null; if (!sh) return;
    sh.el.querySelector('.simg-dl').addEventListener('click', () => window.toast && toast('画像を保存しました'));
    sh.el.querySelector('.simg-share').addEventListener('click', () => cv.toBlob(async blob => {
      const file = new File([blob], 'my-status.png', { type: 'image/png' });
      if (navigator.canShare && navigator.canShare({ files: [file] })) { try { await navigator.share({ files: [file] }); window.toast && toast('共有しました'); return; } catch (_) {} }
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'my-status.png'; a.click(); window.toast && toast('画像を保存しました');
    }));
  }
  const affBlock = key => { const a = (SITE.aff || {})[key]; return a && a.url && a.name ? `<div class="pr"><span class="pr-label">PR</span><a data-aff="${key}" href="${a.url}" rel="sponsored noopener" target="_blank">${a.name}</a></div>` : ''; };
  // クレジットカード: 年収診断で上位30%以内の人にだけ出す。中央値未満の人には信用取引の商品を勧めない
  const cardBox = r => {
    if (!r || !(r.top <= 30)) return '';
    return `<div class="next card-next"><div class="next-h">上位層のカード選び</div><p>年会費のかかるゴールド・プラチナカードは、年間の利用額と特典を使い切れるかで元が取れるかが決まります。</p>
      <a class="btn ghost" href="/card/">年会費で比べる ゴールド・プラチナカード<span class="arr"></span></a>${affBlock('credit_card')}</div>`;
  };
  const nextBox = (title, html) => `<div class="next"><div class="next-h">${title}</div>${html}</div>`;

  // 都道府県(地方ごと)・職種(ジャンル→職種)の選択肢
  const PF = (M.pref_factor || { prefs: [], regions: [] }), JF = (M.job_factor || { jobs: [], groups: [] });
  const prefSelect = sel => `<select id="pref"><option value="">全国</option>${PF.regions.map(r => `<optgroup label="${r}">${PF.prefs.filter(p => p.region === r).map(p => `<option value="${p.slug}" ${p.slug === sel ? 'selected' : ''}>${p.name}</option>`).join('')}</optgroup>`).join('')}</select>`;
  const jobOptions = (grp, sel) => grp ? `<option value="">このジャンルから選ぶ</option>` + opt(JF.jobs.filter(j => j.group === grp).map(j => [j.slug, j.name]), sel) : `<option value="">先にジャンルを選ぶ</option>`;

  // ---------- 年収 ----------
  function income() {
    const age0 = root.dataset.age || 28, g0 = root.dataset.gender || 'all', pref0 = root.dataset.pref || '', job0 = root.dataset.job || '';
    const grp0 = job0 ? (JF.jobs.find(j => j.slug === job0) || {}).group || '' : '';
    root.innerHTML = `<div class="row">
      <div><label>年齢</label><select id="age">${opt(Array.from({ length: 40 }, (_, i) => [20 + i, (20 + i) + '歳']), age0)}</select></div>
      <div><label>性別</label>${seg('g', [['all', '指定しない'], ['male', '男性'], ['female', '女性']], g0)}</div></div>
      <div class="inmode"><label class="lbl">入力方法</label>${seg('mode', [['y', '年収で入れる'], ['m', '月収で入れる']], 'y')}</div>
      <div class="row in-y"><div><label>年収(額面・ボーナス込み)</label><span class="yen"><input id="inc" type="number" inputmode="numeric" value="400" step="10" min="0"><em>万円</em></span></div></div>
      <div class="row in-m" hidden><div><label>月収(額面・残業代込み)</label><span class="yen"><input id="mon" type="number" inputmode="decimal" value="25" step="0.5" min="0"><em>万円</em></span></div>
        <div><label>ボーナス(年間)</label><select id="bon"></select></div></div>
      <details class="more" ${pref0 || job0 ? 'open' : ''}><summary>地域・職種でしぼる(任意)</summary>
        <div class="ac"><label for="jq">職種をキーワードで探す</label><input id="jq" type="search" placeholder="例: エンジニア、看護、営業、事務" autocomplete="off" role="combobox" aria-expanded="false" aria-controls="jq-list"><ul id="jq-list" class="ac-list" role="listbox" hidden></ul></div>
        <div class="row">
        <div><label>都道府県</label>${prefSelect(pref0)}</div>
        <div><label>職種のジャンル</label><select id="jg"><option value="">すべて</option>${opt(JF.groups.map(g => [g, g]), grp0)}</select></div>
        <div><label>職種</label><select id="job" ${grp0 ? '' : 'disabled'}>${jobOptions(grp0, job0)}</select></div></div></details>
      <button class="btn go block" type="button">同い年の中での位置を見る<span class="arr"></span></button><div id="out"></div>`;
    let revealed = false;
    // ---- オートコンプリート: 言い換え(エンジニア→ソフトウェア作成者 等)も拾う ----
    const SYN = { 'エンジニア': ['ソフトウェア作成者', 'システムコンサルタント・設計者', 'その他の情報処理・通信技術者', '電気・電子・電気通信技術者', '機械技術者'], 'プログラマ': ['ソフトウェア作成者'], 'se': ['システムコンサルタント・設計者', 'ソフトウェア作成者'], 'it': ['ソフトウェア作成者', 'システムコンサルタント・設計者', 'その他の情報処理・通信技術者'],
      'コンサル': ['システムコンサルタント・設計者', 'その他の経営・金融・保険専門職業従事者'], '銀行': ['金融営業職業従事者', '会計事務従事者'], '公認会計士': ['公認会計士，税理士'], '税理士': ['公認会計士，税理士'], '弁護士': ['法務従事者'],
      '先生': ['小・中学校教員', '高等学校教員', '幼稚園教員，保育教諭'], '教師': ['小・中学校教員', '高等学校教員'], 'ドライバー': ['営業用大型貨物自動車運転者', '営業用貨物自動車運転者（大型車を除く）', 'タクシー運転者', 'バス運転者'], '運転手': ['タクシー運転者', 'バス運転者', '営業用貨物自動車運転者（大型車を除く）'],
      '美容師': ['理容・美容師'], '料理人': ['飲食物調理従事者'], 'シェフ': ['飲食物調理従事者'], '店員': ['販売店員'], 'cs': ['飲食物給仕従事者', '販売店員'], 'ca': ['航空機客室乗務員'], 'パイロット': ['航空機操縦士'], 'ケアマネ': ['介護支援専門員（ケアマネージャー）'], 'ヘルパー': ['訪問介護従事者', '介護職員（医療・福祉施設等）'], '工場': ['製品検査従事者（金属製品を除く）', '電気機械器具組立従事者', '自動車組立従事者'] };
    const norm = t => t.normalize('NFKC').toLowerCase().replace(/\s/g, '');
    const jq = root.querySelector('#jq'), list = root.querySelector('#jq-list'); let acIdx = -1, acItems = [];
    const pickJob = j => { root.querySelector('#jg').value = j.group; const sel = root.querySelector('#job'); sel.innerHTML = jobOptions(j.group, j.slug); sel.disabled = false; jq.value = j.name; list.hidden = true; jq.setAttribute('aria-expanded', 'false'); root.dispatchEvent(new Event('change')); window.toast && toast(`職種を「${j.name}」にしました`); };
    const acRender = () => {
      const q = norm(jq.value); if (!q) { list.hidden = true; jq.setAttribute('aria-expanded', 'false'); return; }
      const syn = Object.entries(SYN).filter(([k]) => norm(k).startsWith(q) || q.startsWith(norm(k))).flatMap(([, v]) => v);
      const bySyn = syn.map(n => JF.jobs.find(j => j.name.startsWith(n))).filter(Boolean);
      acItems = [...new Set([...bySyn, ...JF.jobs.filter(j => norm(j.name).includes(q))])].slice(0, 8); acIdx = -1;
      list.innerHTML = acItems.length ? acItems.map((j, i) => `<li role="option" data-i="${i}"><b>${j.name.replace(new RegExp(jq.value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i'), m => `<mark>${m}</mark>`)}</b><small>${j.group}</small></li>`).join('') : '<li class="none">見つかりません。ジャンルから選んでください</li>';
      list.hidden = false; jq.setAttribute('aria-expanded', 'true');
    };
    jq.addEventListener('input', e => { e.stopPropagation(); acRender(); });
    jq.addEventListener('keydown', e => {
      if (list.hidden || !acItems.length) return;
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); acIdx = (acIdx + (e.key === 'ArrowDown' ? 1 : -1) + acItems.length) % acItems.length; list.querySelectorAll('li').forEach((li, i) => li.classList.toggle('on', i === acIdx)); }
      if (e.key === 'Enter') { e.preventDefault(); pickJob(acItems[Math.max(0, acIdx)]); }
      if (e.key === 'Escape') list.hidden = true;
    });
    list.addEventListener('mousedown', e => { const li = e.target.closest('li[data-i]'); if (li) { e.preventDefault(); pickJob(acItems[+li.dataset.i]); } });
    jq.addEventListener('blur', () => setTimeout(() => { list.hidden = true; }, 150));
    const syncMode = () => { const m = radio('mode') === 'm'; root.querySelector('.in-y').hidden = m; root.querySelector('.in-m').hidden = !m; };
    const syncBonus = () => { const age = Number(val('#age')), g = radio('g') || 'all', avg = M.bonus_months[g][bIndex(age)], cur = val('#bon') || 'avg';
      root.querySelector('#bon').innerHTML = opt([['avg', `わからない(同年代平均 約${avg.toFixed(1)}か月)`], [0, 'なし'], [1, '1か月分'], [2, '2か月分'], [3, '3か月分'], [4, '4か月分'], [5, '5か月分'], [6, '6か月分以上']], cur); };
    syncBonus();
    root.querySelector('#jg').addEventListener('change', () => { const j = root.querySelector('#job'); j.innerHTML = jobOptions(val('#jg'), ''); j.disabled = !val('#jg'); });
    const calc = () => {
      const age = Number(val('#age')), g = radio('g') || 'all', bi = bIndex(age), mode = radio('mode');
      let inc, basis = '';
      if (mode === 'm') { const mon = Number(val('#mon')) || 0, b = val('#bon'), bm = b === 'avg' ? M.bonus_months[g][bi] : Number(b); inc = mon * 12 + mon * bm; basis = `月収${mon}万円×12+ボーナス${bm.toFixed(1)}か月分`; }
      else inc = Number(val('#inc')) || 0;
      inc = Math.max(1, inc);
      const ps = val('#pref'), js = val('#job');
      const prec = ps ? PF.prefs.find(p => p.slug === ps) : null, pf = prec ? (prec.f[g][bi] || 1) : 1;
      const jrec = js ? JF.jobs.find(j => j.slug === js) : null, jf = jrec ? (jrec.f[bi] || 1) : 1;
      const s = M.income[g].sigma_age, mean = M.income[g].mean_by_age[String(age)] * pf * jf, mu = Math.log(mean) - s * s / 2, med = Math.exp(mu);
      const cdf = Phi((Math.log(inc) - mu) / s), top = Math.max(0.1, (1 - cdf) * 100), rank = Math.max(1, Math.ceil(top));
      const line = q => Math.exp(mu + s * q);   // 上位◯%の境目
      const who = `${age}歳${GW[g] ? '・' + GW[g] : ''}${prec ? '・' + prec.name : ''}${jrec ? '・' + jrec.name : ''}`;
      const br = bracketOf(age), nta = S.nta_age_avg, people = br ? nta.count_all[nta.brackets.indexOf(br)] : null;
      const jc = S.job_change_wage.rows.find(r => r.age === br) || S.job_change_wage.rows[0];
      return { age, g, inc, basis, ps, js, prec, jrec, pf, jf, mean, med, cdf, top, rank, who, br, people, jc, top30: line(0.5244), top10: line(1.2816) };
    };
    const tierHtml = r => {
      const d = Math.abs(r.inc - r.med);
      if (r.top <= 10) return `<p class="lead-tier">同い年が100人いたら、<b>上から${r.rank}番目</b>。${Math.max(2, Math.round(100 / r.top))}人に1人しかいない水準です。真ん中の人(${man(r.med)})より<b>${man(d)}</b>多く稼いでいます。</p>` + cardBox(r);
      if (r.top <= 30) return `<p class="lead-tier">同い年が100人いたら、<b>上から${r.rank}番目</b>。上位層の一員です。</p>` + nextBox('上位1割まで', `<p>あと<b>${man(r.top10 - r.inc)}</b>。${r.age}歳${GW[r.g] ? '・' + GW[r.g] : ''}で上位10%に入るのは、年収およそ${man(r.top10)}から。</p><a class="btn ghost" href="/tenshoku/scale/">企業規模でどれだけ変わるか見る<span class="arr"></span></a>`) + cardBox(r);
      if (r.top <= 50) return `<p class="lead-tier">同い年が100人いたら、<b>上から${r.rank}番目</b>。真ん中よりは上。でも上位3割には届いていません。</p>` + nextBox('上位3割まで', `<p>あと<b>${man(r.top30 - r.inc)}</b>。上位30%の入口は、年収およそ${man(r.top30)}です。</p><a class="btn ghost" href="/tenshoku/up/">転職で上がった人の割合を見る<span class="arr"></span></a>${affBlock('career')}`);
      return `<p class="lead-tier">同い年が100人いたら、<b>上から${r.rank}番目</b>。ただ、よく聞く「平均${man(r.mean)}」は一部の高年収層に引き上げられた数字です。<b>本当の真ん中は${man(r.med)}</b>で、差は${man(d)}。あなたより年収が低い人も約${Math.round(r.cdf * 100)}%います。</p>`
        + nextBox('本当に、今のままでいい?', `<p>${r.jc.age === '全体' ? '転職した人' : r.br + 'で転職した人'}の<b>${r.jc.up}%は年収が上がって</b>います(うち1割以上の増加は${r.jc.up10}%・厚生労働省 雇用動向調査)。</p><a class="btn ghost" href="/tenshoku/up/">年齢別・転職で上がる確率を見る<span class="arr"></span></a>${affBlock('career')}`);
    };
    const detail = r => `<table>${r.basis ? `<tr><td>年収に換算</td><td>${man(r.inc)}<small>(${r.basis})</small></td></tr>` : ''}<tr><td>比べた相手の平均年収</td><td>${man(r.mean)}</td></tr><tr><td>比べた相手の真ん中(中央値)</td><td>${man(r.med)}</td></tr><tr><td>上位30%の入口</td><td>${man(r.top30)}</td></tr><tr><td>上位10%の入口</td><td>${man(r.top10)}</td></tr>
      ${(r.ps || r.js) ? `<tr><td>地域・職種の補正</td><td>×${(r.pf * r.jf).toFixed(2)}</td></tr>` : ''}</table>
      <p class="muted small">国税庁「民間給与実態統計調査」の年齢別平均と給与分布からの推計です。都道府県・職種は厚労省「賃金構造基本統計調査」(e-Stat)の全国比で補正しています。</p>`;
    const render = async animate => {
      const r = calc(), out = root.querySelector('#out');
      if (!out.firstChild) out.innerHTML = shell(); const box = out.firstChild;
      box.querySelector('.who').textContent = `${r.who}の中で、年収${man(r.inc)}は`;
      box.querySelector('.rank').textContent = `同い年100人中 上から${r.rank}番目`;
      box.querySelector('.tier').innerHTML = tierHtml(r); box.querySelector('.detail').innerHTML = detail(r);
      const b = bucketOf(r.top), inRange = r.age >= SITE.ageRange[0] && r.age <= SITE.ageRange[1] && !r.ps && !r.js;
      const path = inRange ? `/s/i/${r.age}/${r.g}/${b || 'mid'}/` : '/age/income/';
      const head = `${r.age}歳${GW[r.g] ? '・' + GW[r.g] : ''}`;
      const text = b ? `${head}の年収、同い年の上位${b}%以内でした。あなたは何番目?` : `${head}の年収、本当の真ん中は${man(r.med)}らしい。平均とけっこう違う。あなたは何番目?`;
      shareBlock(box.querySelector('.share'), { url: location.origin + path, text, kind: b ? 'income_top' : 'income_mid' });
      statusBlock(box.querySelector('.status'), withAmt => ({ label: `${r.who}の中で`, big: `年収 上位${r.rank}%`, sub: `同い年100人中 上から${r.rank}番目`, gauge: r.cdf,
        rows: [...(withAmt ? [['年収', man(r.inc)]] : []), ['真ん中(中央値)との差', `${r.inc >= r.med ? '+' : '−'}${withAmt ? man(Math.abs(r.inc - r.med)) : (r.inc >= r.med ? '上回る' : '下回る')}`],
          ['上位30%の入口', man(r.top30)], ['上位10%の入口', man(r.top10)], ['比べた相手', `${r.age}歳${GW[r.g] ? '・' + GW[r.g] : ''}${r.prec ? '・' + r.prec.name : ''}${r.jrec ? '・' + r.jrec.name : ''}`]] }), 'income');
      const fmt = e => `上位 ${Math.round(100 + (r.rank - 100) * e)}%`;
      if (animate) { window.histAdd && histAdd({ key: `i-${r.age}-${r.g}-${r.ps}-${r.js}`, tool: '年収', label: `${r.who} 上位${r.rank}%(100人中${r.rank}番目)`, url: `/age/${r.age}/${r.g === 'all' ? '' : r.g + '/'}` });
        track('reveal', { tool: 'income', bucket: b || 'mid' }); await reveal(box, { scan: r.people ? `同年代の給与所得者 約${Math.round(r.people / 10000).toLocaleString()}万人の分布と照合しています` : '同世代の分布と照合しています', cdf: r.cdf, fmt }); }
      else instant(box, r.cdf, fmt);
    };
    const go = () => { revealed = true; root.querySelector('.go').firstChild.textContent = 'もう一度見る'; render(true); scrollToResult(); };
    root.querySelector('.go').addEventListener('click', go);
    root.addEventListener('change', e => { if (e.target.name === 'mode') syncMode(); if (e.target.id === 'age' || e.target.name === 'g') syncBonus(); if (revealed) render(false); });
    root.addEventListener('input', e => { if (revealed && e.target.matches('input[type=number]')) render(false); });
    // トップの診断フォームから来た場合(年収は URL に載せず sessionStorage で受け取る)
    let q = null; try { q = JSON.parse(sessionStorage.getItem('quick') || 'null'); sessionStorage.removeItem('quick'); } catch (_) {}
    if (q && Date.now() - q.t < 5 * 60 * 1000 && String(q.age) === String(age0)) {
      root.querySelector(`input[name=g][value=${q.g || 'all'}]`).checked = true;
      if (q.mode === 'm') { root.querySelector('input[name=mode][value=m]').checked = true; syncMode(); syncBonus(); root.querySelector('#mon').value = q.mon; root.querySelector('#bon').value = q.bon || 'avg'; }
      else root.querySelector('#inc').value = q.inc;
      go();
    }
  }

  // ---------- 貯金 ----------
  function savings() {
    root.innerHTML = `<div class="row"><div><label>年代</label>${seg('dec', [[20, '20代'], [30, '30代']], root.dataset.decade || 20)}</div>
      <div><label>世帯</label>${seg('hh', [['single', '一人暮らし・単身'], ['couple', '夫婦・家族']], root.dataset.hh || 'single')}</div></div>
      <div class="row"><div><label>貯金・投資の合計(現金・預金・株・NISAなど)</label><span class="yen"><input id="amt" type="number" inputmode="numeric" value="100" step="10" min="0"><em>万円</em></span></div></div>
      <button class="btn go block" type="button">同世代の中での位置を見る<span class="arr"></span></button><div id="out"></div>`;
    let revealed = false;
    const render = async animate => {
      const dec = radio('dec'), hh = radio('hh'), amt = Math.max(0, Number(val('#amt')) || 0), p = M.savings[`${hh}_${dec}s`];
      const cdf = amt <= 0 ? p.none_rate / 2 : p.none_rate + (1 - p.none_rate) * Phi((Math.log(amt) - p.mu) / p.sigma), top = Math.max(0.1, (1 - cdf) * 100), rank = Math.max(1, Math.ceil(top));
      const out = root.querySelector('#out'); if (!out.firstChild) out.innerHTML = shell(); const box = out.firstChild;
      const hhL = hh === 'single' ? '単身' : '二人以上', med = p.median_incl;
      box.querySelector('.who').textContent = `${dec}代・${hhL}世帯の中で、貯金${man(amt)}は`; box.querySelector('.rank').textContent = `同世代100人中 上から${rank}番目`;
      let tier;
      if (amt <= 0) tier = `<p class="lead-tier">同世代の<b>${(p.none_rate * 100).toFixed(0)}%も貯金ゼロ</b>です。焦るのはまだ早い。でも、ここから抜け出す人は毎月少しずつ動いています。</p>`;
      else if (top <= 10) tier = `<p class="lead-tier">同世代100人中、<b>上から${rank}番目</b>。真ん中の人(${man(med)})の<b>${(amt / med).toFixed(1)}倍</b>の貯金です。</p>`;
      else if (top <= 50) tier = `<p class="lead-tier">同世代100人中、<b>上から${rank}番目</b>。真ん中の${man(med)}を${man(amt - med)}上回っています。</p>`;
      else tier = `<p class="lead-tier">同世代100人中、上から${rank}番目。「みんな貯めてる」と感じるのは平均の錯覚で、<b>本当の真ん中は${man(med)}</b>。あなたは貯金ゼロの${(p.none_rate * 100).toFixed(0)}%より上にいます。</p>`;
      if (top > 50) { const gap = Math.max(0, med - amt); tier += nextBox('真ん中まで', `<p>あと<b>${man(gap)}</b>。${gap > 0 ? `月${(gap / 12).toFixed(1)}万円で1年、月${(gap / 24).toFixed(1)}万円なら2年で届きます。` : ''}</p><a class="btn ghost" href="/age/income/">収入の位置も確かめる<span class="arr"></span></a>`); }
      box.querySelector('.tier').innerHTML = tier;
      box.querySelector('.detail').innerHTML = `<table><tr><td>同世代で貯金ゼロの人</td><td>${(p.none_rate * 100).toFixed(1)}%</td></tr><tr><td>同世代の真ん中(中央値)</td><td>${man(med)}</td></tr></table><p class="muted small">J-FLEC「家計の金融行動に関する世論調査(2025年)」からの推計です。${p.note}</p>`;
      const b = bucketOf(top), path = `/s/s/${dec}/${hh}/${b || 'mid'}/`;
      const text = b ? `${dec}代・${hhL}で、貯金は同世代の上位${b}%以内でした。あなたは?` : `${dec}代${hhL}の貯金、真ん中は${man(med)}で${(p.none_rate * 100).toFixed(0)}%はゼロらしい。あなたは?`;
      shareBlock(box.querySelector('.share'), { url: location.origin + path, text, kind: b ? 'savings_top' : 'savings_mid' });
      statusBlock(box.querySelector('.status'), withAmt => ({ label: `${dec}代・${hhL}世帯の中で`, big: `貯金 上位${rank}%`, sub: `同世代100人中 上から${rank}番目`, gauge: cdf,
        rows: [...(withAmt ? [['貯金・投資の合計', man(amt)]] : []), ['同世代の真ん中', man(med)], ['同世代で貯金ゼロ', `${(p.none_rate * 100).toFixed(0)}%`]] }), 'savings');
      const fmt = e => `上位 ${Math.round(100 + (rank - 100) * e)}%`;
      if (animate) { window.histAdd && histAdd({ key: `s-${dec}-${hh}`, tool: '貯金', label: `${dec}代・${hhL} 上位${rank}%`, url: `/savings/${dec}s/` });
        track('reveal', { tool: 'savings', bucket: b || 'mid' }); await reveal(box, { scan: '同世代の貯蓄の分布と照合しています', cdf, fmt }); }
      else instant(box, cdf, fmt);
    };
    root.querySelector('.go').addEventListener('click', () => { revealed = true; root.querySelector('.go').firstChild.textContent = 'もう一度見る'; render(true); scrollToResult(); });
    root.addEventListener('change', () => { if (revealed) render(false); });
    root.addEventListener('input', () => { if (revealed) render(false); });
  }

  // ---------- 残業 ----------
  function zangyo() {
    const OT = M.overtime.industries, NAT = OT[0];
    const ind0 = root.dataset.ind || '';
    root.innerHTML = `<div class="row">
      <div><label>年齢</label><select id="age">${opt(Array.from({ length: 40 }, (_, i) => [20 + i, (20 + i) + '歳']), root.dataset.age || 27)}</select></div>
      <div><label>性別</label>${seg('g', [['all', '指定しない'], ['male', '男性'], ['female', '女性']], 'all')}</div></div>
      <div class="row"><div><label>業種</label><select id="ind">${opt([['', 'えらんでください']].concat(OT.slice(1).map(i => [i.slug, i.name])), ind0)}</select></div>
      <div><label>先月の残業時間(休日出勤を含む)</label><span class="yen"><input id="ot" type="number" inputmode="numeric" value="20" step="1" min="0"><em>時間</em></span></div></div>
      <div class="row"><div><label>月収(額面・残業代込み・任意)</label><span class="yen"><input id="mon" type="number" inputmode="decimal" placeholder="時給換算に使います" step="0.5" min="0"><em>万円</em></span></div></div>
      <button class="btn go block" type="button">同業・同世代の中での残業を見る<span class="arr"></span></button><div id="out"></div>`;
    let revealed = false;
    const render = async animate => {
      const age = Number(val('#age')), g = radio('g') || 'all', bi = bIndex(age), ot = Math.max(0, Number(val('#ot')) || 0), mon = Number(val('#mon')) || 0;
      const ind = OT.find(i => i.slug === val('#ind')) || NAT, pick = (o, k) => o[k][g][bi] ?? o[k].all[bi];
      const avg = pick(ind, 'ot') ?? pick(NAT, 'ot'), navg = pick(NAT, 'ot'), hrs = pick(ind, 'hours') ?? pick(NAT, 'hours'), kim = pick(ind, 'kimatte') ?? pick(NAT, 'kimatte');
      const ratio = avg > 0 ? ot / avg : 0, diff = ot - avg;
      const out = root.querySelector('#out'); if (!out.firstChild) out.innerHTML = shell('少ない', '多い'); const box = out.firstChild;
      const indName = ind === NAT ? '全業種' : ind.name, who = `${age}歳${GW[g] ? '・' + GW[g] : ''}・${indName}`;
      box.querySelector('.who').textContent = `${who}の平均(月${avg}時間)とくらべて、月${ot}時間の残業は`;
      box.querySelector('.rank').textContent = diff >= 0 ? `平均より月${diff.toFixed(0)}時間多い(年間で約${Math.round(diff * 12)}時間)` : `平均より月${Math.abs(diff).toFixed(0)}時間少ない(年間で約${Math.round(-diff * 12)}時間)`;
      let tier;
      if (ot >= 80) tier = `<p class="lead-tier">厚生労働省の労災認定基準で、健康障害との関連が強いとされる目安(複数月の平均で<b>月80時間</b>)に達しています。眠れない・食欲がないなど体調に変化があれば、早めに医療機関や相談窓口を頼ってください。</p><p><a href="https://kokoro.mhlw.go.jp/" target="_blank" rel="noopener">厚生労働省 こころの耳(働く人の相談窓口)</a></p>`;
      else if (ot >= 45) tier = `<p class="lead-tier">時間外労働の上限(原則<b>月45時間</b>・労働基準法)を超える水準です。同じ業種の同世代は平均${avg}時間。年間にすると約${Math.round(diff * 12)}時間、${Math.round(diff * 12 / 8)}日分も多く働いています。</p>`;
      else if (ratio >= 1.5) tier = `<p class="lead-tier">同じ業種の同世代の<b>${ratio.toFixed(1)}倍</b>。年間にすると約${Math.round(diff * 12)}時間、<b>${Math.round(diff * 12 / 8)}日分</b>多く働いている計算です。</p>`;
      else if (ratio >= 1) tier = `<p class="lead-tier">同じ業種の同世代より<b>少し多め</b>です(平均${avg}時間)。</p>`;
      else tier = `<p class="lead-tier">同じ業種の同世代より<b>少ない側</b>です。平均は月${avg}時間、全業種の同世代平均は${navg}時間。</p>`;
      let hourly = '';
      if (mon > 0) { const you = mon * 10000 / (hrs + ot), them = kim * 1000 / (hrs + avg); hourly = `<tr><td>あなたの時給換算</td><td><b>${yen(you)}</b></td></tr><tr><td>同業・同世代の時給換算</td><td>${yen(them)}</td></tr>`;
        tier += nextBox(you >= them ? '時給で見ると' : '時給で見ると…', `<p>${you >= them ? `同業の同世代より<b>時給${yen(you - them)}高い</b>働き方です。` : `同業の同世代より<b>時給${yen(them - you)}安く</b>働いている計算です。月給が同じでも、残業が多いほど時給は下がります。`}</p><a class="btn ghost" href="/zangyo/">残業が少ない業種を見る<span class="arr"></span></a>`); }
      else { const vs = OT.slice(1).map(i => i.ot.all[bi]).filter(v => v != null), lo = Math.min(...vs), hi = Math.max(...vs);
        tier += nextBox('業種で比べる', `<p>${ind === NAT ? '' : indName + 'の同世代は月' + avg + '時間。'}業種によって、同世代の残業は月${lo}〜${hi}時間と${(hi / Math.max(1, lo)).toFixed(1)}倍の差があります。</p><a class="btn ghost" href="/zangyo/">業種別の残業ランキングを見る<span class="arr"></span></a>`); }
      box.querySelector('.tier').innerHTML = tier;
      box.querySelector('.detail').innerHTML = `<table><tr><td>同業・同世代の平均</td><td>月${avg}時間</td></tr><tr><td>全業種・同世代の平均</td><td>月${navg}時間</td></tr><tr><td>同業・同世代の所定労働時間</td><td>月${hrs}時間</td></tr>${hourly}</table>
        <p class="muted small">厚生労働省「賃金構造基本統計調査」(${M.overtime._note.match(/\d{4}/)[0]}年・6月分)の超過実労働時間数との比較です。分布は公表されていないため、順位ではなく平均との比較で示しています。</p>`;
      const head = `${age}歳・${indName}`;
      shareBlock(box.querySelector('.share'), { url: location.origin + '/zangyo/', text: `${head}の残業、同業同世代の平均は月${avg}時間らしい。あなたは?`, kind: 'zangyo' });
      statusBlock(box.querySelector('.status'), withAmt => ({ label: `${who}の中で`, big: ot === 0 ? '残業ゼロ' : `残業 平均の${ratio.toFixed(1)}倍`, sub: diff >= 0 ? `月${diff.toFixed(0)}時間多い(年${Math.round(diff * 12)}時間)` : `月${Math.abs(diff).toFixed(0)}時間少ない`, gauge: Math.min(1, ratio / 3), gaugeL: '少ない', gaugeR: '多い',
        rows: [['先月の残業', `${ot}時間`], ['同業・同世代の平均', `${avg}時間`], ['全業種・同世代の平均', `${navg}時間`], ...(mon > 0 ? [['時給換算', withAmt ? yen(mon * 10000 / (hrs + ot)) : '—']] : [])] }), 'zangyo');
      const cdf = Math.min(1, ratio / 3), fmt = e => ot === 0 ? '残業ゼロ' : `平均の ${(ratio * e).toFixed(1)}倍`;
      if (animate) { window.histAdd && histAdd({ key: `z-${age}-${g}-${ind.slug}`, tool: '残業', label: `${who} ${ot === 0 ? '残業ゼロ' : '平均の' + ratio.toFixed(1) + '倍'}`, url: ind === NAT ? '/zangyo/' : `/zangyo/${ind.slug}/` });
        track('reveal', { tool: 'zangyo' }); await reveal(box, { scan: '同じ業種・同世代の労働時間と照合しています', cdf, fmt }); }
      else instant(box, cdf, fmt);
    };
    root.querySelector('.go').addEventListener('click', () => { revealed = true; root.querySelector('.go').firstChild.textContent = 'もう一度見る'; render(true); scrollToResult(); });
    root.addEventListener('change', () => { if (revealed) render(false); });
    root.addEventListener('input', () => { if (revealed) render(false); });
  }

  // ---------- 転職 ----------
  function up() {
    const rows = S.job_change_wage.rows, di = S.job_change_di;
    root.innerHTML = `<div class="row"><div><label>あなたの年齢</label><select id="age">${opt(Array.from({ length: 20 }, (_, i) => [20 + i, (20 + i) + '歳']), root.dataset.age || 27)}</select></div></div><div class="result" id="out"></div>`;
    const calc = () => {
      const age = Number(val('#age')), br = bracketOf(age);
      const r = rows.find(x => x.age === br) || rows[0], col = di.cols.indexOf(br), y = '2023', dval = col >= 0 ? di.rows[y][col] : di.rows[y][0];
      root.querySelector('#out').innerHTML = `<div>${r.age === '全体' ? '転職した人' : br + 'で転職した人'}のうち、前の会社より年収が</div><div class="big">上がった ${r.up}% ／ 下がった ${r.down}%</div>
        <div class="bar"><span style="width:90px">上がった</span><i style="width:${r.up * 3}px"></i><span>${r.up}%(うち1割以上 ${r.up10}%)</span></div>
        <div class="bar"><span style="width:90px">下がった</span><i style="width:${r.down * 3}px;background:#c3c2b7"></i><span>${r.down}%</span></div>
        <table><tr><td>全年齢で『上がった』人</td><td>${rows[0].up}%</td></tr><tr><td>上がった人−下がった人(${y}年・${col >= 0 ? br : '年齢計'})</td><td>${dval > 0 ? '+' : ''}${dval} pt</td></tr></table>
        <p class="muted small">${r.age === '全体' ? 'この年齢の公表値が未取得のため全体の値です。' : ''}厚労省「雇用動向調査」${S.job_change_wage.period}、差はJILPT集計(1割以上の増加−1割以上の減少)。</p>
        <p><a class="btn" href="/tenshoku/scale/">会社の規模でいくら変わるか見る<span class="arr"></span></a></p>${affBlock('career')}`;
    };
    root.addEventListener('change', calc); calc();
  }
  // ---------- カードの年会費 ----------
  async function card() {
    const C = await fetch('/static/cards.json').then(r => r.json());
    root.innerHTML = `<div class="row"><div><label>カードで払う金額(毎月)</label><span class="yen"><input id="spend" type="number" inputmode="numeric" value="10" step="1" min="0"><em>万円</em></span></div></div><div id="out"></div>`;
    const calc = () => {
      const m = Math.max(0, Number(val('#spend')) || 0), y = m * 12 * 10000;
      const rows = C.cards.slice().sort((a, b) => a.fee_year - b.fee_year).map(c => {
        const fee2 = c.free_after_spend && y >= c.free_after_spend ? 0 : c.fee_year, pct = y > 0 ? fee2 / y * 100 : null;
        return `<tr><td>${c.name}</td><td>${c.fee_year.toLocaleString()}円${c.free_after_spend ? `<small>${y >= c.free_after_spend ? '2年目から0円(年100万円以上の利用)' : '年100万円以上の利用で2年目から0円'}</small>` : ''}</td><td><b>${pct == null ? '—' : pct.toFixed(1) + '%'}</b></td></tr>`;
      }).join('');
      root.querySelector('#out').innerHTML = `<div class="result"><div>年間の利用額 <b>${man(m * 12)}</b> に対して、年会費は</div>
        <table><thead><tr><th>カード</th><th>年会費</th><th>利用額に対する割合</th></tr></thead><tbody>${rows}</tbody></table>
        <p class="muted small">割合が、ポイントや特典で受け取れる価値(還元率など)を下回れば、年会費の元が取れる目安です。年会費は${C._meta.checked}時点の公式情報です。</p></div>`;
    };
    root.addEventListener('input', calc); calc();
  }
  if (root) ({ income, savings, up, zangyo, card })[root.dataset.tool]?.();

  // ---------- ランキング対決(都道府県・職種) ----------
  document.querySelectorAll('[data-vs]').forEach(el => {
    const D = JSON.parse(document.getElementById(el.dataset.vs).textContent), isPref = D.kind === 'pref';
    const items = D.items, BRS = D.brackets, h = new URLSearchParams(location.hash.slice(1));
    const [a0, b0] = (h.get('vs') || D.default).split(',');
    el.innerHTML = `<div class="row"><div><label>${isPref ? '都道府県' : '職種'} A</label><select class="va">${opt(items.map(i => [i.slug, i.name]), a0)}</select></div>
      <div><label>${isPref ? '都道府県' : '職種'} B</label><select class="vb">${opt(items.map(i => [i.slug, i.name]), b0)}</select></div>
      <div><label>年齢</label><select class="vbr">${opt(BRS.map((b, i) => [i, b]), h.get('br') || 1)}</select></div>
      ${isPref ? `<div><label>性別</label><select class="vg">${opt([['all', '男女計'], ['male', '男性'], ['female', '女性']], h.get('g') || 'all')}</select></div>` : ''}</div>
      <div class="vs-out"></div><div class="share"></div>`;
    const run = () => {
      const A = items.find(i => i.slug === el.querySelector('.va').value), B = items.find(i => i.slug === el.querySelector('.vb').value);
      const bi = Number(el.querySelector('.vbr').value), g = isPref ? el.querySelector('.vg').value : 'all';
      const va = isPref ? A.v[g][bi] : A.v[bi], vb = isPref ? B.v[g][bi] : B.v[bi];
      const box = el.querySelector('.vs-out');
      if (va == null || vb == null) { box.innerHTML = `<p class="muted">この年齢は人数が少ないため比較できません。</p>`; el.querySelector('.share').innerHTML = ''; return; }
      const mx = Math.max(va, vb), win = va === vb ? null : (va > vb ? A : B), diff = Math.abs(va - vb);
      const label = `${BRS[bi]}${isPref && g !== 'all' ? '・' + G[g] : ''}の推計年収`;
      box.innerHTML = `<div class="vs-title">${label}</div>
        ${[[A, va], [B, vb]].map(([it, v]) => `<div class="vs-row${win === it ? ' win' : ''}"><span class="vs-name">${it.name}</span><span class="vs-bar"><i style="width:${(v / mx * 100).toFixed(1)}%"></i></span><span class="vs-val">${man(v)}</span></div>`).join('')}
        <p class="vs-verdict">${win ? `<b>${win.name}</b>が<b>${man(diff)}</b>上回っています` : '同じ水準です'}${isPref ? `(全国順位 ${A.rank[g][bi]}位 vs ${B.rank[g][bi]}位)` : ''}</p>`;
      const hash = `vs=${A.slug},${B.slug}&br=${bi}${isPref ? '&g=' + g : ''}`; history.replaceState(null, '', '#' + hash);
      shareBlock(el.querySelector('.share'), { url: location.origin + location.pathname + '#' + hash, kind: 'vs_' + D.kind, text: `${A.name} ${man(va)} vs ${B.name} ${man(vb)}(${label})。差は${man(diff)}。` });
      track('vs', { kind: D.kind });
    };
    el.addEventListener('change', run); run();
  });
})();
