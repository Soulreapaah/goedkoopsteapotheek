(function(){
'use strict';
// GoedkoopsteApotheek: search suggestions, the search page with filters, sorting of the lists, the photo viewer, the rows of
// cards, the note about the other country's site and the anonymous count of click-outs. Every page works without this
// script; it only adds comfort.
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const norm = s => String(s).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
const euro = v => v == null ? '' : '€ ' + Number(v).toFixed(2).replace('.', ',').replace(/\B(?=(\d{3})+(?!\d))/g, '.');
const ARROW = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M5 12h14M13 6l6 6-6 6"/></svg>';
const EXT = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>';
const INDEX = {};
// search-index.json rows (goedkoopsteapotheek/build.py index_row): [ean, name, brand, price, our page, photo, category key,
//   content, shops in stock, label, cheapest shop, its link, sponsored (1/0), price difference between shops, deal score,
//   rank, price per unit as text, traits (goedkoopsteapotheek/traits.py, space-separated), [rating out of 5, number of ratings] or null]
function loadIndex(url){
  if (!INDEX[url]) INDEX[url] = fetch(url).then(r => r.json()).then(rows => rows.map(r => ({n:r[0], name:r[1], brand:r[2], price:r[3], url:r[4], img:r[5],
    cat:r[6], size:r[7], shops:r[8] || 0, label:r[9] || '', shop:r[10] || '', go:r[11] || '', sponsored:!!r[12], spread:r[13] || 0,
    deal:r[14] || 0, rank:r[15], unit:r[16] || '', tags:' ' + (r[17] || '') + ' ', rating:r[18] || null, key:' ' + norm(r[1] + ' ' + r[2] + ' ' + r[0])})));
  return INDEX[url];
}
// one sort for the lists and the search page (SORTS in goedkoopsteapotheek/build.py); without the number a product goes last
const SORT_KEY = {
  '': r => -(r.rank == null ? 99999 : r.rank), rel: r => -(r.rank == null ? 99999 : r.rank),
  deal: r => r.price == null ? null : r.deal, price: r => r.price == null ? null : -r.price,
  spread: r => r.spread > 0 ? r.spread : null, name: r => null,
};
const sortRows = (list, k, get = x => x) => {
  if (k === 'name') return list.slice().sort((a, b) => String(get(a).name).localeCompare(String(get(b).name), 'nl'));
  const key = SORT_KEY[k] || SORT_KEY[''];
  return list.map(x => { const r = get(x); return [key(r), r, x]; })
    .sort((a, b) => ((a[0] == null) - (b[0] == null)) || (a[0] == null ? 0 : b[0] - a[0]) || String(a[1].name).localeCompare(String(b[1].name), 'nl'))
    .map(t => t[2]);
};
function search(rows, q){
  const t = norm(q).split(' ').filter(Boolean); if (!t.length) return [];
  return rows.map(r => {
    let score = 0;
    for (const x of t){
      if (r.n === x) score += 100; else if (r.key.includes(' ' + x + ' ') || r.key.endsWith(' ' + x)) score += 12;
      else if (r.key.includes(' ' + x)) score += 8; else if (x.length > 2 && r.key.includes(x)) score += 3; else return null;
    }
    return {r, score: score + (r.price != null ? 2 : 0) - Math.min(r.rank || 0, 2000) / 1000};
  }).filter(Boolean).sort((a, b) => b.score - a.score).slice(0, 80).map(x => x.r);
}
// the same card as the card macro (templates/macros.html)
const COUNTRY = document.body.dataset.country || '';
const dec1 = v => Number(v).toFixed(1).replace('.', ',');
const card = r => {
  const meta = `<span class="pcard-theme">${esc(r.brand)}</span>` + (r.rating ? `<span class="pcard-rate"><span class="stars stars-sm" style="--pct:${(r.rating[0] / 5 * 100).toFixed(1)}%" aria-hidden="true"></span>${dec1(r.rating[0])} <small>(${Number(r.rating[1]).toLocaleString('nl-BE')})</small></span>` : '');
  const price = r.price != null && r.go
    ? `<li class="pq-row${r.sponsored ? ' has-src' : ''}"><span class="pq-pp"><b class="pq-p">${euro(r.price)}</b>${r.unit ? `<span class="pq-unit">${esc(r.unit)}</span>` : ''}</span><span class="pq-at">${r.shops > 1 ? `laagste van ${r.shops} winkels` : `bij ${esc(r.shop)}`}</span><a class="btn btn-primary pq-btn" data-go="${esc(r.shop)}|${COUNTRY}" href="${esc(r.go)}" rel="${r.sponsored ? 'sponsored ' : ''}nofollow noopener" target="_blank" aria-label="Naar ${esc(r.shop)}, ${euro(r.price)}${r.sponsored ? ' (partnerlink)' : ''}"><span class="pq-btn-l">Naar ${esc(r.shop)}</span>${EXT}</a>${r.sponsored ? '<span class="pq-src">Partnerlink: wij krijgen commissie</span>' : ''}</li>`
    : `<li class="pq-row is-none"><span class="pq-na">Nu niet op voorraad</span><a class="btn btn-secondary pq-btn" href="${esc(r.url)}"><span class="pq-btn-l">Bekijk prijzen</span>${ARROW}</a></li>`;
  return `<article class="pcard pcard-v5" data-n="${esc(r.n)}"><div class="pcard-media"><a class="pcard-img" href="${esc(r.url)}" tabindex="-1" aria-hidden="true">${r.img ? `<img src="${esc(r.img)}" alt="${esc(r.name)}" loading="lazy" width="240" height="180" referrerpolicy="no-referrer">` : `<span>${esc(r.brand)}</span>`}</a>`
    + (r.label ? `<span class="tag tag-${/verschil/.test(r.label) ? 'blue' : 'green'} pcard-label">${esc(r.label)}</span>` : '') + `</div>`
    + `<h3 class="pcard-t"><a href="${esc(r.url)}">${esc(r.name)}</a></h3><p class="pcard-meta">${meta}</p><div class="pq"><ul class="pq-rows">${price}</ul></div></article>`;
};

// search suggestions in the header
document.querySelectorAll('form.sbox').forEach(form => {
  const input = form.querySelector('input[type=search]'), list = form.querySelector('.sugg'), idx = form.dataset.index;
  let timer = null, active = -1;
  const opts = () => [...list.querySelectorAll('[role=option]:not([aria-disabled])')];
  const setActive = i => {
    const o = opts(); active = o.length ? i : -1;
    o.forEach((x, j) => x.classList.toggle('is-active', j === active));
    if (active < 0) input.removeAttribute('aria-activedescendant');
    else { input.setAttribute('aria-activedescendant', o[active].id); o[active].scrollIntoView({block: 'nearest'}); }
  };
  const close = () => { list.hidden = true; input.setAttribute('aria-expanded', 'false'); setActive(-1); };
  input.addEventListener('focus', () => { loadIndex(idx); });
  input.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const q = input.value.trim(); if (!q){ close(); return; }
      const res = search(await loadIndex(idx), q).slice(0, 6);
      list.innerHTML = res.length ? res.map((r, i) => `<a class="sugg-item" role="option" id="${list.id}-${i}" href="${esc(r.url)}">${r.img ? `<img class="sugg-img" src="${esc(r.img)}" alt="" width="40" height="40" referrerpolicy="no-referrer">` : ''}<div class="sugg-txt"><span class="sugg-n">${esc(r.brand)}</span><span class="sugg-name">${esc(r.name)}</span></div>${r.price != null ? `<div class="sugg-price"><small>vanaf</small>${euro(r.price)}</div>` : ''}</a>`).join('') + `<a class="sugg-all" role="option" id="${list.id}-all" href="${form.action}?q=${encodeURIComponent(q)}">Alle resultaten voor “${esc(q)}”</a>` : `<div class="sugg-empty" role="option" aria-disabled="true">Geen producten gevonden voor “${esc(q)}”.</div>`;
      list.hidden = false; input.setAttribute('aria-expanded', 'true'); setActive(-1);
    }, 60);
  });
  input.addEventListener('keydown', e => {
    if (e.key === 'Escape') { close(); return; }
    const o = opts(), down = e.key === 'ArrowDown';
    if (list.hidden || !o.length) return;
    if (down || e.key === 'ArrowUp') { e.preventDefault(); setActive(active < 0 ? (down ? 0 : o.length - 1) : (active + (down ? 1 : -1) + o.length) % o.length); }
    else if (e.key === 'Enter' && active >= 0) { e.preventDefault(); o[active].click(); }
  });
  form.addEventListener('submit', async e => {  // an EAN goes straight to its page
    const q = input.value.trim().replace(/\s+/g, '');
    if (/^\d{8,14}$/.test(q)){ e.preventDefault(); const hit = (await loadIndex(idx)).find(r => r.n === q.padStart(13, '0')); location.href = hit ? hit.url : form.action + '?q=' + encodeURIComponent(q); }
  });
  document.addEventListener('click', e => { if (!form.contains(e.target)) close(); });
});

