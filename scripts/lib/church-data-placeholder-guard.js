// church-data-placeholder-guard.js — shared write-time guard (CID MBP-1202-CHPLACE).
//
// Two known artifact families have repeatedly landed in docs/data/churches.json
// through the enrichment pipeline:
//   1. "Placeholder social links" — a site-builder/theme vendor's OWN account
//      (facebook.com/wix, instagram.com/squarespace, ...) or a platform
//      home/login/share/intent page (facebook.com/2008 [a copyright-year
//      footer token misread as a handle], facebook.com/groups, .../search,
//      instagram.com/explore, instagram.com/accounts, ...), picked up because
//      the harvester reads raw page HTML/footers rather than a verified,
//      church-specific profile link. 1,717 fields on 1,623 churches found on
//      a 2026-12-02 recount (audit origin: shared-memory/context/site-audit-
//      2026-11-22/church-placeholder-social-links.csv, "1,730" at finding time).
//   2. "Template staff" — one church-website theme's Lorem-ipsum demo
//      leadership page ("Ben Tompson" / "Jon Sparing" / "Nate Adams" /
//      "Noah Allen") copied verbatim as a real pastor/roster entry on 17
//      churches that never edited the template (church-template-placeholder-
//      staff.csv).
//
// Mirrors scripts/local-pastor-extract.py's BAD_SOCIAL denylist (same vendor
// tokens, regex style since that script works on raw HTML) — keep both in
// sync when either list grows.
'use strict';

// host -> set of exact normalized paths (lowercase, no trailing slash, no
// query/fragment) that are platform-default / vendor-theme / share-intent
// destinations, never a specific church's own account.
const PLACEHOLDER_PATHS = {
  'facebook.com': new Set(['', '/pages', '/people', '/groups', '/wordpresscom', '/wix', '/search', '/profile.php', '/2008']),
  'instagram.com': new Set(['/wix', '/squarespace', '/sharefaith_official', '/explore', '/faithstreetapp', '/accounts', '/reel']),
  'youtube.com': new Set(['', '/user/wix']),
  'x.com': new Set(['/wix', '/faithstreet', '/wordpressdotcom']),
  'twitter.com': new Set(['/wix', '/faithstreet', '/wordpressdotcom']),
};

function normalizeHost(host) {
  return String(host || '').toLowerCase().replace(/^(www\.|m\.)/, '');
}

/** True iff `value` is a provable platform/vendor placeholder, never a real church account. */
function isPlaceholderSocialUrl(value) {
  if (typeof value !== 'string' || !value.trim()) return false;
  const v = value.trim();
  if (!/^https?:\/\//i.test(v)) return false; // bare handles are never flagged
  let u;
  try { u = new URL(v); } catch (e) { return false; }
  const host = normalizeHost(u.hostname);
  const table = PLACEHOLDER_PATHS[host];
  if (!table) return false;
  if (u.search || u.hash) return false; // a video/playlist/location link with a query is real content
  const path = u.pathname.replace(/\/+$/, '').toLowerCase();
  return table.has(path);
}

// The four names lifted verbatim from one church-website theme's demo
// leadership page. Exact-match only — this must never broaden to a fuzzy
// check that could catch a real person who happens to share a common name.
const TEMPLATE_STAFF_NAMES = new Set(['Ben Tompson', 'Jon Sparing', 'Nate Adams', 'Noah Allen']);

function isTemplateStaffName(name) {
  return typeof name === 'string' && TEMPLATE_STAFF_NAMES.has(name.trim());
}

module.exports = { isPlaceholderSocialUrl, isTemplateStaffName, TEMPLATE_STAFF_NAMES, PLACEHOLDER_PATHS };
