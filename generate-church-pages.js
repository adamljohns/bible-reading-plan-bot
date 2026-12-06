#!/usr/bin/env node
const fs = require('fs');
const path = require('path');

// Tiny .env loader — picks up GOOGLE_STREETVIEW_API_KEY (and any other env vars
// you want to set on a single project). Looks for a .env file alongside this
// script; ignores blank lines and lines starting with '#'. No dotenv dependency.
(function loadDotEnv() {
  const envPath = path.join(__dirname, '.env');
  if (!fs.existsSync(envPath)) return;
  for (const line of fs.readFileSync(envPath, 'utf8').split(/\r?\n/)) {
    const t = line.trim();
    if (!t || t.startsWith('#')) continue;
    const eq = t.indexOf('=');
    if (eq < 1) continue;
    const k = t.slice(0, eq).trim();
    let v = t.slice(eq + 1).trim();
    if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) {
      v = v.slice(1, -1);
    }
    if (!(k in process.env)) process.env[k] = v;
  }
})();

const data = JSON.parse(fs.readFileSync(path.join(__dirname, 'docs/data/churches.json'), 'utf8'));
// Denomination context links (scripts/build-denomination-pages.js). Context only:
// the church's own evidence sets its grade; this just links the denomination page.
let denomLinks = {}, denomPages = {};
try {
  denomLinks = JSON.parse(fs.readFileSync(path.join(__dirname, 'docs/data/denominations/church-links.json'), 'utf8')).links || {};
  for (const d of JSON.parse(fs.readFileSync(path.join(__dirname, 'docs/data/denominations/index.json'), 'utf8')).denominations || []) denomPages[d.id] = d;
} catch (_) { /* no denomination directory yet */ }
function denominationContextHtml(church) {
  const d = denomPages[denomLinks[church.id]];
  if (!d) return '';
  return `<span style="display:block;margin-top:4px;font-size:0.78rem;"><a href="${d.page}" style="color:var(--gold);">${escapeHtml(d.short_name)} denomination context</a> <span style="color:var(--gray);">(context only; this church's own evidence sets its rating)</span></span>`;
}
// The denomination label itself links to its graded page when one exists
// (same church-links.json decision); generic labels stay plain text.
function denominationValueHtml(church) {
  const label = escapeHtml(church.denomination || 'Unknown');
  const d = denomPages[denomLinks[church.id]];
  return d ? `<a class="denom-link" href="${d.page}" style="color:var(--gold);">${label}</a>` : label;
}
const outDir = path.join(__dirname, 'docs/churches');