// the search page: free text plus filters and sort; the state lives in the URL, so a view can be linked
const results = document.getElementById('search-results');
if (results){
  const form = document.getElementById('search-filters'), count = document.getElementById('res-count'), more = document.getElementById('search-more');
  const title = document.getElementById('search-title'), STEP = 60;
  const params = new URLSearchParams(location.search);
  let shown = STEP;
  for (const el of form.elements){
    if (!el.name || !params.has(el.name)) continue;
    if (el.type === 'checkbox') el.checked = params.get(el.name) === '1'; else el.value = params.get(el.name);
  }
  document.querySelectorAll('input[form="search-filters"]').forEach(el => { if (params.has(el.name)) el.checked = el.value === params.get(el.name); });
  const q = params.get('q') || '';
  const panel = document.getElementById('filter-panel'), openBtn = document.querySelector('.js-filter-open'), nBadge = document.querySelector('.js-filter-n');
  const showPanel = on => { if (!panel || !openBtn) return; panel.classList.toggle('open', on); openBtn.setAttribute('aria-expanded', on ? 'true' : 'false'); };
  loadIndex(results.dataset.index).then(rows => {
    const inp = document.getElementById('q'); if (inp) inp.value = q;
    const base = q ? search(rows, q) : rows.slice();
    const render = () => {
      const f = Object.fromEntries(new FormData(form));
      const sortEl = document.querySelector('input[form="search-filters"]:checked');
      const sort = sortEl ? sortEl.value : 'rel';
      const max = parseFloat(f.max) || 0, min = parseFloat(f.min) || 0;
      let hits = base.filter(r => (!f.merk || r.brand === f.merk) && (!f.cat || r.cat === f.cat)
        && (!max || (r.price != null && r.price <= max)) && (!min || (r.price != null && r.price >= min))
        && (!f.stock || r.price != null) && (!f.multi || r.shops >= 2)
        && (!f.huid || r.tags.includes(' ' + f.huid + ' ')) && (!f.ing || r.tags.includes(' ' + f.ing + ' '))
        && (!f.spf || r.tags.includes(' ' + f.spf + ' ')) && (!f.pv || r.tags.includes(' parfumvrij ')) && (!f.rated || r.rating));
      if (!(sort === 'rel' && q)) hits = sortRows(hits, sort);
      title.textContent = q ? `Resultaten voor “${q}”` : (f.merk ? `${f.merk}` : 'Alle producten');
      count.textContent = `${hits.length.toLocaleString('nl-BE')} ${hits.length === 1 ? 'product' : 'producten'}`;
      results.innerHTML = hits.slice(0, shown).map(card).join('') || `<div class="empty">Geen producten gevonden${q ? ` voor “${esc(q)}”` : ''}. Probeer minder filters of een merk, bijvoorbeeld Eucerin.</div>`;
      more.hidden = hits.length <= shown;
      const p = new URLSearchParams();
      if (q) p.set('q', q);
      for (const [k, v] of Object.entries(f)) if (v) p.set(k, v);
      if (sort !== 'rel') p.set('sort', sort);
      history.replaceState(null, '', location.pathname + (p.toString() ? '?' + p : ''));
      const n = ['merk', 'cat', 'min', 'max', 'stock', 'multi', 'huid', 'ing', 'spf', 'pv', 'rated'].filter(k => f[k]).length;
      if (nBadge) { nBadge.textContent = String(n); nBadge.hidden = !n; }
    };
    if (openBtn) openBtn.addEventListener('click', () => showPanel(!panel.classList.contains('open')));
    form.querySelector('.js-filter-done')?.addEventListener('click', () => { showPanel(false); openBtn && openBtn.focus(); });
    form.querySelector('.js-filter-reset')?.addEventListener('click', () => { form.reset(); shown = STEP; render(); });
    form.addEventListener('input', () => { shown = STEP; render(); });
    form.addEventListener('change', () => { shown = STEP; render(); });
    document.querySelectorAll('input[form="search-filters"]').forEach(el => el.addEventListener('change', () => { shown = STEP; render(); }));
    more.addEventListener('click', () => { shown += STEP; render(); });
    render();
  });
}

