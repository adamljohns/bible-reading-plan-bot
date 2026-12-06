/* church-page-nav.js — way-finding for the 33k generated church pages
 * (org-directory-nav, 2026-12-05). Loaded on church pages only, by moop-tools.js,
 * which every church page already includes; so all pages get this without a rebuild.
 *
 * Adds, without removing anything already on the page:
 *   1. Breadcrumb: Church Directory > State > Town > Church, plus "Back to results"
 *      when the visitor came from a directory search (sessionStorage, set by churches.html).
 *   2. Key actions right under the church's name: Visit website, Directions,
 *      What this rating means (one tap, inline), Churches nearby.
 *   3. A row linking the other two directories on usmcmin.com.
 *
 * Reads only what the page already shows (address, rating badge, website button,
 * JSON-LD geo). No network calls, no trackers, no external assets.
 */
(function () {
  'use strict';
  if (window.__churchPageNav) return; window.__churchPageNav = 1;
  var hero = document.querySelector('.hero');
  var h1 = hero && hero.querySelector('h1');
  if (!h1 || !document.querySelector('.page-body')) return;   // not a church page

  var STATES = { AL: 'Alabama', AK: 'Alaska', AZ: 'Arizona', AR: 'Arkansas', CA: 'California', CO: 'Colorado', CT: 'Connecticut', DE: 'Delaware', DC: 'District of Columbia', FL: 'Florida', GA: 'Georgia', HI: 'Hawaii', ID: 'Idaho', IL: 'Illinois', IN: 'Indiana', IA: 'Iowa', KS: 'Kansas', KY: 'Kentucky', LA: 'Louisiana', ME: 'Maine', MD: 'Maryland', MA: 'Massachusetts', MI: 'Michigan', MN: 'Minnesota', MS: 'Mississippi', MO: 'Missouri', MT: 'Montana', NE: 'Nebraska', NV: 'Nevada', NH: 'New Hampshire', NJ: 'New Jersey', NM: 'New Mexico', NY: 'New York', NC: 'North Carolina', ND: 'North Dakota', OH: 'Ohio', OK: 'Oklahoma', OR: 'Oregon', PA: 'Pennsylvania', RI: 'Rhode Island', SC: 'South Carolina', SD: 'South Dakota', TN: 'Tennessee', TX: 'Texas', UT: 'Utah', VT: 'Vermont', VA: 'Virginia', WA: 'Washington', WV: 'West Virginia', WI: 'Wisconsin', WY: 'Wyoming' };
  var NAME_TO_ST = {};
  Object.keys(STATES).forEach(function (k) { NAME_TO_ST[STATES[k].toLowerCase()] = k; });
  var names = Object.keys(STATES).map(function (k) { return STATES[k]; });
  var STATE_TAIL = new RegExp('^(.+?)\\s+(' + names.join('|') + '|[A-Z]{2})\\.?(?:\\s+\\d{5}(?:-\\d{4})?)?$', 'i');

  // KEEP IN STEP with placeOf()/cleanTown()/townKey() in scripts/build-church-state-pages.js
  function placeOf(addr) {
    var a = String(addr || '').trim();
    var cm = a.match(/,?\s*(?:USA|U\.S\.A\.|United States(?: of America)?)\.?\s*(\d{5}(?:-\d{4})?)?\s*$/i);
    if (cm) a = (a.slice(0, cm.index) + (cm[1] ? ' ' + cm[1] : '')).trim();
    var m = a.match(/(?:^|,)\s*([^,]+?)\s*,\s*([A-Z]{2})\.?(?:\s+\d{5}(?:-\d{4})?)?\s*$/);
    if (m && STATES[m[2]]) return { town: m[1], st: m[2] };
    m = a.match(/(?:^|,)\s*([^,]+?)\s*,\s*([A-Za-z][A-Za-z .]+?)\.?(?:\s+\d{5}(?:-\d{4})?)?\s*$/);
    if (m && NAME_TO_ST[m[2].toLowerCase()]) return { town: m[1], st: NAME_TO_ST[m[2].toLowerCase()] };
    if (a.indexOf(',') >= 0) {
      m = a.split(',').pop().trim().match(STATE_TAIL);
      if (m) {
        var s = m[2];
        var st = s.length === 2 ? (s === s.toUpperCase() && STATES[s] ? s : null) : NAME_TO_ST[s.toLowerCase()];
        if (st) return { town: m[1], st: st };
      }
    }
    return null;
  }
  function cleanTown(t) {
    t = String(t || '').replace(/\s+/g, ' ').trim();
    if (!t || /\d/.test(t) || /\b(suite|ste|po box|p\.o\.)\b/i.test(t) || t.length > 40) return null;
    if (t.length > 3 && t === t.toUpperCase()) t = t.toLowerCase();
    return t.replace(/\b([a-z])/g, function (s, ch, i) { return (i === 0 || /[\s\-']/.test(t[i - 1])) ? ch.toUpperCase() : ch; });
  }
  function townKey(t) { return 'c-' + String(t).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }
  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }

  var addrEl = hero.querySelector('.address');
  var address = addrEl ? addrEl.textContent.replace(/\s+/g, ' ').trim() : '';
  var place = placeOf(address);
  var town = place && cleanTown(place.town);
  var st = place && place.st;
  var zipM = address.match(/\b(\d{5})(?:-\d{4})?\s*(?:,?\s*(?:USA|United States))?\s*$/);
  var geo = null;
  try {
    document.querySelectorAll('script[type="application/ld+json"]').forEach(function (s) {
      var j = JSON.parse(s.textContent);
      if (j && j.geo && isFinite(j.geo.latitude) && isFinite(j.geo.longitude)) geo = j.geo;
    });
  } catch (e) {}
  var realAddress = address && !/^(see website|unknown|verify|address not)/i.test(address) && /[a-z]/i.test(address);

  /* ---------- styles (page vars, dark + light) ---------- */
  var css = [
    '.cpn-crumbs{max-width:900px;margin:10px auto 0;padding:0 16px;font:500 0.86rem Inter,sans-serif;color:var(--gray-light,#aaa);line-height:2;display:flex;flex-wrap:wrap;align-items:center;gap:2px 6px}',
    '.cpn-crumbs a{color:var(--gold,#D4AF37);text-decoration:none;border-bottom:1px dotted currentColor;padding:4px 0}',
    '.cpn-crumbs .sep{color:var(--gray,#888)}.cpn-crumbs [aria-current]{color:var(--white,#e8e8e8)}',
    '.cpn-back{margin-right:10px;border:1px solid var(--gold,#D4AF37) !important;border-radius:16px;padding:5px 12px !important;font-weight:600}',
    '.cpn-actions{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin:16px auto 0;max-width:720px}',
    '.cpn-actions a,.cpn-actions button{font:600 0.9rem Inter,sans-serif;min-height:44px;display:inline-flex;align-items:center;gap:6px;padding:0 16px;border-radius:22px;cursor:pointer;text-decoration:none;',
    ' border:1px solid var(--gold,#D4AF37);color:var(--gold,#D4AF37);background:rgba(212,175,55,0.08)}',
    '.cpn-actions .cpn-primary{background:var(--gold,#D4AF37);color:#000 !important}',
    '.cpn-actions a:hover,.cpn-actions button:hover{background:rgba(212,175,55,0.22)}.cpn-actions .cpn-primary:hover{background:var(--gold-light,#F4D470)}',
    '.cpn-explain{max-width:720px;margin:12px auto 0;text-align:left;background:var(--bg-card,#111);border:1px solid var(--border,#333);border-radius:10px;padding:12px 16px;font-size:0.9rem;line-height:1.55;color:var(--white,#e8e8e8)}',
    '.cpn-explain[hidden]{display:none}.cpn-explain ul{list-style:none;margin:8px 0 6px;padding:0}.cpn-explain li{margin:6px 0;padding-left:20px;position:relative}',
    '.cpn-explain li i{position:absolute;left:0;top:6px;width:11px;height:11px;border-radius:50%}',
    '.cpn-explain li.on{font-weight:700}.cpn-explain a{color:var(--gold,#D4AF37)}',
    '.cpn-dirs{max-width:900px;margin:28px auto 0;padding:14px 16px;border:1px solid var(--border,#333);border-radius:10px;font:0.9rem Inter,sans-serif;color:var(--gray-light,#aaa);line-height:1.9}',
    '.cpn-dirs a{color:var(--gold,#D4AF37);display:inline-block;margin-right:14px;padding:4px 0;max-width:100%}',
    '@media print{.cpn-crumbs,.cpn-actions,.cpn-explain,.cpn-dirs{display:none !important}}'
  ].join('');
  var st0 = document.createElement('style'); st0.textContent = css; document.head.appendChild(st0);

  /* ---------- 1. breadcrumb + back to results ---------- */
  var results = '';
  try { results = sessionStorage.getItem('moop-church-results') || ''; } catch (e) {}
  if (!/^\/churches\.html\?/.test(results)) results = '';
  var crumbs = document.createElement('nav');
  crumbs.className = 'cpn-crumbs';
  crumbs.setAttribute('aria-label', 'Breadcrumb');
  var parts = [];
  if (results) parts.push('<a class="cpn-back" href="' + esc(results) + '">&larr; Back to results</a>');
  parts.push('<a href="/churches.html">Church Directory</a>');
  if (st && STATES[st]) {
    parts.push('<span class="sep" aria-hidden="true">&rsaquo;</span><a href="/churches/states/' + st.toLowerCase() + '.html">' + esc(STATES[st]) + '</a>');
    if (town) parts.push('<span class="sep" aria-hidden="true">&rsaquo;</span><a href="/churches/states/' + st.toLowerCase() + '.html#' + townKey(town) + '">' + esc(town) + '</a>');
  }
  parts.push('<span class="sep" aria-hidden="true">&rsaquo;</span><span aria-current="page">' + esc(h1.textContent.trim()) + '</span>');
  crumbs.innerHTML = parts.join(' ');
  var topNav = document.querySelector('nav.top-nav') || document.querySelector('nav');
  var toolbar = document.querySelector('.moop-toolbar');
  var anchor = toolbar || topNav;
  if (anchor) anchor.insertAdjacentElement('afterend', crumbs); else document.body.insertBefore(crumbs, document.body.firstChild);
  // The existing bottom "Back to Church Directory" buttons return to the results too.
  if (results) {
    document.querySelectorAll('.page-body a[href="/churches.html"]').forEach(function (a) {
      if (/Back to Church Directory|Return to Full Church Directory/.test(a.textContent)) { a.href = results; a.innerHTML = '&larr; Back to your results'; }
    });
  }

  /* ---------- 2. key actions under the name ---------- */
  var acts = [];
  var siteBtn = document.querySelector('.btn-row a.btn-gold');
  if (siteBtn && /^https?:/i.test(siteBtn.href)) {
    acts.push('<a class="cpn-primary" href="' + esc(siteBtn.href) + '" target="_blank" rel="noopener">Visit website</a>');
  }
  if (realAddress) {
    var dq = geo ? (geo.latitude + ',' + geo.longitude) : address;
    acts.push('<a href="https://www.google.com/maps/dir/?api=1&amp;destination=' + encodeURIComponent(dq) + '" target="_blank" rel="noopener">Directions</a>');
  }
  var badge = hero.querySelector('.threat-badge');
  var zone = badge ? ((badge.className.match(/rating-(green|yellow|red|black)/) || [])[1] || '') : '';
  if (zone) acts.push('<button type="button" id="cpn-explain-btn" aria-expanded="false" aria-controls="cpn-explain">What this rating means</button>');
  var nearQ = zipM ? zipM[1] : (town && st ? town + ', ' + st : '');
  if (nearQ) acts.push('<a href="/churches.html?near=' + encodeURIComponent(nearQ) + '&amp;r=10">Churches nearby</a>');
  if (acts.length) {
    var row = document.createElement('div');
    row.className = 'cpn-actions';
    row.innerHTML = acts.join('');
    var after = hero.querySelector('.network-row') || hero.querySelector('.address') || h1;
    after.insertAdjacentElement('afterend', row);
    if (zone) {
      // Wording from the zone hub (/churches/zones/) so the two never disagree.
      var Z = {
        green: ['#4caf50', 'Green', 'A public witness bearing the marks of the Kingdom of Light: true gospel, Scripture as final authority, holiness, repentance, and the Great Commission.'],
        yellow: ['#ffc107', 'Caution', 'Public evidence is thin, mixed, or adjacent to compromise. Examine carefully; this is not a declaration of apostasy.'],
        red: ['#f44336', 'Red', 'Very compromised — avoid as a default church home. Clear rival-kingdom markers are public.'],
        black: ['#000', 'Black', 'Avoid. Clear public evidence shows affirming homosexuality, a false gospel, or a totally apostate posture.']
      };
      var box = document.createElement('div');
      box.className = 'cpn-explain'; box.id = 'cpn-explain'; box.hidden = true;
      box.innerHTML = '<strong>This church is rated ' + Z[zone][1] + '.</strong> The colour sums up the 10-point scorecard below; the reasons are in each row and in the Assessment.' +
        '<ul>' + ['green', 'yellow', 'red', 'black'].map(function (k) {
          return '<li' + (k === zone ? ' class="on"' : '') + '><i style="background:' + Z[k][0] + ';' + (k === 'black' ? 'border:1px solid #888;' : '') + '"></i>' + Z[k][1] + ': ' + Z[k][2] + '</li>';
        }).join('') + '</ul>' +
        '<a href="/churches/zones/' + zone + '.html">More on the ' + Z[zone][1] + ' zone</a> &middot; <a href="#cpn-scorecard">Jump to the scorecard</a>';
      row.insertAdjacentElement('afterend', box);
      var btn = document.getElementById('cpn-explain-btn');
      btn.addEventListener('click', function () {
        box.hidden = !box.hidden;
        btn.setAttribute('aria-expanded', String(!box.hidden));
      });
      var sc = [].slice.call(document.querySelectorAll('.card-title')).filter(function (t) { return /Scorecard/.test(t.textContent); })[0];
      if (sc && sc.parentElement && !sc.parentElement.id) sc.parentElement.id = 'cpn-scorecard';
    }
  }

  /* ---------- 3. the other two directories ---------- */
  var body = document.querySelector('.page-body');
  if (body) {
    var dirs = document.createElement('div');
    dirs.className = 'cpn-dirs';
    dirs.innerHTML = '<strong style="color:var(--white,#e8e8e8)">More MOOP directories:</strong> ' +
      (st && STATES[st] ? '<a href="/churches/states/' + st.toLowerCase() + '.html">Churches in ' + esc(STATES[st]) + '</a>' : '<a href="/churches/states/">Churches by state</a>') +
      '<a href="https://usmcmin.com/citizen.html' + (st ? '?state=' + st : '') + '">RESOLUTE Citizen scorecard</a>' +
      '<a href="https://usmcmin.com/fxbg/commerce/">Christ-centered business directory</a>';
    var src = [].slice.call(body.querySelectorAll('.card')).filter(function (c) { return /Sources/.test((c.querySelector('.card-title') || {}).textContent || ''); })[0];
    if (src) src.insertAdjacentElement('beforebegin', dirs); else body.appendChild(dirs);
  }
})();