// Church-logo sidecar (scripts/harvest-church-logos.js — 2026-07-11): logos harvested
// from each church's OWN website, kept out of churches.json so the harvester never
// races the enrichment autopilot. Merged at render time into the existing image slots:
//   kind 'og'            → image_url  (hero strip + og:image — usually a photo)
//   kind touch/icon/img  → image_thumb (the mark/avatar next to the church name)
// Real image_url/image_thumb values already on the record always win.
(() => {
  let logos = {};
  try { logos = JSON.parse(fs.readFileSync(path.join(__dirname, 'docs/data/church-logos.json'), 'utf8')).logos || {}; } catch (_) { return; }
  let merged = 0;
  for (const c of data.churches) {
    const lg = logos[c.slug || c.id];
    if (!lg || typeof lg.url !== 'string' || !/^https?:\/\//.test(lg.url)) continue;
    if (lg.kind === 'og') { if (!c.image_url) { c.image_url = lg.url; merged++; } }
    else if (!c.image_thumb) { c.image_thumb = lg.url; merged++; }
  }
  if (merged) console.log(`🖼  church-logos sidecar: ${merged} harvested logos merged into render slots`);
})();

// Site-wide build date — self-maintaining, reflects when pages were last regenerated.
// Use the local calendar (America/New_York), not UTC: after ~8pm EDT, toISOString()
// rolls to the next day and the footer would read a day ahead of the real date.
const BUILD_DATE = new Date().toLocaleDateString('en-CA', { timeZone: 'America/New_York' });

// Per-church "last reviewed" date. Prefer the most recent date we actually touched
// the record: an explicit last_reviewed, then a pastor_transition update, then the
// latest YYYY-MM-DD stamp inside enrichment_notes. Fall back to the site-wide date
// only for never-individually-touched records, so a page never claims a review that
// did not happen.
function lastReviewed(church) {
  const dates = [];
  if (church.last_reviewed) dates.push(church.last_reviewed);
  if (church.pastor_transition && church.pastor_transition.updated) dates.push(church.pastor_transition.updated);
  const notes = Array.isArray(church.enrichment_notes) ? church.enrichment_notes.join(' ') : (church.enrichment_notes || '');
  const stamps = String(notes).match(/\d{4}-\d{2}-\d{2}/g);
  if (stamps) dates.push(...stamps);
  const valid = dates.filter(d => /^\d{4}-\d{2}-\d{2}$/.test(d)).sort();
  return valid.length ? valid[valid.length - 1] : data.meta.updated;
}

function colorClass(score) {
  if (score === 'green') return 'score-green';
  if (score === 'red') return 'score-red';
  if (score === 'black') return 'score-black';
  return 'score-yellow';
}

// Inline icon helper
function ico(name, size=16) {
  return `<img class="site-icon" src="/assets/icons/${name}" alt="" width="${size}" height="${size}" style="vertical-align:middle;">`;
}

// Network-logo lookup for the per-church 'Network Affiliations' chip row in
// the hero. Keep this aligned with NETWORK_META in scripts/build-directory-networks.js;
// the chip label here is the short brand name shown next to the logo.
const NETWORK_BRANDING = {
  'founders':           { short: 'Founders', logo: '/assets/icons/networks/founders.png' },
  '9marks':             { short: '9Marks',   logo: '/assets/icons/networks/9marks.png' },
  'tgc-cn':             { short: 'TGC',      logo: '/assets/icons/networks/tgc-cn.png' },
  'acts29':             { short: 'Acts 29',  logo: '/assets/icons/networks/acts29.png' },
  'sgc':                { short: 'SGC',      logo: '/assets/icons/networks/sgc.png' },
  'pillar-network':     { short: 'Pillar',   logo: '/assets/icons/networks/pillar-network.png' },
  'trinity-foundation': { short: 'Trinity',  logo: '/assets/icons/networks/trinity-foundation.png' },
  'sbc':                { short: 'SBC',      logo: '/assets/icons/networks/sbc.png' },
};

function colorLabel(score) {
  if (score === 'green') return `${ico('shield-chain-salvation-48.png')} Strong`;
  if (score === 'red') return `${ico('shield-warning-48.png')} WARNING!`;
  if (score === 'black') return `${ico('shield-warning-48.png')} Disqualifier`;
  return `${ico('shield-chain-faith-48.png')} Caution`;
}

function ratingBadgeClass(r) {
  if (r === 'green') return 'rating-green';
  if (r === 'red') return 'rating-red';
  if (r === 'black') return 'rating-black';
  return 'rating-yellow';
}

function ratingIcon(r) {
  if (r === 'green') return ico('shield-chain-salvation-48.png', 18);
  if (r === 'red') return ico('shield-warning-48.png', 18);
  if (r === 'black') return ico('shield-warning-48.png', 18);
  return ico('shield-chain-faith-48.png', 18);
}

// P1-P3 presentation compatibility. Keep the V7 data keys intact until the
// separately approved P4 migration; only the public label, description, and
// teaching-page route change here.
const SCORE_PRESENTATION = {
  christology: { slug: 'christology' },
  scripture: { slug: 'scripture' },
  mens_discipleship: { slug: 'mens-discipleship' },
  soteriology: { slug: 'soteriology' },
  gender: { slug: 'gender-biblical-design' },
  leadership: { slug: 'leadership-structure' },
  preaching: { slug: 'preaching-style' },
  mission: { slug: 'mission-clarity' },
  cultural: { label: 'Kingdom Alignment', slug: 'kingdom-alignment', description: "Christ's kingdom on earth as in heaven — Kingdom of Light or Kingdom of Darkness?" },
  denominational: { label: 'Accountability Structure', slug: 'accountability-structure' },
};

function escapeHtml(str) {
  if (str == null) return '';
  if (Array.isArray(str)) str = str.join('; ');   // enrichment_notes is an array
  str = String(str);
  if (!str) return '';
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

// Hero chip — short zone label only. Staff/roster provenance stays in Enrichment Notes.
function heroChipLabel(church) {
  let raw = String(church.overall_label || church.overall_rating || 'YELLOW');
  raw = raw.replace(/\bcomplementarian\b/gi, 'biblical manhood / Christlike headship');
  const dump = /Newly added|NOT yet reviewed|high-confidence-verified|assessment pending/i.test(raw) && raw.length > 72;
  if (dump) {
    const zone = String(church.overall_rating || 'yellow').toUpperCase();
    return zone + ' — assessment pending';
  }
  return raw;
}

// Iraq threat zone badge — prominently display overall rating
function threatBadge(church) {
  const cls = ratingBadgeClass(church.overall_rating);
  const icon = ratingIcon(church.overall_rating);
  const label = escapeHtml(heroChipLabel(church));
  const zone = ['green', 'yellow', 'red', 'black'].includes(church.overall_rating) ? church.overall_rating : 'yellow';
  return `<a href="/churches/zones/${zone}.html" class="threat-badge ${cls}" aria-label="Read about the ${zone} church zone">
    <span class="threat-icon">${icon}</span>
    <span class="threat-label">${label}</span>
  </a>`;
}

// Verification badge — shows how this church was verified.
// MOOP-Verified churches link to /moop-attended.html (the personal-attendance index).
function verificationBadge(church) {
  const e = church.engagement || {};
  if (e.attended_personally || e.attended_services || e.know_members_personally || e.visited_facility) {
    return `<a href="/moop-attended.html" class="verification-badge moop-verified" title="Personally verified by MOOP — see all MOOP-attended churches" style="text-decoration:none;">
      <img src="/assets/icons/shield-chain-faith-48.png" alt="" width="14" height="14" style="vertical-align:middle;filter:brightness(1.5);"> MOOP Verified
    </a>`;
  }
  if (e.researched_website || e.viewed_online_services || (church.website && String(church.website).startsWith('http'))) {
    return `<div class="verification-badge web-verified" title="Verified via website and public data">
      <img src="/assets/icons/shield-checklist-48.png" alt="" width="14" height="14" style="vertical-align:middle;filter:brightness(1.3);"> Web Verified
    </div>`;
  }
  return `<div class="verification-badge unverified" title="Not yet verified — data is preliminary">
      <img src="/assets/icons/shield-chain-faith-48.png" alt="" width="14" height="14" style="vertical-align:middle;opacity:0.5;"> Unverified
  </div>`;
}

// Engagement detail section — explains exactly how verification was done
function engagementSection(church) {
  const e = church.engagement || {};
  const checks = [
    { key: 'visited_facility', label: 'Visited the facility in person', icon: ico('shield-church-48.png', 14) },
    { key: 'attended_services', label: 'Attended a worship service', icon: ico('shield-cross-48.png', 14) },
    { key: 'viewed_online_services', label: 'Watched online sermons/services', icon: ico('shield-globe-48.png', 14) },
    { key: 'researched_website', label: 'Researched church website', icon: ico('shield-checklist-48.png', 14) },
    { key: 'know_members_personally', label: 'Personally knows church members', icon: ico('shield-handshake-48.png', 14) },
    { key: 'interacted_with_leadership', label: 'Interacted with church leadership', icon: ico('shield-about-person-48.png', 14) },
  ];

  const hasAny = checks.some(c => e[c.key]);
  if (!hasAny) return '';

  // Only show rows that are checked (true) — no greyed-out items
  const rows = checks.filter(c => e[c.key]).map(c => {
    return `<div class="engage-row" style="display:flex;align-items:center;gap:8px;padding:6px 0;">
      <span style="color:var(--green);font-weight:700;font-size:0.9rem;">&#10003;</span>
      <span style="color:var(--white);font-size:0.85rem;">${escapeHtml(c.label)}</span>
    </div>`;
  }).join('');

  return `<div class="card" style="margin-top:28px;">
    <div class="card-title"><img class="site-icon" src="/assets/icons/shield-chain-faith-48.png" alt="" width="20" height="20"> MOOP Engagement Tracker</div>
    <p style="color:var(--gray);font-size:0.82rem;margin-bottom:12px;">How this church was personally verified by the MOOP directory team:</p>
    ${rows}
  </div>`;
}

// Signatures & Affiliations — render structured signatories field
const STATEMENT_META = {
  warhurst_protest_2020: { label: 'Warhurst Protest (2020)', short: 'Warhurst', direction: 'red', source: 'warhornmedia.com', tooltip: 'PCA Hall of Infamy — pastors who protested discipline of a Revoice-friendly pastor. Soft-progressive marker.' },
  amr_2026: { label: 'Alliance for Mission & Renewal', short: 'AMR', direction: 'red', source: 'a4mr.org', tooltip: 'Soft-progressive PCA advocacy group in the Keller / Redeemer-network mold.' },
  letter_of_lament_2025: { label: 'PCA Letter of Lament (2025)', short: 'LoL', direction: 'red', source: 'pcaprayerandlament.com', tooltip: 'Dec 2025 open letter spearheaded by Irwyn Ince and Duke Kwon — left-leaning PCA signal.' },
  revoice_2018_2026: { label: 'Revoice', short: 'Revoice', direction: 'red', source: 'revoice.us', tooltip: 'Side B / "gay Christian" celibate-LGBTQ-affirming-rhetoric movement. Sexual-ethics drift signal.' },
  cbe_egalitarian_2026: { label: 'Christians for Biblical Equality', short: 'CBE', direction: 'red', source: 'cbeinternational.org', tooltip: 'Leading evangelical egalitarian advocacy organization. Egalitarian / female-pastor signal.' },
  dallas_statement_2018: { label: 'Dallas Statement (Social Justice & Gospel)', short: 'Dallas', direction: 'green', source: 'statementonsocialjustice.com', tooltip: '2018 statement against CRT, woke evangelicalism, and feminized social justice. Conservative-Reformed marker.' },
  nashville_statement_2017: { label: 'Nashville Statement', short: 'Nashville', direction: 'green', source: 'cbmw.org', tooltip: '2017 CBMW statement on biblical anthropology, marriage, and sexual ethics. Orthodox-evangelical marker.' },
};

function signaturesSection(church) {
  const sigs = church.signatories || {};
  const items = [];
  for (const [key, names] of Object.entries(sigs)) {
    if (!Array.isArray(names) || names.length === 0) continue;
    const meta = STATEMENT_META[key];
    if (!meta) continue;
    const color = meta.direction === 'green' ? 'var(--green)' : 'var(--red)';
    const bgColor = meta.direction === 'green' ? 'rgba(76,175,80,0.08)' : 'rgba(244,67,54,0.08)';
    const dirIcon = meta.direction === 'green' ? 'shield-chain-salvation-48.png' : 'shield-warning-48.png';
    const namesList = names.map(n => `<strong style="color:var(--gold-light);">${escapeHtml(n)}</strong>`).join(', ');
    items.push(`<div style="display:flex;align-items:flex-start;gap:10px;padding:10px 12px;background:${bgColor};border-left:3px solid ${color};border-radius:6px;margin-bottom:8px;">
      <img src="/assets/icons/${dirIcon}" alt="" width="18" height="18" style="vertical-align:middle;flex-shrink:0;margin-top:2px;">
      <div style="flex:1;min-width:0;">
        <div style="font-size:0.82rem;font-weight:700;color:${color};margin-bottom:2px;">${escapeHtml(meta.label)}</div>
        <div style="color:var(--white);font-size:0.85rem;line-height:1.5;">${namesList}</div>
        <div style="color:var(--gray);font-size:0.72rem;margin-top:4px;" title="${escapeHtml(meta.tooltip)}">Source: ${escapeHtml(meta.source)} <span style="opacity:0.7;">— hover for details</span></div>
      </div>
    </div>`);
  }
  if (items.length === 0) return '';
  const agg = church.signatures_aggregate || 'none';
  const aggLabel = agg === 'green' ? 'Orthodox-aligned signatures' : agg === 'red' ? 'Soft-progressive signatures' : agg === 'mixed' ? 'Mixed signatures (review)' : '';
  const aggColor = agg === 'green' ? 'var(--green)' : agg === 'red' ? 'var(--red)' : 'var(--yellow)';
  return `<div class="card" style="margin-top:28px;">
    <div class="card-title"><img class="site-icon" src="/assets/icons/shield-chain-faith-48.png" alt="" width="20" height="20"> Pastor Signatures &amp; Affiliations
      ${aggLabel ? `<span style="margin-left:auto;color:${aggColor};font-size:0.8rem;font-weight:600;">[${escapeHtml(aggLabel)}]</span>` : ''}
    </div>
    <p style="color:var(--gray);font-size:0.82rem;margin-bottom:12px;">Public statement signatures and organizational affiliations of this church's named pastors. "People is policy" — these are evidence-weighted signals about doctrinal trajectory, not the sole determinant of any rating.</p>
    ${items.join('')}
  </div>`;
}

// A link the full review CLEARED (dead or wrong site) must not reappear as a "Live
// source". apply-full-review-patch.js used to push the clear's evidence URL - the dead
// site itself - into enrichment_sources (guarded there since 2026-12-05). The note
// "cleared <field> (was <url>)" keeps the old URL as text, so dropping it from the
// source list loses nothing. A URL that is again the church's current website stays.
const normUrl = u => String(u || '').trim().replace(/^https?:\/\/(www\.)?/i, '').replace(/\/+$/, '').toLowerCase();
function clearedUrls(church) {
  const notes = Array.isArray(church.enrichment_notes) ? church.enrichment_notes.join(' ') : String(church.enrichment_notes || '');
  const out = new Set();
  for (const m of notes.matchAll(/cleared [a-z_.]+ \(was (https?:\/\/[^\s)]+)\)/gi)) out.add(normUrl(m[1]));
  const live = [church.website, church.facebook, church.instagram, church.youtube, church.twitter].filter(Boolean).map(normUrl);
  for (const l of live) out.delete(l);
  return out;
}

function sourcesSection(church) {
  const cleared = clearedUrls(church);
  const sources = (church.enrichment_sources || []).filter(s => typeof s === 'string' && s.trim() && !(cleared.size && cleared.has(normUrl(s))));
  const liveSources = (church.enrichment_sources_live || []).filter(s => typeof s === 'string' && s.trim());
  const enrichmentNotes = church.enrichment_notes;

  if (sources.length === 0 && !enrichmentNotes) return '';

  const hostnamePretty = (url) => {
    try {
      const u = new URL(url);
      let d = u.hostname.replace(/^www\./, '') + (u.pathname.length > 1 ? u.pathname : '');
      if (d.length > 60) d = d.slice(0, 57) + '…';
      return d;
    } catch (e) { return url; }
  };

  // Extract the original URL from a Wayback Machine archive URL.
  // Wayback format: https://web.archive.org/web/<timestamp>/<original-url>
  // The timestamp is 14 digits (YYYYMMDDHHMMSS), sometimes with id_/cs_/if_ suffix.
  const extractOriginalFromWayback = (url) => {
    if (!url || typeof url !== 'string') return null;
    // Match the standard form first
    const m = url.match(/\/web\/\d{14}[a-z_]{0,4}\/(https?:\/\/.+)$/i);
    if (m) return m[1];
    // Looser fallback: anything after /web/<timestamp>/
    const m2 = url.match(/\/web\/\d{4,14}[a-z_]{0,4}\/(.+)$/i);
    if (m2) {
      const tail = m2[1];
      // If it already has a protocol, return as-is; otherwise prefix https://
      return tail.startsWith('http') ? tail : 'https://' + tail;
    }
    return null;
  };

  // Build a lookup: for each live URL, find any wayback URL that snapshots it.
  // This lets us pair archived snapshots with their originals regardless of
  // array order or length mismatch between enrichment_sources and enrichment_sources_live.
  const archivedOf = new Map(); // live URL -> wayback URL
  for (const src of sources) {
    if (typeof src !== 'string' || !src.includes('web.archive.org/')) continue;
    const orig = extractOriginalFromWayback(src);
    if (orig) archivedOf.set(orig, src);
  }

  // Detect already-archived URLs vs. live ones
  const sourceItems = sources.map((rawSource, idx) => {
    const raw = rawSource.trim();
    const isHttp = /^https?:\/\//i.test(raw);
    const isBareDomain = /^[a-z0-9.-]+\.[a-z]{2,}(?:[\/?#]|$)/i.test(raw);
    const href = isHttp ? raw : (isBareDomain ? `https://${raw}` : null);
    const isWayback = href ? href.includes('web.archive.org/') : false;
    const label = isWayback ? 'Archived snapshot' : (href ? 'Live source' : 'Source note');
    const labelColor = isWayback ? 'var(--green)' : 'var(--gray-light)';
    // For wayback URLs, the original URL is encoded INSIDE the wayback URL itself.
    // Parse it out — this is far more reliable than the legacy index-pairing
    // with enrichment_sources_live (which had length-mismatch and pairing bugs
    // affecting 102 + 57 records as of the 2026-05-18 audit).
    let liveUrl = null;
    if (isWayback) {
      liveUrl = extractOriginalFromWayback(href);
      // Fall back to old index-based pairing only if extraction failed
      if (!liveUrl && liveSources[idx] && !liveSources[idx].includes('web.archive.org')) {
        liveUrl = liveSources[idx];
      }
    }
    const liveHint = liveUrl ? `<div style="color:var(--gray);font-size:0.72rem;margin-top:2px;padding-left:8px;">↳ Snapshot of <a href="${escapeHtml(liveUrl)}" target="_blank" rel="noopener nofollow" style="color:var(--gray-light);text-decoration:underline;">${escapeHtml(hostnamePretty(liveUrl))}</a> (live link)</div>` : '';
    const noteText = raw.toLowerCase() === 'live' ? 'Live review record' : raw;
    const sourceValue = href
      ? `<a href="${escapeHtml(href)}" target="_blank" rel="noopener nofollow" style="color:var(--gold-light);font-size:0.85rem;word-break:break-all;">${escapeHtml(hostnamePretty(href))}</a>`
      : `<span style="color:var(--gray-light);font-size:0.85rem;">${escapeHtml(noteText)}</span>`;
    return `<li style="margin-bottom:10px;padding-left:4px;">
      <span style="color:${labelColor};font-size:0.72rem;font-weight:600;letter-spacing:0.5px;text-transform:uppercase;margin-right:6px;">[${idx + 1}] ${label}</span>
      ${sourceValue}
      ${liveHint}
    </li>`;
  }).join('');

  const notesBlock = enrichmentNotes ? `
    <div style="margin-bottom:14px;padding:12px;background:rgba(255,193,7,0.04);border-left:2px solid var(--yellow);border-radius:4px;">
      <div style="color:var(--yellow);font-size:0.72rem;font-weight:700;letter-spacing:1px;text-transform:uppercase;margin-bottom:6px;">Enrichment Notes</div>
      <p style="color:var(--gray-light);font-size:0.85rem;line-height:1.55;">${escapeHtml(enrichmentNotes)}</p>
    </div>` : '';

  // Fallback for the "no URL sources" case: if we at least have a location, render a
  // Google Maps deep link so the user can verify the address and step into Street View
  // for a public visual of the property.
  const locUrl = (typeof church.latitude === 'number' && typeof church.longitude === 'number')
    ? `https://www.google.com/maps/search/?api=1&query=${church.latitude},${church.longitude}`
    : (church.address ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(church.address)}` : null);
  const sourcesFallback = locUrl
    ? `<p style="color:var(--gray);font-size:0.82rem;font-style:italic;margin-bottom:8px;">No URL sources recorded yet for this church. The rating draws on denominational defaults and directory-level metadata; we are progressively adding per-church URL evidence as the directory matures.</p>
    <p style="font-size:0.85rem;margin:0;"><a href="${locUrl}" target="_blank" rel="noopener" style="color:var(--gold);text-decoration:none;border-bottom:1px dashed var(--gold);">View this address on Google Maps</a> for a public-record visual of the property.</p>`
    : '<p style="color:var(--gray);font-size:0.82rem;font-style:italic;">No URL sources recorded for this church. Rating based on denominational defaults and/or directory-level metadata.</p>';
  const sourcesBlock = sources.length > 0 ? `
    <p style="color:var(--gray);font-size:0.82rem;margin-bottom:12px;">These are the sources consulted to arrive at this church's scoring. Score-note claims are synthesized from homepage content, denominational directories, and public statements of faith at the time of review. Church websites change frequently; we're progressively adding Internet Archive snapshots to prevent link rot.</p>
    <ol style="list-style:none;padding-left:0;margin:0;">
      ${sourceItems}
    </ol>` : sourcesFallback;

  return `<div class="card" style="margin-top:28px;">
    <div class="card-title"><img class="site-icon" src="/assets/icons/shield-checklist-48.png" alt="" width="20" height="20"> Sources &amp; Evidence</div>
    ${notesBlock}
    ${sourcesBlock}
    <p style="margin-top:14px;padding-top:12px;border-top:1px solid var(--border);color:var(--gray);font-size:0.74rem;line-height:1.5;">
      <strong style="color:var(--gray-light);">Transparency note:</strong> MOOP ratings are researcher judgments about publicly available theological and ecclesial evidence. They are not infallible. If a church's public posture has changed since our review, or if we've mis-read evidence, <a href="/connect.html" style="color:var(--gold);text-decoration:underline;">tell us</a> &mdash; we publish corrections.
    </p>
  </div>`;
}

function mapSrc(address) {
  return `https://maps.google.com/maps?q=${encodeURIComponent(address)}&output=embed`;
}

const NAV = `<nav class="top-nav">
    <a href="/churches.html">← Church Directory</a>
    <a href="/moop-attended.html">MOOP-Attended</a>
    <a href="/index.html">Home</a>
    <a href="/bible.html">Bible Translation Engine</a>
    <a href="/usmc-ministries.html">U.S.M.C. Ministries</a>
    <a href="/about.html">About</a>
    <a href="/connect.html">Connect</a>
</nav>`;

const CSS = `
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  :root {
    --bg: #000000;
    --bg-card: #111111;
    --gold: #D4AF37;
    --gold-light: #F4D470;
    --white: #e8e8e8;
    --gray: #888888;
    --gray-light: #aaaaaa;
    --border: #333333;
    --green: #4CAF50;
    --yellow: #FFC107;
    --red: #f44336;
    --green-bg: rgba(76,175,80,0.12);
    --yellow-bg: rgba(255,193,7,0.12);
    --red-bg: rgba(244,67,54,0.12);
    --black-bg: rgba(26,26,26,0.95);
  }
  body {
    font-family: 'Inter', sans-serif;
    background: var(--bg);
    color: var(--white);
    line-height: 1.7;
    min-height: 100vh;
  }
  h1, h2, h3, h4 { font-family: 'Playfair Display', serif; }

  /* Nav */
  .top-nav {
    display: flex; flex-wrap: wrap; gap: 6px;
    justify-content: center; padding: 14px 20px;
    border-bottom: 1px solid var(--border);
    background: rgba(0,0,0,0.95);
    position: sticky; top: 0; z-index: 100;
  }
  .top-nav a {
    color: var(--gray); text-decoration: none; font-size: 0.85rem;
    font-weight: 500; padding: 5px 12px; border-radius: 20px;
    border: 1px solid transparent; transition: all 0.2s; white-space: nowrap;
  }
  .top-nav a:hover { color: var(--gold); border-color: var(--border); }
  .top-nav a:first-child { color: var(--gold); border-color: var(--border); }

  /* Verification badge */
  .verification-badge {
    position: absolute;
    top: 16px;
    right: 16px;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 12px;
    border-radius: 20px;
    font-size: 0.8rem;
    font-weight: 700;
    letter-spacing: 0.5px;
    text-transform: uppercase;
  }
  .verification-badge.moop-verified {
    background: rgba(212,175,55,0.2);
    border: 1px solid var(--gold);
    color: var(--gold-light);
  }
  .verification-badge.web-verified {
    background: rgba(100,149,237,0.15);
    border: 1px solid #6495ED;
    color: #8BB8FF;
  }
  .verification-badge.unverified {
    background: rgba(80,80,80,0.3);
    border: 1px solid #555;
    color: #888;
  }
  .verify-icon { font-size: 0.9rem; }

  /* Hero */
  .hero {
    position: relative;
    padding: 48px 24px 36px;
    text-align: center;
    background: linear-gradient(180deg, rgba(212,175,55,0.08) 0%, transparent 100%);
    border-bottom: 1px solid var(--border);
  }
  .hero h1 {
    font-size: clamp(1.6rem, 4vw, 2.6rem);
    color: var(--white);
    margin-bottom: 8px;
    letter-spacing: 0.5px;
  }
  .hero h1 span { color: var(--gold); }
  .hero .church-logo {
    display: block;
    width: 86px; height: 86px;
    margin: 0 auto 16px;
    object-fit: contain;
    background: #fff;
    border-radius: 14px;
    padding: 8px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.5), 0 0 0 1px rgba(212,175,55,0.2);
  }
  /* Wide wordmark logos get a wide chip instead of being crammed into a square. */
  .hero .church-logo.logo-wide { width: auto; max-width: 248px; height: 66px; padding: 8px 14px; }
  /* Light/white logos are invisible on white, so they get a dark chip. */
  .hero .church-logo.logo-on-dark {
    background: #11141a;
    box-shadow: 0 2px 10px rgba(0,0,0,0.5), 0 0 0 1px rgba(212,175,55,0.4);
  }
  .hero .denom-tag {
    display: inline-block;
    background: rgba(212,175,55,0.1);
    border: 1px solid rgba(212,175,55,0.25);
    color: var(--gold-light);
    font-size: 0.75rem; font-weight: 600;
    letter-spacing: 1.5px; text-transform: uppercase;
    padding: 3px 12px; border-radius: 20px; margin-bottom: 16px;
  }
  .hero .address {
    color: var(--gray-light);
    font-size: 0.95rem;
    margin-bottom: 18px;
  }
  .hero .network-row {
    display: flex; flex-wrap: wrap; gap: 8px;
    justify-content: center;
    margin: 0 auto 18px;
    max-width: 600px;
  }
  .hero .network-chip {
    display: inline-flex; align-items: center; gap: 6px;
    color: var(--gold-light); text-decoration: none;
    font-size: 0.78rem; font-weight: 600;
    padding: 5px 12px 5px 6px;
    border: 1px solid rgba(212,175,55,0.35); border-radius: 18px;
    background: rgba(212,175,55,0.06);
    transition: background 0.15s, color 0.15s, border-color 0.15s;
  }
  .hero .network-chip img {
    background: #fff; border-radius: 50%;
    padding: 2px;
    object-fit: contain;
  }
  .hero .network-chip:hover { background: rgba(212,175,55,0.18); border-color: var(--gold); }

  /* Threat / Rating badge */
  .threat-badge {
    display: inline-flex; align-items: center; gap: 8px;
    padding: 8px 20px; border-radius: 8px;
    font-weight: 700; font-size: 0.95rem;
    letter-spacing: 0.5px; margin-top: 8px;
    border: 1.5px solid;
    text-decoration: none;
  }
  .threat-badge.rating-green { background: rgba(76,175,80,0.18); border-color: var(--green); color: #7edd80; }
  .threat-badge.rating-yellow { background: rgba(255,193,7,0.15); border-color: var(--yellow); color: #ffd85a; }
  .threat-badge.rating-red { background: rgba(244,67,54,0.15); border-color: var(--red); color: #ff7c74; }
  .threat-badge.rating-black { background: rgba(50,50,50,0.6); border-color: #555; color: #aaa; }
  .threat-icon { font-size: 1.3rem; }

  /* Main layout */
  .page-body {
    max-width: 960px;
    margin: 0 auto;
    padding: 36px 24px 60px;
  }

  /* Cards */
  .card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 24px;
    margin-bottom: 28px;
  }
  .card-title {
    font-size: 1.0rem;
    text-transform: uppercase;
    letter-spacing: 2px;
    color: var(--gold);
    margin-bottom: 18px;
    font-family: 'Inter', sans-serif;
    font-weight: 700;
  }

  /* Quick Facts */
  .facts-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
    gap: 14px;
  }
  .fact-item { display: flex; flex-direction: column; gap: 3px; }
  .fact-label { font-size: 0.8rem; color: var(--gray); text-transform: uppercase; letter-spacing: 1px; font-weight: 600; }
  .fact-value { font-size: 0.92rem; color: var(--white); font-weight: 500; }
  .fact-value a { color: var(--gold); text-decoration: none; }
  .fact-value a:hover { text-decoration: underline; }
  .has-yes { color: #7edd80; font-weight: 600; }
  .has-no { color: var(--gray); }

  /* Scorecard */
  .score-row {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 12px;
    align-items: start;
    padding: 14px 0;
    border-bottom: 1px solid #1e1e1e;
  }
  .score-row:last-child { border-bottom: none; }
  .score-info { display: flex; flex-direction: column; gap: 4px; }
  .score-label { font-weight: 600; font-size: 0.95rem; color: var(--white); }
  .score-label a { color: inherit; text-decoration: underline; text-decoration-color: rgba(212,175,55,.45); text-underline-offset: 3px; }
  .score-label a:hover { color: var(--gold-light); text-decoration-color: var(--gold-light); }
  .score-desc { font-size: 0.82rem; color: var(--gray-light); }
  .score-note { font-size: 0.82rem; color: #aaa; margin-top: 4px; font-style: italic; }
  .gender-detail { font-size: 0.8rem; color: #bbb; margin-top: 4px; padding: 6px 10px; background: rgba(212,175,55,0.06); border-left: 2px solid var(--gold); border-radius: 0 4px 4px 0; }
  .gender-detail.rating-green { background: rgba(76,175,80,0.08); border-left-color: var(--green); }
  .gender-detail.rating-yellow { background: rgba(255,193,7,0.06); border-left-color: var(--yellow); }
  .gender-detail.rating-red { background: rgba(244,67,54,0.06); border-left-color: var(--red); }
  .gender-detail.rating-black { background: rgba(50,50,50,0.4); border-left-color: #555; }
  .score-badge {
    display: inline-flex; align-items: center; gap: 5px;
    padding: 4px 12px; border-radius: 20px;
    font-size: 0.78rem; font-weight: 700; white-space: nowrap;
    border: 1px solid;
  }
  .score-green { background: rgba(76,175,80,0.15); border-color: var(--green); color: #7edd80; }
  .score-yellow { background: rgba(255,193,7,0.12); border-color: var(--yellow); color: #ffd85a; }
  .score-red { background: rgba(244,67,54,0.12); border-color: var(--red); color: #ff7c74; }
  .score-black { background: rgba(50,50,50,0.6); border-color: #555; color: #aaa; }

  /* Notes */
  .note-block {
    padding: 14px 16px;
    border-radius: 8px;
    margin-bottom: 12px;
    border-left: 3px solid;
    font-size: 0.9rem;
    line-height: 1.7;
  }
  .note-assessment {
    background: rgba(212,175,55,0.06);
    border-left: 3px solid var(--gold);
    color: var(--gray-light);
  }
  .note-assessment.rating-green { background: rgba(76,175,80,0.08); border-left-color: var(--green); }
  .note-assessment.rating-yellow { background: rgba(255,193,7,0.06); border-left-color: var(--yellow); }
  .note-assessment.rating-red { background: rgba(244,67,54,0.06); border-left-color: var(--red); }
  .note-assessment.rating-black { background: rgba(50,50,50,0.4); border-left-color: #555; }
  .note-tag-row {
    display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px;
  }
  .tag {
    background: #1a1a1a; border: 1px solid #333;
    color: var(--gray); font-size: 0.8rem;
    padding: 3px 10px; border-radius: 20px;
  }
  .social-links {
    display: flex; flex-wrap: wrap; gap: 10px; margin-top: 14px;
  }
  .social-link {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 8px 16px; border-radius: 8px; font-size: 0.85rem;
    font-weight: 600; text-decoration: none; border: 1px solid var(--border);
    transition: all 0.2s;
  }
  .social-link:hover { border-color: var(--gold); color: var(--gold-light); }
  .social-link.facebook { color: #8B9DC3; }
  .social-link.youtube { color: #FF6B6B; }
  .social-link.instagram { color: #C77DBA; }
  .social-link.twitter { color: #AAA; }
  .social-link.vimeo { color: #1AB7EA; }

  /* Map */
  .map-wrap {
    border-radius: 8px;
    overflow: hidden;
    border: 1px solid var(--border);
    margin-bottom: 28px;
  }
  .map-wrap iframe {
    width: 100%; height: 320px; border: none; display: block;
    filter: invert(0.9) hue-rotate(180deg);
  }

  /* Buttons */
  .btn-row { display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 28px; }
  .quick-links { margin-bottom: 28px; }
  .quick-links-label {
    font-size: 0.78rem; text-transform: uppercase; letter-spacing: 1.2px;
    color: var(--gray); margin-bottom: 8px; font-weight: 600;
  }
  .quick-links-row { display: flex; flex-wrap: wrap; gap: 8px; }
  .quick-link {
    display: inline-flex; align-items: center; gap: 6px;
    color: var(--gold); text-decoration: none;
    font-size: 0.86rem; font-weight: 500;
    padding: 7px 14px;
    border: 1px solid rgba(212,175,55,0.4); border-radius: 18px;
    background: rgba(212,175,55,0.06);
    transition: background 0.15s, color 0.15s, border-color 0.15s;
  }
  .quick-link:hover { background: var(--gold); color: #000; border-color: var(--gold); }
  .btn-gold {
    display: inline-flex; align-items: center; gap: 8px;
    background: var(--gold); color: #000;
    font-weight: 700; font-size: 0.9rem;
    padding: 11px 22px; border-radius: 8px;
    text-decoration: none; border: none; cursor: pointer;
    transition: background 0.2s;
  }
  .btn-gold:hover { background: var(--gold-light); }
  .btn-outline {
    display: inline-flex; align-items: center; gap: 8px;
    background: transparent; color: var(--gold);
    font-weight: 600; font-size: 0.9rem;
    padding: 11px 22px; border-radius: 8px;
    text-decoration: none; border: 1.5px solid var(--gold);
    cursor: pointer; transition: all 0.2s;
  }
  .btn-outline:hover { background: rgba(212,175,55,0.1); }

  /* Footer */
  .back-row {
    text-align: center;
    padding: 20px 0 10px;
    border-top: 1px solid var(--border);
    margin-top: 20px;
  }
  .back-row a { color: var(--gold); text-decoration: none; font-weight: 600; font-size: 0.9rem; }
  .back-row a:hover { text-decoration: underline; }

  footer {
    text-align: center;
    padding: 24px;
    color: var(--gray);
    font-size: 0.8rem;
    border-top: 1px solid var(--border);
  }
</style>
`;

const FONTS = `
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700;800&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
`;

function buildPage(church) {
  // Pastor display fallback (2026-10-31): some records carry the verified name only in
  // senior_pastor / lead_pastor / current_pastor while `pastor` is a placeholder, so the
  // page showed "Verify on church website". Use that field instead. Records whose
  // `pastor` is already a real name are untouched (no override, no conflict resolution).
  const PASTOR_PH = /^(see website|verify.*|various|not published|unknown|tbd)?$/i;
  if (!church.pastor || PASTOR_PH.test(String(church.pastor).trim())) {
    const alt = ['senior_pastor', 'lead_pastor', 'current_pastor'].map(k => church[k])
      .find(v => typeof v === 'string' && v.trim() && !PASTOR_PH.test(v.trim()));
    if (alt) church = { ...church, pastor: alt.trim() };
  }
  // Roster lead check: the roster block assumes pastors[0] is the person in the main
  // pastor slot and lists only pastors.slice(1). When pastors[0] is someone else, that
  // dropped a verified name and attached pastors[0].role to the wrong person.
  const normName = v => String(v || '').toLowerCase().replace(/[^a-z]/g, '');
  const roster = Array.isArray(church.pastors) ? church.pastors : [];
  const lead0 = roster[0] && typeof roster[0] === 'object' ? normName(roster[0].name) : '';
  const pastorNorm = normName(church.pastor);
  const rosterLeadMismatch = !!(lead0 && pastorNorm && !lead0.includes(pastorNorm) && !pastorNorm.includes(lead0));
  const rosterExtra = rosterLeadMismatch
    ? roster.filter(p => p && typeof p === 'object' && p.name && normName(p.name) !== pastorNorm)
    : roster.slice(1);
  const rubricMap = {};
  data.rubric.forEach(r => rubricMap[r.id] = r);

  // Build scorecard rows
  const scorecardRows = data.rubric.map(rubric => {
    const presentation = { ...rubric, ...(SCORE_PRESENTATION[rubric.id] || {}) };
    const score = (church.scores && church.scores[rubric.id]) || 'yellow';
    const note = church.score_notes && church.score_notes[rubric.id] ? church.score_notes[rubric.id] : '';
    const gd = (rubric.id === 'gender' && church.gender_detail) ? church.gender_detail : '';
    return `
      <div class="score-row">
        <div class="score-info">
          <div class="score-label"><a href="/churches/scorecard/${presentation.slug}.html">${escapeHtml(presentation.label)}</a></div>
          <div class="score-desc">${escapeHtml(presentation.description)}</div>
          ${note ? `<div class="score-note">${escapeHtml(note)}</div>` : ''}
          ${gd ? `<div class="gender-detail rating-${score}">${ico('shield-about-person-48.png', 14)} ${escapeHtml(gd)}</div>` : ''}
        </div>
        <div>
          <span class="score-badge ${colorClass(score)}">${colorLabel(score)}</span>
        </div>
      </div>`;
  }).join('');

  // Notes / assessment
  const assessment = church.assessment || '';
  const tags = (church.tags || []);

  // Map — handle addresses with dashes/unknowns
  const hasRealAddress = church.address && !church.address.toLowerCase().includes('unconfirmed') && !church.address.toLowerCase().includes('unknown');
  // Street View deep link: prefer lat/lng (works without API key); fall back to address search.
  // Pattern: /maps/@LAT,LNG,3a,75y,90t/data=!3m1!1e3 = "go to Street View at this point"
  const streetViewUrl = (typeof church.latitude === 'number' && typeof church.longitude === 'number')
    ? `https://www.google.com/maps/@${church.latitude},${church.longitude},3a,75y,90t/data=!3m1!1e3`
    : (hasRealAddress ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(church.address)}` : null);
  const streetViewBtn = streetViewUrl
    ? `<div style="margin-top:10px;text-align:center;"><a href="${streetViewUrl}" target="_blank" rel="noopener" style="display:inline-block;color:var(--gold);font-size:0.86rem;font-weight:600;text-decoration:none;border:1px solid var(--gold);border-radius:20px;padding:7px 16px;letter-spacing:0.3px;">${ico('shield-map-48.png', 14)} See on Google Street View &rarr;</a></div>`
    : '';
  const mapEmbed = hasRealAddress ? `
    <div class="map-wrap">
      <iframe
        src="${mapSrc(church.address)}"
        allowfullscreen="" loading="lazy"
        referrerpolicy="no-referrer-when-downgrade"
        title="Map for ${escapeHtml(church.name)}">
      </iframe>
    </div>${streetViewBtn}` : '';

  // Website button
  const websiteBtn = church.website ? `<a href="${escapeHtml(church.website)}" target="_blank" rel="noopener" class="btn-gold">${ico('shield-globe-48.png', 14)} Visit Their Website</a>` : '';

  // Quick links — the chip row of deep-link pages the scrape-church-quicklinks
  // pass found on this church's website (beliefs, sermons, leadership, etc.)
  const quickLinks = Array.isArray(church.quick_links) ? church.quick_links : [];
  const quickLinksHtml = quickLinks.length > 0
    ? `<div class="quick-links">
        <div class="quick-links-label">Explore ${escapeHtml(church.name)}</div>
        <div class="quick-links-row">
          ${quickLinks.map(l => `<a href="${escapeHtml(l.url)}" target="_blank" rel="noopener" class="quick-link" title="${escapeHtml(l.label)} on ${escapeHtml(church.website || '')}">${l.icon ? ico(l.icon, 14) : ''}${escapeHtml(l.label)}</a>`).join('')}
        </div>
      </div>`
    : '';

  // Brand icon helper — uses MOOP brand SVG assets
  const brandIco = (name) => `<img src="/assets/icons/${name}" alt="" width="18" height="18" style="vertical-align:middle;margin-right:6px;">`;

  // Church social media links (with brand icons)
  const socialLinks = [];
  if (church.facebook) socialLinks.push(`<a href="${escapeHtml(church.facebook)}" target="_blank" rel="noopener" class="social-link facebook" title="Facebook">${brandIco('brand-facebook.svg')}Facebook</a>`);
  if (church.youtube) socialLinks.push(`<a href="${escapeHtml(church.youtube)}" target="_blank" rel="noopener" class="social-link youtube" title="YouTube">${brandIco('brand-youtube.svg')}YouTube</a>`);
  if (church.instagram) socialLinks.push(`<a href="${escapeHtml(church.instagram)}" target="_blank" rel="noopener" class="social-link instagram" title="Instagram">${brandIco('brand-instagram.svg')}Instagram</a>`);
  if (church.twitter) socialLinks.push(`<a href="${escapeHtml(church.twitter)}" target="_blank" rel="noopener" class="social-link twitter" title="X/Twitter">${brandIco('brand-x.svg')}X/Twitter</a>`);
  if (church.vimeo) socialLinks.push(`<a href="${escapeHtml(church.vimeo)}" target="_blank" rel="noopener" class="social-link vimeo" title="Vimeo">${brandIco('brand-vimeo.svg')}Vimeo</a>`);
  const socialHtml = socialLinks.length ? `<div class="social-links"><div style="font-size:0.8rem;text-transform:uppercase;letter-spacing:1px;color:var(--gray);margin-bottom:6px;font-weight:600;">Church Social Media</div>${socialLinks.join('')}</div>` : '';

  // Pastor social media links (with brand icons)
  const pastorSocial = [];
  if (church.pastor_facebook) pastorSocial.push(`<a href="${escapeHtml(church.pastor_facebook)}" target="_blank" rel="noopener" class="social-link facebook" title="Pastor Facebook">${brandIco('brand-facebook.svg')}Pastor FB</a>`);
  if (church.pastor_twitter) pastorSocial.push(`<a href="${escapeHtml(church.pastor_twitter)}" target="_blank" rel="noopener" class="social-link twitter" title="Pastor X/Twitter">${brandIco('brand-x.svg')}Pastor X</a>`);
  if (church.pastor_instagram) pastorSocial.push(`<a href="${escapeHtml(church.pastor_instagram)}" target="_blank" rel="noopener" class="social-link instagram" title="Pastor Instagram">${brandIco('brand-instagram.svg')}Pastor IG</a>`);
  if (church.pastor_linkedin) pastorSocial.push(`<a href="${escapeHtml(church.pastor_linkedin)}" target="_blank" rel="noopener" class="social-link" style="color:#0A66C2;" title="Pastor LinkedIn">${ico('shield-about-person-48.png', 18)} Pastor LinkedIn</a>`);
  const pastorSocialHtml = pastorSocial.length ? `<div class="social-links" style="margin-top:8px;"><div style="font-size:0.8rem;text-transform:uppercase;letter-spacing:1px;color:var(--gray);margin-bottom:6px;font-weight:600;">Pastor Social Media</div>${pastorSocial.join('')}</div>` : '';

  // Defunct marker — services may be string OR object {sunday_morning, ...}
  const flattenServices = v => typeof v === 'string'
    ? v
    : (v && typeof v === 'object' ? Object.values(v).filter(s => typeof s === 'string').join(' ') : '');
  // 143 records carry service times under the legacy `service_times` key and
  // nothing under `services`. Every one of them rendered "See website" despite
  // holding real, verified times, so fall back to it before giving up.
  const servicesStr = flattenServices(church.services)
    || (typeof church.service_times === 'string' ? church.service_times : flattenServices(church.service_times));
  const isDefunct = servicesStr && servicesStr.toLowerCase().includes('no longer');
  const isNotFound = church.overall_label && (church.overall_label.toLowerCase().includes('not found') || church.overall_label.toLowerCase().includes('defunct') || church.overall_label.toLowerCase().includes('search result'));

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <link rel="canonical" href="https://usmcmin.org/churches/${church.slug || church.id}.html">
  <link rel="icon" type="image/svg+xml" href="/assets/icons/favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="/assets/icons/favicon-32.png">
  <link rel="icon" type="image/png" sizes="16x16" href="/assets/icons/favicon-16.png">
  <link rel="apple-touch-icon" sizes="180x180" href="/assets/icons/apple-touch-icon.png">
  <link rel="manifest" href="/manifest.json">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="${escapeHtml(church.name)} — Theological due diligence scorecard for Christian men. MOOP Nationwide Church Directory.">
  <meta property="og:title" content="${escapeHtml(church.name)} — Church Directory | USMC Ministries">
  <meta property="og:description" content="10-point theological scorecard: ${escapeHtml(heroChipLabel(church))}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="https://usmcmin.org/churches/${church.slug || church.id}.html">${(() => {
    // og:image preference: real hero scraped from the church site; logo as fallback.
    // Both are domain-safety-gated upstream so they're either right or absent.
    const og = church.image_url || church.image_thumb;
    return og && /^https?:\/\//.test(og) ? `\n  <meta property="og:image" content="${escapeHtml(og)}">` : '';
  })()}
  <title>${escapeHtml(church.name)} — Church Directory | USMC Ministries</title>
  ${FONTS}
  ${CSS}
  ${(() => {
    // Schema.org Church (PlaceOfWorship) structured data. Helps Google show the
    // record as a Place result with map + address + rating. Only fields we have
    // verified are emitted; never guess.
    const schema = {
      '@context': 'https://schema.org',
      '@type': 'Church',
      name: church.name,
      url: `https://usmcmin.org/churches/${church.slug || church.id}.html`,
    };
    if (church.website) schema.sameAs = [church.website].concat(
      [church.facebook, church.youtube, church.instagram, church.twitter].filter(s => typeof s === 'string' && /^https?:\/\//.test(s))
    );
    if (church.address) schema.address = { '@type': 'PostalAddress', streetAddress: church.address };
    if (typeof church.latitude === 'number' && typeof church.longitude === 'number') {
      schema.geo = { '@type': 'GeoCoordinates', latitude: church.latitude, longitude: church.longitude };
    }
    if (church.image_url || church.image_thumb) schema.image = church.image_url || church.image_thumb;
    if (church.denomination_family || church.denomination) {
      schema.parentOrganization = { '@type': 'Organization', name: church.denomination_family || church.denomination };
    }
    if (church.founded) {
      // Schema.org foundingDate must be ISO; church.founded is often prose ("Planted 2008..."). Extract a 4-digit year only.
      const yr = String(church.founded).match(/\b(1[5-9]\d{2}|20[0-2]\d)\b/);
      if (yr) schema.foundingDate = yr[1];
    }
    if (church.pastor && !/^(see website|verify|various|not published|unknown)$/i.test(String(church.pastor).trim())) {
      // Multi-pastor roster (2026-07-03): when pastors[] exists it carries the full
      // verified leadership team [{name, role}], lead first — schema.org gets them all.
      schema.employee = Array.isArray(church.pastors) && church.pastors.length
        ? church.pastors.map(p => ({ '@type': 'Person', name: p.name, jobTitle: p.role || 'Pastor' }))
        : { '@type': 'Person', name: church.pastor, jobTitle: 'Pastor' };
    }
    // Emit the JSON safely between <script> tags; escapeJSONForScript prevents </script> injection.
    const body = JSON.stringify(schema).replace(/</g, '\\u003c').replace(/>/g, '\\u003e').replace(/&/g, '\\u0026');
    return `<script type="application/ld+json">${body}</script>`;
  })()}
</head>
<body>
${NAV}

${(() => {
  // Hero image resolution order:
  //   1. real OG image scraped from church website (church.image_url)
  //   2. Google Static Street View at lat/lng (needs GOOGLE_STREETVIEW_API_KEY env var)
  //   3. nothing (no hero strip)
  if (church.image_url && /^https?:/.test(church.image_url)) {
    return `<div style="width:100%;max-height:280px;overflow:hidden;background:#0a0a0a;border-bottom:1px solid var(--border);"><img src="${escapeHtml(church.image_url)}" alt="${escapeHtml(church.name)}" style="width:100%;height:auto;max-height:280px;object-fit:cover;object-position:center 35%;display:block;" onerror="this.parentElement.style.display='none'"></div>\n`;
  }
  const key = process.env.GOOGLE_STREETVIEW_API_KEY || '';
  if (key && typeof church.latitude === 'number' && typeof church.longitude === 'number') {
    // Static Street View URL — 800x320 fits the hero strip; fov=80 is a wide field
    // that captures the building front; pitch=0 keeps the camera level with the
    // street; source=outdoor ensures we get a roadside panorama, not interior or
    // user-contributed close-ups; return_error_code returns a 404 (instead of a
    // 'no panorama available' grey placeholder) when Google has no coverage at
    // the lat/lng, which lets the browser's onerror handler hide the strip.
    const sv = `https://maps.googleapis.com/maps/api/streetview?size=800x320&location=${church.latitude},${church.longitude}&fov=80&heading=0&pitch=0&source=outdoor&return_error_code=true&key=${encodeURIComponent(key)}`;
    return `<div style="width:100%;max-height:280px;overflow:hidden;background:#0a0a0a;border-bottom:1px solid var(--border);"><img src="${sv}" alt="Street View near ${escapeHtml(church.name)}" style="width:100%;height:auto;max-height:280px;object-fit:cover;object-position:center;display:block;" onerror="this.parentElement.style.display='none'" loading="lazy"></div>\n`;
  }
  return '';
})()}<div class="hero">
  ${verificationBadge(church)}
  ${church.image_thumb && /^https?:/.test(church.image_thumb) && !church.image_thumb_bad ? `<img class="church-logo${church.image_thumb_lum === 'light' ? ' logo-on-dark' : ''}${church.image_thumb_aspect > 1.8 ? ' logo-wide' : ''}" src="${escapeHtml(church.image_thumb)}" alt="${escapeHtml(church.name)} logo" loading="lazy" onerror="this.style.display='none'">` : ''}
  <div class="denom-tag">${escapeHtml(church.type || church.denomination || 'Church')}</div>
  <h1>${escapeHtml(church.name)}</h1>
  <div class="address">${ico('shield-map-48.png', 14)} ${escapeHtml(church.address)}</div>
  ${Array.isArray(church.cross_listed_in) && church.cross_listed_in.some(n => NETWORK_BRANDING[n]) ? `<div class="network-row">
    ${church.cross_listed_in.filter(n => NETWORK_BRANDING[n]).map(n => {
      const b = NETWORK_BRANDING[n];
      return `<a class="network-chip" href="/directory-networks.html#meth-${n}" title="${escapeHtml(b.short)} on the MOOP networks page"><img src="${b.logo}" alt="" width="18" height="18" loading="lazy">${escapeHtml(b.short)}</a>`;
    }).join('')}
  </div>` : ''}
  ${threatBadge(church)}
</div>

<div class="page-body">

  <!-- Quick Facts -->
  <div class="card">
    <div class="card-title">${ico('shield-checklist-48.png', 20)} Quick Facts</div>
    <div class="facts-grid">
      <div class="fact-item">
        <span class="fact-label">Pastor <span style="font-size:0.65rem;color:var(--gray);font-style:italic;normal-case:none;text-transform:none;letter-spacing:0;">— the shepherd God holds accountable</span></span>
        <span class="fact-value">${
          church.website && String(church.website).startsWith('http') && church.pastor && church.pastor !== 'See website' && church.pastor !== 'Verify'
            ? `<a href="${escapeHtml(church.website)}" target="_blank" rel="noopener" style="color:var(--gold);text-decoration:none;border-bottom:1px dashed var(--gold);" title="Visit church website to learn more about the pastor">${escapeHtml(church.pastor)}</a>`
            : escapeHtml(church.pastor || 'Unknown')
        }${!rosterLeadMismatch && Array.isArray(church.pastors) && church.pastors.length && church.pastors[0] && church.pastors[0].role ? ` <span style="font-size:0.72rem;color:var(--gray);font-style:italic;">— ${escapeHtml(church.pastors[0].role)}</span>` : ''}</span>${
          // Multi-pastor roster block. NOTE: when pastors[] is absent this MUST render
          // as the empty string with no added whitespace, so pages without a roster stay
          // byte-identical and the write-if-changed regen doesn't churn all 28.5k pages.
          rosterExtra.length ? `
        <span style="display:block;margin-top:7px;font-size:0.78rem;color:var(--gray-light);line-height:1.6;">${rosterExtra.map(p => escapeHtml(p.name) + (p.role ? ' <span style="color:var(--gray);font-style:italic;">— ' + escapeHtml(p.role) + '</span>' : '')).join('<br>')}</span>` : ''
        }${
          // Pastor-role annotation (2026-10-07): empty string when absent, so pages
          // without it stay byte-identical.
          church.pastor && church.pastor_role_annotation && church.pastor_role_annotation.role && /^https?:/.test(church.pastor_role_annotation.source || '') ? `
        <span style="display:block;margin-top:6px;font-size:0.72rem;color:var(--gray);line-height:1.5;">Listed as &ldquo;${escapeHtml(church.pastor_role_annotation.role)}&rdquo; by ${church.pastor_role_annotation.source_type === 'roster' ? 'the denominational roster' : 'the church&rsquo;s own website'} (<a href="${escapeHtml(church.pastor_role_annotation.source)}" target="_blank" rel="noopener" style="color:var(--gray);">source</a>, checked ${escapeHtml(church.pastor_role_annotation.verified || '')}). This listing reflects that publicly stated role.</span>` : ''
        }
      </div>
      ${church.pastor_transition && church.pastor_transition.detail ? `<div class="fact-item" style="grid-column: 1 / -1; border-left: 3px solid var(--gold); padding-left: 10px;">
        <span class="fact-label">⛪ Leadership Update${church.pastor_transition.updated ? ` <span style="font-size:0.65rem;color:var(--gray);font-style:italic;text-transform:none;letter-spacing:0;">— as of ${escapeHtml(church.pastor_transition.updated)}</span>` : ''}</span>
        <span class="fact-value" style="color: var(--gold); font-size: 0.9rem;">${escapeHtml(church.pastor_transition.detail)}</span>
      </div>` : ''}
      <div class="fact-item">
        <span class="fact-label">Founded</span>
        <span class="fact-value">${escapeHtml(church.founded || 'Unknown')}</span>
      </div>
      <div class="fact-item">
        <span class="fact-label">Denomination</span>
        <span class="fact-value">${denominationValueHtml(church)}</span>${denominationContextHtml(church)}
      </div>
      <div class="fact-item">
        <span class="fact-label">Service Times</span>
        <span class="fact-value">${escapeHtml(servicesStr || 'See website')}</span>
      </div>
      <div class="fact-item">
        <span class="fact-label">Men's Ministry</span>
        <span class="fact-value ${church.has_mens_ministry ? 'has-yes' : 'has-no'}">${church.has_mens_ministry ? 'Yes' : 'No'}</span>
      </div>
      <div class="fact-item">
        <span class="fact-label">Kids Ministry</span>
        <span class="fact-value ${church.has_kids_ministry ? 'has-yes' : 'has-no'}">${church.has_kids_ministry ? 'Yes' : 'No'}</span>
      </div>
      ${church.website ? `<div class="fact-item">
        <span class="fact-label">Website</span>
        <span class="fact-value"><a href="${escapeHtml(church.website)}" target="_blank" rel="noopener">${escapeHtml(church.website.replace(/^https?:\/\//, ''))}</a></span>
      </div>` : ''}
      ${church.pastor_credentials && church.pastor_credentials !== 'Unknown' ? `<div class="fact-item" style="grid-column: 1 / -1;">
        <span class="fact-label">Pastor Credentials</span>
        <span class="fact-value" style="color: var(--gray-light); font-size: 0.88rem;">${escapeHtml(church.pastor_credentials)}</span>
      </div>` : ''}
    </div>
  </div>

  <!-- 10-Point Scorecard -->
  <div class="card">
    <div class="card-title">${ico('shield-checklist-48.png', 20)} 10-Point Theological Scorecard</div>
    ${scorecardRows}
  </div>

  <!-- Assessment / Notes -->
  ${assessment ? `<div class="card">
    <div class="card-title">${ico('shield-blog-quill-48.png', 20)} Assessment</div>
    <div class="note-block note-assessment rating-${church.overall_rating || 'yellow'}">${escapeHtml(assessment)}</div>
    ${tags.length > 0 ? `<div class="note-tag-row">${tags.map(t => `<span class="tag">#${escapeHtml(t)}</span>`).join('')}</div>` : ''}
  </div>` : ''}

  <!-- Map -->
  ${mapEmbed}

  <!-- Buttons -->
  <div class="btn-row">
    ${websiteBtn}
    <a href="/churches.html" class="btn-outline">← Back to Church Directory</a>
  </div>
  ${quickLinksHtml}
  ${socialHtml}
  ${pastorSocialHtml}

  ${engagementSection(church)}

  ${signaturesSection(church)}

  ${sourcesSection(church)}

  <!-- Page metadata -->
  <div style="margin-top:28px;padding:16px;border-top:1px solid var(--border);display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;">
    <div style="color:var(--gray);font-size:0.78rem;">
      ${ico('shield-checklist-48.png', 12)} Last reviewed: <strong style="color:var(--gray-light);">${lastReviewed(church)}</strong>
      <span style="margin-left:8px;opacity:0.6;">— Annual review recommended</span>
    </div>
    <div id="page-views" style="color:var(--gray);font-size:0.78rem;"></div>
  </div>

  <div class="back-row">
    <a href="/churches.html">← Return to Full Church Directory</a>
  </div>
</div>

<footer>
  <p>MOOP Nationwide Church Directory &mdash; Theological Due Diligence for Christian Men &mdash; <a href="https://usmcmin.org" style="color: var(--gold);">usmcmin.org</a></p>
  <p style="margin-top: 6px;">Last updated: ${BUILD_DATE}</p>
</footer>
<script data-goatcounter="https://usmcmin.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
<script>
// Show page view count from GoatCounter public counter API
// Requires "Allow public counter" enabled in GoatCounter Settings
var pvEl = document.getElementById('page-views');
if (pvEl) {
  var countImg = document.createElement('img');
  // GoatCounter public counter SVG. Use the RAW pathname with its leading slash
  // intact; URL-encoding the slashes is what kept this from ever matching a path.
  countImg.src = 'https://usmcmin.goatcounter.com/counter' + location.pathname + '.svg';
  countImg.alt = 'page views';
  countImg.style.cssText = 'height:13px;vertical-align:middle;opacity:0.75;';
  countImg.onload = function() { pvEl.appendChild(document.createTextNode(' views')); };
  countImg.onerror = function() { pvEl.textContent = ''; };
  pvEl.appendChild(countImg);
}
</script>
<script defer src="../assets/js/moop-tools.js"></script>
</body>
</html>`;
}

// Generate church pages. `--only id1,id2,...` regenerates just those records (fast, no
// whole-directory churn — e.g. after editing or pruning a handful); no flag = full rebuild.
const onlyArg = (() => { const i = process.argv.indexOf('--only'); return i >= 0 && process.argv[i + 1] ? new Set(process.argv[i + 1].split(',').map(s => s.trim()).filter(Boolean)) : null; })();

// Write a page only when its content actually changed. The footer "Last updated:
// ${BUILD_DATE}" is volatile (today's date), so writing unconditionally rewrites all
// ~28.5k pages every run — pure churn that ballooned .git to ~11 GB and forced
// surgical per-file staging on every enrichment. Normalize the date line out of the
// comparison: unchanged pages stay byte-identical (keeping their real last-change
// date) and only genuinely-changed churches get rewritten with today's date.
const stripBuildDate = s => s.replace(/Last updated: \d{4}-\d{2}-\d{2}/g, 'Last updated: __D__');
function writePageIfChanged(outPath, html) {
  try {
    if (stripBuildDate(fs.readFileSync(outPath, 'utf8')) === stripBuildDate(html)) return false;
  } catch (_) { /* file doesn't exist yet → write it */ }
  fs.writeFileSync(outPath, html);
  return true;
}

let count = 0, rewritten = 0;
data.churches.forEach(church => {
  if (onlyArg && !onlyArg.has(String(church.id))) return;
  const html = buildPage(church);
  const outPath = path.join(outDir, `${church.id}.html`);
  if (writePageIfChanged(outPath, html)) { rewritten++; if (!onlyArg) console.log(`✅ ${church.id}.html`); }
  count++;
});

// Generate index redirect
const indexHtml = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta http-equiv="refresh" content="0; url=/churches.html">
  <title>Redirecting to Church Directory...</title>
</head>
<body>
  <p>Redirecting to <a href="/churches.html">Church Directory</a>...</p>
  <script>window.location.href = '/churches.html';</script>
</body>
</html>`;
if (!onlyArg) {
  fs.writeFileSync(path.join(outDir, 'index.html'), indexHtml);
  console.log(`✅ index.html (redirect)`);
}

// Always rebuild the slim directory index (churches.html + sitemap.html load this instead of
// the full 61 MB churches.json). Runs on --only too, so single-church edits refresh it as well
// and the index can never drift from churches.json under the standard regen-then-push workflow.
const { writeIndex } = require('./scripts/build-church-index.js');
const idxBytes = writeIndex(data, path.join(__dirname, 'docs/data/churches-index.json'));
console.log(`✅ churches-index.json (${(idxBytes / 1048576).toFixed(1)} MB, ${data.churches.length} churches)`);

// Resync per-state + per-denomination-family shards. Both builders are write-if-changed,
// so this is near-free when the data didn't move and shards can never drift from churches.json.
const { execSync } = require('child_process');
for (const script of ['build_state_shards.py', 'build_denomination_shards.py']) {
  try {
    const out = execSync(`python3 scripts/${script}`, { cwd: __dirname, encoding: 'utf8' });
    const inv = (out.match(/invariant.*/) || ['done'])[0].trim();
    console.log(`✅ ${script}: ${inv}`);
  } catch (e) {
    console.error(`⚠️  ${script} failed: ${String(e.message).slice(0, 200)}`);
  }
}

// Browse-by-state pages (docs/churches/states/, scripts/build-church-state-pages.js,
// 2026-12-05): write-if-changed like the shards, so they track churches.json. Never fatal.
try {
  const { buildStatePages } = require('./scripts/build-church-state-pages.js');
  const r = buildStatePages(data);
  console.log(`✅ state browse pages: ${r.states} states, ${r.written} file(s) changed`);
} catch (e) {
  console.error(`⚠️  state browse pages failed: ${String(e.message).slice(0, 200)}`);
}

console.log(onlyArg ? `\n🎉 Regenerated ${count} page(s): ${[...onlyArg].join(', ')}` : `\n🎉 ${rewritten} of ${count} church pages rewritten (unchanged skipped) + index.html`);