// list pages: sort the cards in place with the buttons above them; the choice lives in the URL (?sort=price)
document.querySelectorAll('.sortbar').forEach(bar => {
  let grid = bar.nextElementSibling;
  while (grid && !grid.classList.contains('rlist')) grid = grid.nextElementSibling;
  if (!grid || !bar.querySelector('button[data-sort]')) return;
  const cards = [...grid.querySelectorAll(':scope > .pcard')];
  const num = (c, k) => c.dataset[k] === '' || c.dataset[k] == null ? null : parseFloat(c.dataset[k]);
  const rec = c => ({name: c.dataset.name || '', price: num(c, 'price'), spread: num(c, 'spread'), deal: num(c, 'deal'), rank: num(c, 'rank')});
  const apply = (b, push) => {
    const k = b.dataset.sort;
    sortRows(cards, k, rec).forEach(c => grid.appendChild(c));
    bar.querySelectorAll('[data-sort]').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
    if (push) { const u = new URL(location.href); k ? u.searchParams.set('sort', k) : u.searchParams.delete('sort'); history.replaceState(null, '', u.pathname + u.search); }
  };
  bar.addEventListener('click', e => { const b = e.target.closest('button[data-sort]'); if (b) apply(b, true); });
  const want = new URLSearchParams(location.search).get('sort');
  const start = want != null && [...bar.querySelectorAll('button[data-sort]')].find(b => b.dataset.sort === want);
  if (start) apply(start, false);
});

