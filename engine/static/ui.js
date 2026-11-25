/* 共通UI: メニュー開閉 / ヘッダーの影 / 上へ戻る / 下部固定CTA / トップの『10秒診断』フォーム */
(function () {
  const burger = document.querySelector('.burger'), drawer = document.getElementById('drawer');
  const setOpen = open => {
    burger.setAttribute('aria-expanded', open); burger.setAttribute('aria-label', open ? 'メニューを閉じる' : 'メニューを開く');
    drawer.classList.toggle('open', open); drawer.setAttribute('aria-hidden', !open); document.body.classList.toggle('menu-open', open);
    if (open) { const f = drawer.querySelector('a'); f && f.focus({ preventScroll: true }); }
  };
  if (burger && drawer) {
    burger.addEventListener('click', () => setOpen(burger.getAttribute('aria-expanded') !== 'true'));
    drawer.addEventListener('click', e => { if (e.target.closest('a')) setOpen(false); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && drawer.classList.contains('open')) { setOpen(false); burger.focus(); } });
  }
  const hd = document.querySelector('.hd'), top = document.querySelector('.totop'), cta = document.querySelector('.stickycta');
  const hero = document.querySelector('.hero'), hasTool = document.querySelector('[data-tool]');
  const onScroll = () => {
    const y = window.scrollY; hd && hd.classList.toggle('scrolled', y > 4); top && top.classList.toggle('show', y > 600);
    if (cta) { const limit = hero ? hero.offsetTop + hero.offsetHeight : 500; cta.classList.toggle('show', !hasTool && y > limit); }
  };
  addEventListener('scroll', onScroll, { passive: true }); onScroll();
  top && top.addEventListener('click', () => scrollTo({ top: 0 }));
  // トップの見出し: 候補を訪問者ごとにランダムに1つ固定(?hv=id で指定表示)。診断の開始率は GA の hero パラメータで比べる
  const h1 = document.querySelector('.hero-h[data-variants]');
  if (h1) {
    try {
      const V = JSON.parse(h1.dataset.variants), qs = new URLSearchParams(location.search).get('hv');
      let id = qs || localStorage.getItem('hv'); let v = V.find(x => x.id === id);
      if (!v) { v = V[Math.floor(Math.random() * V.length)]; }
      if (!qs) localStorage.setItem('hv', v.id);
      h1.innerHTML = `<span class="l1">${v.l1[0]}<small>${v.l1[1]}</small></span><span class="l2"><small>${v.l2[0]}</small>${v.l2[1]}</span>`;
      const sub = document.querySelector('.hero-sub'); if (sub) sub.textContent = v.sub;
      window.gtag && gtag('event', 'hero_view', { hero: v.id });
    } catch (_) {}
  }
  // トップの診断フォーム: 年収・月収は URL に載せず、この端末の sessionStorage だけで受け渡す
  const q = document.querySelector('form.quick');
  if (q) {
    const sync = () => { const m = (q.querySelector('input[name=mode]:checked') || {}).value === 'm'; q.querySelectorAll('.q-y').forEach(e => e.hidden = m); q.querySelectorAll('.q-m').forEach(e => e.hidden = !m); };
    q.addEventListener('change', e => { if (e.target.name === 'mode') sync(); }); sync();
    q.addEventListener('submit', e => {
      e.preventDefault();
      const age = q.age.value, g = (q.querySelector('input[name=g]:checked') || {}).value || 'all', mode = (q.querySelector('input[name=mode]:checked') || {}).value || 'y';
      const field = mode === 'm' ? q.mon : q.inc, v = Number(field.value);
      if (!v || v <= 0) { field.focus(); field.setAttribute('aria-invalid', 'true'); window.toast && toast(mode === 'm' ? '月収を入れてください' : '年収を入れてください'); return; }
      const data = mode === 'm' ? { mode, mon: v, bon: q.bon.value } : { mode, inc: v };
      try { sessionStorage.setItem('quick', JSON.stringify(Object.assign(data, { age, g, t: Date.now() }))); } catch (_) {}
      window.gtag && gtag('event', 'quick_submit', { hero: localStorage.getItem('hv') || '', mode });
      location.href = `/age/${age}/${g === 'all' ? '' : g + '/'}#tool-income`;
    });
  }
})();

