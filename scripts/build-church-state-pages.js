#!/usr/bin/env node
// Browse-by-place pages for the church directory (org-directory-nav, 2026-12-05):
//
//   docs/churches/states/index.html   every US state (+ DC) with its church count
//   docs/churches/states/<st>.html    one state: an A-Z jump bar, a town index with
//                                     counts, then each town's churches (rating dot,
//                                     name, denomination) linking to the church page
//
// Read-only over docs/data/churches.json. Static HTML, no scripts, no external fonts,
// write-if-changed (no churn when nothing moved). Breadcrumb on every level:
// Church Directory > State > Town > Church (the church pages pick up the same town
// anchors through assets/js/church-page-nav.js, which uses the same placeOf() rule).
//
// Usage: node scripts/build-church-state-pages.js
// Also called (wrapped in try/catch) at the end of generate-church-pages.js with the
// in-memory data, like the state/denomination shard builders.

const fs = require('fs');
const path = require('path');

const STATES = {
  AL: 'Alabama', AK: 'Alaska', AZ: 'Arizona', AR: 'Arkansas', CA: 'California', CO: 'Colorado',
  CT: 'Connecticut', DE: 'Delaware', DC: 'District of Columbia', FL: 'Florida', GA: 'Georgia',
  HI: 'Hawaii', ID: 'Idaho', IL: 'Illinois', IN: 'Indiana', IA: 'Iowa', KS: 'Kansas',
  KY: 'Kentucky', LA: 'Louisiana', ME: 'Maine', MD: 'Maryland', MA: 'Massachusetts',
  MI: 'Michigan', MN: 'Minnesota', MS: 'Mississippi', MO: 'Missouri', MT: 'Montana',
  NE: 'Nebraska', NV: 'Nevada', NH: 'New Hampshire', NJ: 'New Jersey', NM: 'New Mexico',
  NY: 'New York', NC: 'North Carolina', ND: 'North Dakota', OH: 'Ohio', OK: 'Oklahoma',
  OR: 'Oregon', PA: 'Pennsylvania', RI: 'Rhode Island', SC: 'South Carolina',
  SD: 'South Dakota', TN: 'Tennessee', TX: 'Texas', UT: 'Utah', VT: 'Vermont', VA: 'Virginia',
  WA: 'Washington', WV: 'West Virginia', WI: 'Wisconsin', WY: 'Wyoming',
};
const NAME_TO_ST = Object.fromEntries(Object.entries(STATES).map(([k, v]) => [v.toLowerCase(), k]));