// the product page: a buy bar appears once the price box is out of view
const buybar = document.querySelector('.buybar'), buyAnchor = document.querySelector('.sp-cta');
if (buybar && buyAnchor && window.IntersectionObserver){
  new IntersectionObserver(([e]) => {
    buybar.hidden = e.isIntersecting || e.boundingClientRect.top > 0;
    document.documentElement.style.scrollPaddingBottom = buybar.hidden ? '' : buybar.offsetHeight + 'px';
  }).observe(buyAnchor);
}

// The note about the other country's site: shown when the device's time zone is that country's, until the visitor closes
// it (kept in this browser, localStorage ga.landnote). It only shows a link: nobody is ever sent to another page.
document.querySelectorAll('.land-note').forEach(note => {
  let tz = '', closed = false;
  try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
  try { closed = localStorage.getItem('ga.landnote') === note.dataset.code; } catch (e) {}
  if (!closed && (note.dataset.tz || '').split(',').includes(tz)) note.hidden = false;
  const x = note.querySelector('.land-note-x');
  if (x) x.addEventListener('click', () => { note.hidden = true; try { localStorage.setItem('ga.landnote', note.dataset.code); } catch (e) {} });
});

// the product page: the photos, large on a click; with more than one, arrows move through them
document.querySelectorAll('.js-zoom').forEach(box => {
  const dlg = document.getElementById('zoom'), fig = box.closest('figure');
  const slides = () => [...box.querySelectorAll('.sp-img')];
  const at = () => Math.round(box.scrollLeft / Math.max(box.clientWidth, 1));
  if (dlg && dlg.showModal) {
    const open = img => { if (!img) return; dlg.querySelector('img').src = img.currentSrc || img.src; dlg.showModal(); };
    box.addEventListener('click', e => open(e.target.closest('img')));
    box.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open((slides()[at()] || box).querySelector('img')); } });
    dlg.addEventListener('click', () => dlg.close());
  }
  const count = fig && fig.querySelector('.sp-count');
  const go = d => { const n = slides().length; if (n > 1) box.scrollTo({left: ((at() + d + n) % n) * box.clientWidth, behavior: 'smooth'}); };
  fig && fig.querySelector('.sp-prev')?.addEventListener('click', () => go(-1));
  fig && fig.querySelector('.sp-next')?.addEventListener('click', () => go(1));
  if (count) box.addEventListener('scroll', () => { count.textContent = `${at() + 1} / ${slides().length}`; }, {passive: true});
});

// rows of cards: arrows in their head on a wide screen; past the last card back to the first
document.querySelectorAll('[data-row]').forEach(sec => {
  const row = sec.querySelector('.rlist-row');
  if (!row) return;
  const step = () => {
    const c = row.querySelector('.pcard'), gap = parseFloat(getComputedStyle(row).columnGap) || 0;
    const w = c ? c.getBoundingClientRect().width + gap : row.clientWidth;
    return Math.max(1, Math.floor((row.clientWidth + gap) / w)) * w;
  };
  const smooth = matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
  const go = d => {
    const max = row.scrollWidth - row.clientWidth;
    let left = row.scrollLeft + d * step();
    if (d > 0 && row.scrollLeft >= max - 2) left = 0; else if (d < 0 && row.scrollLeft <= 2) left = max;
    row.scrollTo({left, behavior: smooth});
  };
  sec.querySelector('.row-prev')?.addEventListener('click', () => go(-1));
  sec.querySelector('.row-next')?.addEventListener('click', () => go(1));
  const sync = () => sec.classList.toggle('row-on', row.scrollWidth - row.clientWidth > 2);
  addEventListener('resize', sync, {passive: true});
  sync();
});