/* ===== v4: UIパターン ===== */
(function () {
  const reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---- Toast: 短い通知を出して自動で消す。action を渡すと『元に戻す』などのボタン付き ----
  let wrap;
  window.toast = (msg, { action, onAction, ms = 2600 } = {}) => {
    if (!wrap) { wrap = document.createElement('div'); wrap.className = 'toasts'; wrap.setAttribute('role', 'status'); wrap.setAttribute('aria-live', 'polite'); document.body.appendChild(wrap); }
    const t = document.createElement('div'); t.className = 'toast'; t.innerHTML = `<span></span>${action ? '<button type="button"></button>' : ''}`;
    t.querySelector('span').textContent = msg; if (action) { const b = t.querySelector('button'); b.textContent = action; b.onclick = () => { onAction && onAction(); hide(); }; }
    wrap.appendChild(t); requestAnimationFrame(() => t.classList.add('in'));
    const hide = () => { t.classList.remove('in'); setTimeout(() => t.remove(), 250); };
    setTimeout(hide, ms); return hide;
  };

  // ---- ボタンを押した手応え(波紋) ----
  document.addEventListener('pointerdown', e => {
    const b = e.target.closest('.btn,.sbtn,.seg span,.q-seg span,.agechips a,.icard-box,.fact'); if (!b || reduce) return;
    const r = b.getBoundingClientRect(), s = document.createElement('i'), d = Math.max(r.width, r.height) * 2;
    s.className = 'ripple'; s.style.cssText = `width:${d}px;height:${d}px;left:${e.clientX - r.left - d / 2}px;top:${e.clientY - r.top - d / 2}px`;
    if (getComputedStyle(b).position === 'static') b.style.position = 'relative'; b.style.overflow = 'hidden'; b.appendChild(s); setTimeout(() => s.remove(), 600);
  });

  // ---- Kinetic typography: キャッチコピーを1文字ずつ立ち上げる ----
  const kin = el => {
    if (!el || reduce) return;
    let i = 0; const walk = n => [...n.childNodes].forEach(c => {
      if (c.nodeType === 3) { const f = document.createDocumentFragment(); [...c.textContent].forEach(ch => { const s = document.createElement('span'); s.className = 'kc'; s.style.setProperty('--d', `${i++ * 45}ms`); s.textContent = ch; f.appendChild(s); }); c.replaceWith(f); }
      else if (c.nodeType === 1) walk(c);
    }); walk(el); el.classList.add('kin');
  };
  window.__kin = kin; kin(document.querySelector('.hero-h'));

  // ---- Infographic: 画面に入ったら数字を数え上げ、グラフを伸ばす ----
  const io = 'IntersectionObserver' in window ? new IntersectionObserver(es => es.forEach(en => { if (!en.isIntersecting) return; io.unobserve(en.target); play(en.target); }), { threshold: .35 }) : null;
  const play = el => {
    if (el.matches('[data-count]')) {
      const to = parseFloat(el.dataset.count), dec = (el.dataset.count.split('.')[1] || '').length, t0 = performance.now(), dur = 1100;
      const step = now => { const k = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - k, 3); el.textContent = (to * e).toFixed(dec); k < 1 && requestAnimationFrame(step); };
      reduce ? (el.textContent = el.dataset.count) : requestAnimationFrame(step);
    } else el.classList.add('play');
  };
  document.querySelectorAll('[data-count],.hero-viz,.vs').forEach(el => io ? io.observe(el) : play(el));

  // ---- Bottom sheet: スマホでは下からせり上がり、下へスワイプで閉じる ----
  window.sheet = (html, { label = '', onClose } = {}) => {
    const ov = document.createElement('div'); ov.className = 'sheet-ov';
    ov.innerHTML = `<div class="sheet" role="dialog" aria-modal="true" aria-label="${label}"><div class="sheet-grip" aria-hidden="true"></div><div class="sheet-body"></div></div>`;
    ov.querySelector('.sheet-body').innerHTML = html; document.body.appendChild(ov); document.body.classList.add('menu-open');
    requestAnimationFrame(() => ov.classList.add('in'));
    const sh = ov.querySelector('.sheet');
    const close = () => { ov.classList.remove('in'); document.body.classList.remove('menu-open'); setTimeout(() => ov.remove(), 260); onClose && onClose(); document.removeEventListener('keydown', esc); };
    const esc = e => e.key === 'Escape' && close(); document.addEventListener('keydown', esc);
    ov.addEventListener('click', e => { if (e.target === ov || e.target.closest('[data-close]')) close(); });
    let y0 = null, dy = 0;
    sh.addEventListener('touchstart', e => { if (sh.querySelector('.sheet-body').scrollTop > 0) return; y0 = e.touches[0].clientY; dy = 0; sh.style.transition = 'none'; }, { passive: true });
    sh.addEventListener('touchmove', e => { if (y0 == null) return; dy = Math.max(0, e.touches[0].clientY - y0); sh.style.transform = `translateY(${dy}px)`; }, { passive: true });
    sh.addEventListener('touchend', () => { if (y0 == null) return; sh.style.transition = ''; sh.style.transform = ''; if (dy > 90) close(); y0 = null; });
    return { el: ov, close };
  };

  // ---- 診断履歴: この端末だけに『順位』を残す(金額は残さない)。スワイプで削除 ----
  const KEY = 'dk_hist';
  const load = () => { try { return JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (_) { return []; } };
  const save = h => { try { localStorage.setItem(KEY, JSON.stringify(h.slice(0, 12))); } catch (_) {} };
  window.histAdd = item => { const h = load().filter(x => x.key !== item.key); h.unshift(Object.assign({ t: Date.now() }, item)); save(h); };
  const slot = document.getElementById('history-slot');
  const render = () => {
    if (!slot) return; const h = load();
    if (!h.length) { slot.innerHTML = ''; return; }
    slot.innerHTML = `<section class="hist wrap"><div class="hist-h"><b>あなたの最近の診断</b><button type="button" class="hist-clear">すべて消す</button></div>
      <ul>${h.map((x, i) => `<li data-i="${i}"><div class="hist-row"><a href="${x.url}"><span class="hist-tag">${x.tool}</span><b>${x.label}</b><small>${new Date(x.t).toLocaleDateString('ja-JP')}</small></a></div><button type="button" class="hist-del" aria-label="この履歴を消す">消す</button></li>`).join('')}</ul>
      <p class="hist-note">この端末の中だけに、順位だけを残しています(金額は保存しません)。スマホは左にスワイプで消せます。</p></section>`;
    slot.querySelector('.hist-clear').onclick = () => { const b = load(); save([]); render(); toast('履歴をすべて消しました', { action: '元に戻す', onAction: () => { save(b); render(); } }); };
    slot.querySelectorAll('li').forEach(li => {
      const row = li.querySelector('.hist-row'), del = () => { const h2 = load(), i = +li.dataset.i, rm = h2.splice(i, 1)[0]; save(h2); render(); toast('履歴を消しました', { action: '元に戻す', onAction: () => { const h3 = load(); h3.splice(i, 0, rm); save(h3); render(); } }); };
      li.querySelector('.hist-del').onclick = del;
      let x0 = null, dx = 0;
      row.addEventListener('touchstart', e => { x0 = e.touches[0].clientX; dx = 0; row.style.transition = 'none'; }, { passive: true });
      row.addEventListener('touchmove', e => { if (x0 == null) return; dx = Math.min(0, e.touches[0].clientX - x0); row.style.transform = `translateX(${Math.max(dx, -96)}px)`; }, { passive: true });
      row.addEventListener('touchend', () => { row.style.transition = ''; if (dx < -60) { row.style.transform = 'translateX(-88px)'; li.classList.add('open'); } else { row.style.transform = ''; li.classList.remove('open'); } x0 = null; });
    });
  };
  render();
})();