// Town + state from a one-line address. KEEP IN STEP with placeOf() in
// docs/assets/js/church-page-nav.js (the church-page breadcrumb links to #c-<town>).
const STATE_TAIL = new RegExp('^(.+?)\\s+(' + Object.values(STATES).join('|') + '|[A-Z]{2})\\.?(?:\\s+\\d{5}(?:-\\d{4})?)?$', 'i');
function placeOf(addr) {
  // "..., United States 32726" -> "... 32726"; "..., USA" -> "..."
  let a = String(addr || '').trim();
  const cm = a.match(/,?\s*(?:USA|U\.S\.A\.|United States(?: of America)?)\.?\s*(\d{5}(?:-\d{4})?)?\s*$/i);
  if (cm) a = (a.slice(0, cm.index) + (cm[1] ? ' ' + cm[1] : '')).trim();
  // "..., Town, ST 12345" / "..., Town, ST"
  let m = a.match(/(?:^|,)\s*([^,]+?)\s*,\s*([A-Z]{2})\.?(?:\s+\d{5}(?:-\d{4})?)?\s*$/);
  if (m && STATES[m[2]]) return { town: m[1], st: m[2] };
  // "..., Town, Statename 12345"
  m = a.match(/(?:^|,)\s*([^,]+?)\s*,\s*([A-Za-z][A-Za-z .]+?)\.?(?:\s+\d{5}(?:-\d{4})?)?\s*$/);
  if (m && NAME_TO_ST[m[2].toLowerCase()]) return { town: m[1], st: NAME_TO_ST[m[2].toLowerCase()] };
  // "..., Town Statename 12345" / "..., Town ST 12345" (no comma before the state)
  if (a.includes(',')) {
    m = a.split(',').pop().trim().match(STATE_TAIL);
    if (m) {
      const s = m[2];
      const st = s.length === 2 ? (s === s.toUpperCase() && STATES[s] ? s : null) : NAME_TO_ST[s.toLowerCase()];
      if (st) return { town: m[1], st };
    }
  }
  return null;
}
// A usable town name: no digits (street numbers, ZIPs), no "suite", sane length.
function cleanTown(t) {
  t = String(t || '').replace(/\s+/g, ' ').trim();
  if (!t || /\d/.test(t) || /\b(suite|ste|po box|p\.o\.)\b/i.test(t) || t.length > 40) return null;
  if (t.length > 3 && t === t.toUpperCase()) t = t.toLowerCase();   // "FRUITLAND" -> "Fruitland"
  return t.replace(/\b([a-z])/g, (s, ch, i) => (i === 0 || /[\s\-']/.test(t[i - 1])) ? ch.toUpperCase() : ch);
}
const townKey = t => 'c-' + String(t).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

const esc = s => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const RATING = { green: 'Green', yellow: 'Caution', red: 'Red', black: 'Black' };
const ratingOf = r => (RATING[r] ? r : 'yellow');

const CSS = `body{margin:0;background:#050505;color:#eee;font:16px/1.6 Inter,Arial,sans-serif}
a{color:#f4d470}a:focus-visible{outline:2px solid #f4d470;outline-offset:2px}
nav.top{text-align:center;padding:14px 10px;border-bottom:1px solid #333}nav.top a{display:inline-block;margin:4px 8px;padding:6px 2px;text-decoration:none}
.wrap{max-width:960px;margin:auto;padding:18px 16px 40px}
.crumbs{font-size:.9rem;color:#aaa;margin:4px 0 14px;line-height:1.9}.crumbs a{text-decoration:none;border-bottom:1px dotted #f4d470;padding:6px 0}.crumbs span[aria-current]{color:#eee}
h1,h2{font-family:Georgia,serif;color:#f4d470;line-height:1.25}h1{font-size:1.7rem;margin:6px 0 8px}h2{font-size:1.2rem;margin:0}
.lead{color:#bbb;margin:0 0 16px}
.find{display:flex;gap:8px;margin:0 0 18px}.find input{flex:1;min-width:0;font-size:16px;min-height:46px;padding:8px 12px;border-radius:8px;border:1px solid #444;background:#151515;color:#eee}.find button{min-height:46px;padding:0 16px;border-radius:8px;border:1px solid #d4af37;background:#d4af37;color:#000;font-weight:700;font-size:1rem;cursor:pointer}
.az{position:sticky;top:0;z-index:5;background:#050505;border-bottom:1px solid #333;padding:6px 0;margin:0 0 14px;display:flex;flex-wrap:wrap;gap:2px}
.az a{display:inline-block;min-width:34px;min-height:34px;line-height:34px;text-align:center;text-decoration:none;border-radius:6px;font-weight:600}.az a:hover{background:#222}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:6px 14px;margin:0 0 22px;padding:0;list-style:none}
.grid a{display:flex;justify-content:space-between;gap:8px;padding:9px 10px;border:1px solid #2a2a2a;border-radius:8px;background:#0e0e0e;text-decoration:none}.grid a:hover{border-color:#d4af37}.grid .n{color:#999;font-size:.85rem}
.letter{color:#d4af37;font-family:Georgia,serif;font-size:1.1rem;margin:18px 0 6px;border-bottom:1px solid #333}
section.town{scroll-margin-top:56px;border:1px solid #2a2a2a;border-left:4px solid #d4af37;border-radius:9px;background:#0b0b0b;padding:12px 14px;margin:0 0 14px}
section.town header{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:6px;margin-bottom:6px}
section.town header a{font-size:.85rem}
ul.ch{list-style:none;margin:0;padding:0}ul.ch li{border-top:1px solid #1d1d1d}ul.ch li:first-child{border-top:0}
ul.ch a{display:flex;gap:10px;align-items:baseline;padding:9px 2px;text-decoration:none;color:#eee}ul.ch a:hover .nm{color:#f4d470;text-decoration:underline}
.dot{flex:0 0 auto;width:11px;height:11px;border-radius:50%;display:inline-block;transform:translateY(1px)}
.d-green{background:#4caf50}.d-yellow{background:#ffc107}.d-red{background:#f44336}.d-black{background:#000;border:1px solid #888}
.dn{color:#999;font-size:.85rem}
.key{font-size:.85rem;color:#bbb;margin:0 0 16px;display:flex;flex-wrap:wrap;gap:6px 16px}.key a{text-decoration:none}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
footer{text-align:center;color:#888;font-size:.85rem;padding:22px 14px;border-top:1px solid #333}
@media (max-width:640px){h1{font-size:1.4rem}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.az{position:static}}`;

const NAV = `<nav class="top" aria-label="Site"><a href="/">Home</a><a href="/churches.html">Church Directory</a><a href="/churches/states/">Browse by state</a><a href="/churches/zones/">What the ratings mean</a><a href="https://usmcmin.com/citizen.html">Citizen Scorecard</a><a href="https://usmcmin.com/fxbg/commerce/">Business Directory</a></nav>`;
const KEY = `<p class="key"><span><i class="dot d-green"></i> <a href="/churches/zones/green.html">Green</a></span><span><i class="dot d-yellow"></i> <a href="/churches/zones/yellow.html">Caution</a></span><span><i class="dot d-red"></i> <a href="/churches/zones/red.html">Red</a></span><span><i class="dot d-black"></i> <a href="/churches/zones/black.html">Black</a></span><span><a href="/churches/zones/">What the colours mean &rarr;</a></span></p>`;
const FOOT = `<footer>U.S.M.C. Ministries &middot; MOOP Church Directory &middot; <a href="/connect.html">Send a correction</a></footer>`;

function page({ title, desc, canonical, body }) {
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(title)}</title><meta name="description" content="${esc(desc)}">
<link rel="canonical" href="${canonical}"><link rel="icon" type="image/svg+xml" href="/assets/icons/favicon.svg">
<style>${CSS}</style></head><body>
${NAV}
<main class="wrap">
${body}
</main>
${FOOT}
</body></html>
`;
}

function writeIfChanged(p, s) {
  try { if (fs.readFileSync(p, 'utf8') === s) return false; } catch (_) { /* new */ }
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, s);
  return true;
}

function buildStatePages(data, outRoot) {
  outRoot = outRoot || path.join(__dirname, '../docs/churches/states');
  const byState = {};
  for (const c of data.churches || []) {
    if (!c || !c.id || !c.name) continue;
    const st = String(c.state || '').trim().toUpperCase();
    if (!STATES[st]) continue;
    const p = placeOf(c.address);
    const town = cleanTown(p && p.st === st ? p.town : c.city) || 'Town not listed';
    ((byState[st] = byState[st] || {})[town] = byState[st][town] || []).push(c);
  }
  let written = 0;
  const sts = Object.keys(STATES).filter(st => byState[st]).sort((a, b) => STATES[a].localeCompare(STATES[b]));
  for (const st of sts) {
    const name = STATES[st];
    const towns = Object.keys(byState[st]).sort((a, b) => (a === 'Town not listed') - (b === 'Town not listed') || a.localeCompare(b));
    const total = towns.reduce((n, t) => n + byState[st][t].length, 0);
    const letters = [...new Set(towns.filter(t => t !== 'Town not listed').map(t => t[0].toUpperCase()))];
    const az = `<div class="az" aria-label="Jump to towns starting with">${letters.map(L => `<a href="#L-${L}">${L}</a>`).join('')}<a href="#towns" title="Back to the town list">&uarr;</a></div>`;
    let idx = '', lastL = '';
    for (const t of towns) {
      const L = t === 'Town not listed' ? '#' : t[0].toUpperCase();
      if (L !== lastL) { if (lastL) idx += '</ul>'; idx += `<div class="letter" id="L-${L === '#' ? 'other' : L}">${L === '#' ? 'Other' : L}</div><ul class="grid">`; lastL = L; }
      idx += `<li><a href="#${townKey(t)}"><span>${esc(t)}</span><span class="n">${byState[st][t].length}</span></a></li>`;
    }
    if (lastL) idx += '</ul>';
    const sections = towns.map(t => {
      const list = byState[st][t].slice().sort((a, b) => a.name.localeCompare(b.name));
      const near = t === 'Town not listed' ? '' : `<a href="/churches.html?near=${encodeURIComponent(t + ', ' + st)}&amp;r=10">Churches within 10 mi &rarr;</a>`;
      return `<section class="town" id="${townKey(t)}"><header><h2>${esc(t)} <span class="dn">(${list.length})</span></h2>${near}</header><ul class="ch">${list.map(c => {
        const r = ratingOf(c.overall_rating);
        const dn = c.denomination || c.denomination_family || '';
        return `<li><a href="/churches/${esc(c.id)}.html"><i class="dot d-${r}"></i><span class="sr">${RATING[r]}: </span><span><span class="nm">${esc(c.name)}</span>${dn ? ` <span class="dn">&middot; ${esc(dn)}</span>` : ''}</span></a></li>`;
      }).join('')}</ul></section>`;
    }).join('\n');
    const body = `<p class="crumbs"><a href="/churches.html">Church Directory</a> &rsaquo; <a href="/churches/states/">States</a> &rsaquo; <span aria-current="page">${esc(name)}</span></p>
<h1>Churches in ${esc(name)}</h1>
<p class="lead">${total.toLocaleString('en-US')} churches in ${towns.length.toLocaleString('en-US')} towns. Pick a town, or search the whole directory.</p>
<form class="find" action="/churches.html" method="get" role="search"><input type="search" name="q" placeholder="Church name or town in ${esc(name)}" aria-label="Search churches in ${esc(name)}" enterkeyhint="search"><input type="hidden" name="region" value="${st === 'MD' ? 'maryland' : st.toLowerCase()}"><button type="submit">Search</button></form>
${KEY}
${az}
<h2 id="towns" style="margin:4px 0 4px">Towns</h2>
${idx}
${sections}`;
    const html = page({
      title: `Churches in ${name} — MOOP Church Directory | U.S.M.C. Ministries`,
      desc: `${total} churches in ${name}, listed by town, each with its MOOP theological due-diligence rating.`,
      canonical: `https://usmcmin.org/churches/states/${st.toLowerCase()}.html`,
      body,
    });
    if (writeIfChanged(path.join(outRoot, st.toLowerCase() + '.html'), html)) written++;
  }
  const grand = sts.reduce((n, st) => n + Object.values(byState[st]).reduce((m, l) => m + l.length, 0), 0);
  const indexBody = `<p class="crumbs"><a href="/churches.html">Church Directory</a> &rsaquo; <span aria-current="page">States</span></p>
<h1>Browse churches by state</h1>
<p class="lead">${grand.toLocaleString('en-US')} U.S. churches. Pick a state to see its towns, or <a href="/churches.html">search by name, town or ZIP</a>.</p>
<ul class="grid">${sts.map(st => `<li><a href="/churches/states/${st.toLowerCase()}.html"><span>${esc(STATES[st])}</span><span class="n">${Object.values(byState[st]).reduce((m, l) => m + l.length, 0).toLocaleString('en-US')}</span></a></li>`).join('')}</ul>`;
  const indexHtml = page({
    title: 'Browse churches by state — MOOP Church Directory | U.S.M.C. Ministries',
    desc: 'Every U.S. state in the MOOP Church Directory, with church counts; each state lists its towns and churches.',
    canonical: 'https://usmcmin.org/churches/states/',
    body: indexBody,
  });
  if (writeIfChanged(path.join(outRoot, 'index.html'), indexHtml)) written++;
  return { states: sts.length, written };
}

module.exports = { buildStatePages, placeOf, townKey };

if (require.main === module) {
  const data = JSON.parse(fs.readFileSync(path.join(__dirname, '../docs/data/churches.json'), 'utf8'));
  const r = buildStatePages(data);
  console.log(`✅ state browse pages: ${r.states} states, ${r.written} file(s) written`);
}