// ---------- the basket: which shop delivers everything for the least, shipping included ----------
// Kept in this browser only (localStorage ga.mandje): [{n, name, path, img, size, qty, offers: {shop id: [link, partner 1/0]}}].
// The prices come fresh from mandje.json (goedkoopsteapotheek/build.py basket_data); the links are the ones of the
// product page at the moment the product went into the basket.
const BASKET = 'ga.mandje', BASKET_MAX = 40;
const basketGet = () => { try { const v = JSON.parse(localStorage.getItem(BASKET) || '[]'); return Array.isArray(v) ? v : []; } catch (e) { return []; } };
const basketBadge = () => {
  const n = basketGet().reduce((t, x) => t + (x.qty || 1), 0);
  document.querySelectorAll('.js-basket-link').forEach(a => {
    a.hidden = !n;
    const b = a.querySelector('.js-basket-n'); if (b) b.textContent = n ? String(n) : '';
    a.setAttribute('aria-label', `Mandje, ${n} ${n === 1 ? 'product' : 'producten'}`);
  });
};
const basketSet = list => { try { localStorage.setItem(BASKET, JSON.stringify(list.slice(0, BASKET_MAX))); } catch (e) {} basketBadge(); };
basketBadge();
addEventListener('storage', e => { if (e.key === BASKET) basketBadge(); });

// the product page: "In mijn mandje"
(() => {
  const btn = document.querySelector('.js-basket-add'), data = document.getElementById('basket-item');
  if (!btn || !data) return;
  let item;
  try { item = JSON.parse(data.textContent); } catch (e) { return; }
  const label = btn.querySelector('.js-basket-l');
  const inBasket = () => basketGet().some(x => x.n === item.n);
  const show = () => { label.textContent = inBasket() ? 'In je mandje: bekijk het mandje' : 'In mijn mandje'; };
  btn.hidden = false;
  show();
  btn.addEventListener('click', () => {
    if (inBasket()) { const a = document.querySelector('.js-basket-link'); location.href = a ? a.href : '/mandje/'; return; }
    const list = basketGet().filter(x => x.n !== item.n);
    list.unshift(Object.assign({}, item, {qty: 1, t: Date.now()}));
    basketSet(list);
    show();
  });
})();

// the basket page: per shop the sum of what it has, with shipping for that one order
const bsk = document.getElementById('basket');
if (bsk){
  const itemsEl = document.getElementById('bsk-items'), shopsEl = document.getElementById('bsk-shops'), country = bsk.dataset.country;
  const round2 = v => Math.round(v * 100) / 100;
  fetch(bsk.dataset.src).then(r => r.json()).catch(() => ({shops: {}, items: {}})).then(data => {
    const render = () => {
      const list = basketGet();
      if (!list.length) {
        itemsEl.innerHTML = '<div class="empty">Je mandje is leeg. Zoek een product en tik op “In mijn mandje”.</div>';
        shopsEl.innerHTML = '';
        return;
      }
      itemsEl.innerHTML = `<h2 class="bsk-h">In je mandje</h2><ul class="bsk-list">` + list.map(x => {
        const offers = (data.items || {})[x.n] || [];
        const low = offers.length ? Math.min(...offers.map(o => o[1])) : null;
        return `<li class="bsk-it" data-n="${esc(x.n)}">${x.img ? `<img src="${esc(x.img)}" alt="" width="56" height="56" loading="lazy" referrerpolicy="no-referrer">` : '<span class="bsk-noimg" aria-hidden="true"></span>'}`
          + `<div class="bsk-it-t"><a href="${esc(x.path)}">${esc(x.name)}</a><span>${low != null ? 'vanaf ' + euro(low) + ' per stuk' : 'nu nergens op voorraad'}</span></div>`
          + `<div class="bsk-qty" role="group" aria-label="Aantal"><button type="button" class="btn btn-icon btn-sm" data-q="-1" aria-label="Eén minder">−</button><b>${x.qty || 1}</b><button type="button" class="btn btn-icon btn-sm" data-q="1" aria-label="Eén meer">+</button></div>`
          + `<button type="button" class="btn btn-ghost btn-sm" data-rm aria-label="Verwijder ${esc(x.name)}">Verwijder</button></li>`;
      }).join('') + '</ul><p class="mt"><button type="button" class="btn btn-ghost btn-sm" data-clear>Mandje leegmaken</button></p>';
      const totals = Object.entries(data.shops || {}).map(([id, s]) => {
        const [name, fee, free] = s;
        let sub = 0;
        const have = [], miss = [];
        for (const x of list) {
          const o = ((data.items || {})[x.n] || []).find(o => o[0] === id);
          if (o) { sub += o[1] * (x.qty || 1); have.push([x, o[1]]); } else miss.push(x);
        }
        sub = round2(sub);
        // the same rule as ship_cost in goedkoopsteapotheek/build.py, on the whole order
        const ship = fee != null ? (sub >= (free || 0) ? 0 : fee) : (free != null && sub >= free ? 0 : null);
        return {id, name, sub, ship, free, total: round2(sub + (ship || 0)), have, miss};
      }).filter(t => t.have.length).sort((a, b) => a.miss.length - b.miss.length || a.total - b.total);
      const full = totals.filter(t => !t.miss.length);
      const best = full.find(t => t.ship != null) || full[0];
      shopsEl.innerHTML = totals.length ? '<h2 class="bsk-h">Per winkel</h2><ol class="bsk-shops-l">' + totals.map(t => {
        const eur0 = v => Number.isInteger(v) ? '€ ' + v : euro(v);
        const shipTxt = t.ship == null ? `verzending niet bekend${t.free ? ` (gratis vanaf ${eur0(t.free)})` : ''}` : t.ship ? `+ ${euro(t.ship)} verzending${t.free ? ` (gratis vanaf ${eur0(t.free)})` : ''}` : 'gratis verzending';
        const links = t.have.map(([x, p]) => {
          const o = (x.offers || {})[t.id];
          return o ? `<li><a class="btn btn-secondary btn-sm" data-go="${esc(t.name)}|${country}" href="${esc(o[0])}" rel="${o[1] ? 'sponsored ' : ''}nofollow noopener" target="_blank"><span>${esc(x.name)} · ${euro(p)}</span>${EXT}</a>${o[1] ? '<span class="pq-src">Partnerlink: wij krijgen commissie</span>' : ''}</li>`
                   : `<li><a class="btn btn-secondary btn-sm" href="${esc(x.path)}"><span>${esc(x.name)} · ${euro(p)}</span>${ARROW}</a></li>`;
        }).join('');
        return `<li class="bsk-shop${t === best ? ' is-best' : ''}${t.miss.length ? ' is-part' : ''}"><div class="bsk-shop-h"><b>${esc(t.name)}</b>${t === best ? '<span class="tag tag-green">Goedkoopst voor alles</span>' : ''}<strong class="bsk-total">${euro(t.total)}</strong></div>`
          + `<p class="bsk-sub">${t.have.length} van ${list.length} ${list.length === 1 ? 'product' : 'producten'}: ${euro(t.sub)} ${shipTxt}</p>`
          + (t.miss.length ? `<p class="bsk-miss">Heeft niet: ${t.miss.map(x => esc(x.name)).join(', ')}</p>` : '')
          + `<details><summary>Naar ${esc(t.name)}</summary><ul class="bsk-links">${links}</ul></details></li>`;
      }).join('') + '</ol>' : '<div class="empty">Geen van onze winkels heeft deze producten nu op voorraad.</div>';
    };
    bsk.addEventListener('click', e => {
      if (e.target.closest('[data-clear]')) { basketSet([]); render(); return; }
      const li = e.target.closest('.bsk-it');
      if (!li) return;
      const list = basketGet(), i = list.findIndex(x => x.n === li.dataset.n);
      if (i < 0) return;
      const q = e.target.closest('[data-q]');
      if (q) { list[i].qty = Math.max(1, Math.min(20, (list[i].qty || 1) + Number(q.dataset.q))); basketSet(list); render(); }
      else if (e.target.closest('[data-rm]')) { list.splice(i, 1); basketSet(list); render(); }
    });
    render();
  });
}

// ---------- scanning a barcode with the camera: read on the device, only the number is used ----------
(() => {
  const dlg = document.getElementById('scan'), btns = document.querySelectorAll('.js-scan');
  const md = navigator.mediaDevices;
  if (!dlg || !btns.length || !window.isSecureContext || !md || !md.getUserMedia || !dlg.showModal) return;
  btns.forEach(b => { b.hidden = false; });
  const video = dlg.querySelector('video'), msg = dlg.querySelector('.scan-msg'), form = document.querySelector('form.sbox');
  const KEEP = 'Het beeld blijft op je toestel: we sturen niets door.';
  let stream = null, timer = null, reader = null, done = false;
  const stop = () => {
    clearInterval(timer); timer = null;
    if (reader) { try { reader.reset(); } catch (e) {} reader = null; }
    if (stream) { stream.getTracks().forEach(t => t.stop()); stream = null; }
    video.srcObject = null;
  };
  const found = async code => {
    if (done) return;
    done = true;
    stop();
    const digits = String(code).replace(/\D/g, ''), n = digits.padStart(13, '0');
    msg.textContent = `Gevonden: ${digits}. Even zoeken…`;
    let hit = null;
    try { hit = form && form.dataset.index ? (await loadIndex(form.dataset.index)).find(r => r.n === n) : null; } catch (e) {}
    location.href = hit ? hit.url : (form ? form.action : '/zoeken/') + '?q=' + encodeURIComponent(digits);
  };
  const lib = () => new Promise((ok, no) => {
    if (window.ZXing) return ok(window.ZXing);
    const s = document.createElement('script');
    s.src = dlg.dataset.lib; s.onload = () => ok(window.ZXing); s.onerror = no;
    document.head.appendChild(s);
  });
  const start = async () => {
    done = false;
    msg.textContent = 'Camera starten…';
    dlg.showModal();
    try { stream = await md.getUserMedia({video: {facingMode: {ideal: 'environment'}}, audio: false}); }
    catch (e) { msg.textContent = 'Geen toegang tot de camera. Typ het nummer onder de streepjescode in het zoekveld.'; return; }
    video.srcObject = stream;
    try { await video.play(); } catch (e) {}
    msg.textContent = KEEP;
    let native = null;
    try {
      if ('BarcodeDetector' in window) {
        const f = await window.BarcodeDetector.getSupportedFormats();
        if (f.includes('ean_13')) native = new window.BarcodeDetector({formats: ['ean_13', 'ean_8', 'upc_a', 'upc_e'].filter(x => f.includes(x))});
      }
    } catch (e) { native = null; }
    if (native) {
      timer = setInterval(async () => {
        if (!stream || video.readyState < 2) return;
        try { const c = await native.detect(video); if (c && c[0]) found(c[0].rawValue); } catch (e) {}
      }, 250);
      return;
    }
    try {
      const Z = await lib();
      const hints = new Map();
      hints.set(Z.DecodeHintType.POSSIBLE_FORMATS, [Z.BarcodeFormat.EAN_13, Z.BarcodeFormat.EAN_8, Z.BarcodeFormat.UPC_A, Z.BarcodeFormat.UPC_E]);
      reader = new Z.BrowserMultiFormatReader(hints, 250);
      reader.decodeFromStream(stream, video, res => { if (res) found(res.getText()); });
    } catch (e) { msg.textContent = 'Scannen lukt niet in deze browser. Typ het nummer onder de streepjescode in het zoekveld.'; }
  };
  btns.forEach(b => b.addEventListener('click', start));
  dlg.querySelector('.js-scan-x').addEventListener('click', () => dlg.close());
  dlg.addEventListener('close', stop);
})();

// ---------- price alerts (functions/api/alerts): the form only shows when sending works ----------
(() => {
  const API = (document.documentElement.dataset.root || '').replace(/\/+$/, '') + '/api/alerts';
  const ERR = {
    email: 'Vul een geldig e-mailadres in.',
    target: 'Vul een prijs in tussen € 1 en € 10.000.',
    limit: 'Je hebt al 25 alarmen op dit adres. Stop er eerst een paar via de link in je mails.',
    busy: 'Het is even te druk. Probeer het over een uur opnieuw.',
    unavailable: 'Prijsalarmen werken even niet. Probeer het later opnieuw.',
    mail_failed: 'We konden de bevestigingsmail niet versturen. Probeer het later opnieuw.',
    network: 'Geen verbinding. Controleer je internet en probeer het opnieuw.',
    other: 'Er ging iets mis. Probeer het later opnieuw.'
  };
  const wraps = document.querySelectorAll('.js-alerts-wrap');
  if (wraps.length) {
    fetch(API + '/ping', {headers: {accept: 'application/json'}, cache: 'no-store', credentials: 'same-origin'})
      .then(r => (r.ok ? r.json() : null)).then(j => { if (j && j.ok === true) wraps.forEach(w => { w.hidden = false; }); }).catch(() => {});
  }
  if (new URLSearchParams(location.search).get('fout') === '1') {
    document.querySelectorAll('[data-alert-fout]').forEach(el => { el.hidden = false; });
    document.querySelectorAll('[data-alert-ok]').forEach(el => { el.hidden = true; });
  }
  // '19,99', '19.99', '1.234,56', '€ 20' -> number or null
  const parseEuro = v => {
    let s = String(v || '').replace(/[^\d,.]/g, '');
    if (!s) return null;
    if (s.includes(',') && s.includes('.')) s = s.lastIndexOf(',') > s.lastIndexOf('.') ? s.replace(/\./g, '').replace(',', '.') : s.replace(/,/g, '');
    else if (s.includes(',')) { const i = s.lastIndexOf(','), tail = s.slice(i + 1); s = tail.length <= 2 ? s.slice(0, i).replace(/,/g, '') + '.' + tail : s.replace(/,/g, ''); }
    else if (/^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, '');
    const n = Number(s);
    return Number.isFinite(n) ? Math.round(n * 100) / 100 : null;
  };
  document.querySelectorAll('form.js-alert-form').forEach(form => {
    const el = form.elements, msg = form.querySelector('.js-alert-msg'), btn = form.querySelector('button[type="submit"]');
    const label = btn ? btn.innerHTML : '', box = form.querySelector('.js-alert-target');
    let done = false;
    const mode = () => (el.mode && el.mode.value) || 'any';
    const sync = () => { if (box) box.hidden = mode() !== 'target'; };
    const say = (text, ok) => { if (!msg) return; msg.textContent = text; msg.classList.toggle('err', ok === false); msg.classList.toggle('hint', ok === true); };
    const reopen = () => { if (done && btn) { done = false; btn.disabled = false; btn.innerHTML = label; } };
    form.addEventListener('change', e => { if (e.target && e.target.name === 'mode') { sync(); if (mode() === 'target' && el.target) el.target.focus(); } reopen(); });
    form.addEventListener('input', reopen);
    sync();
    form.addEventListener('submit', async e => {
      e.preventDefault();
      const d = form.dataset;
      const body = {email: el.email ? el.email.value.trim() : '', lc: d.lc, n: d.n, name: d.name, mode: mode(), target: null,
                    stock: Boolean(el.stock && el.stock.checked), website: el.website ? el.website.value : ''};
      const base = parseFloat(d.base);
      if (Number.isFinite(base) && base > 0) body.base = base;
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(body.email)) { say(ERR.email, false); if (el.email) el.email.focus(); return; }
      if (body.mode === 'target') {
        const t = parseEuro(el.target ? el.target.value : '');
        if (t === null || t < 1 || t > 10000) { say(ERR.target, false); if (el.target) el.target.focus(); return; }
        body.target = t;
      }
      if (btn) btn.disabled = true;
      form.setAttribute('aria-busy', 'true');
      say('Even geduld…');
      try {
        const r = await fetch(API, {method: 'POST', headers: {'content-type': 'application/json', accept: 'application/json'}, body: JSON.stringify(body), credentials: 'same-origin'});
        const j = await r.json().catch(() => ({}));
        if (r.ok && j.ok) {
          say('Bijna klaar: bevestig je alarm via de link in de mail die we je net stuurden.', true);
          form.reset(); sync(); done = true;
          if (btn) { btn.disabled = true; btn.textContent = 'Verstuurd: check je mailbox'; }
        } else {
          const key = j.error === 'invalid' ? j.field : j.error;
          say(Object.hasOwn(ERR, key) ? ERR[key] : ERR.other, false);
        }
      } catch (_) {
        say(ERR.network, false);
      } finally {
        if (btn && !done) btn.disabled = false;
        form.removeAttribute('aria-busy');
      }
    });
  });
})();

// click-outs: counted anonymously (shop, country, kind of page, EAN); no cookie, no identifier. See /api/clicks.
(() => {
  if (!navigator.sendBeacon) return;
  const KINDS = {home: 'home', product: 'product', deals: 'deals', brand: 'brand', category: 'category', theme: 'category', search: 'search'};
  const kind = KINDS[document.body.dataset.kind] || 'other';
  const send = e => {
    if (e.type === 'auxclick' && e.button !== 1) return;
    const a = e.target.closest && e.target.closest('a[href]');
    if (!a) return;
    let u;
    try { u = new URL(a.href, location.href); } catch (_) { return; }
    if (u.host === location.host || !/^https?:$/.test(u.protocol)) return;
    const [s, c] = (a.dataset.go || '').split('|');
    const m = location.pathname.match(/-(\d{13})\/$/), card = a.closest('article[data-n]');
    const body = {s: s || u.hostname.replace(/^www\./, ''), c: c || '', p: kind, k: a.dataset.go ? 'shop' : 'other', n: (m && m[1]) || (card && card.dataset.n) || ''};
    try { navigator.sendBeacon('/api/clicks', new Blob([JSON.stringify(body)], {type: 'text/plain'})); } catch (_) { /* never in the way */ }
  };
  document.addEventListener('click', send, true);
  document.addEventListener('auxclick', send, true);
})();
})();
