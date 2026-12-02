#!/usr/bin/env node
'use strict';
// church-data-placeholder-guard.test.js — regression suite for CID MBP-1202-CHPLACE.
//
// 2026-12-02 cleanup removed 1,717 placeholder social-link fields (1,623 churches)
// and 72 theme-demo staff entries (17 churches) from docs/data/churches.json.
// This suite pins the shared guard (scripts/lib/church-data-placeholder-guard.js)
// so the nightly grind (com.moop.pastor-refine-local.plist ->
// scripts/merge-pastor-enrichments.js) cannot put the same artifacts back, and
// confirms the real writers actually call the guard (no silent bypass).

const assert = require('assert');
const fs = require('fs');
const path = require('path');
const G = require('../scripts/lib/church-data-placeholder-guard.js');

const repo = path.join(__dirname, '..');
let pass = 0, fail = 0;
function t(name, fn) {
  try { fn(); pass++; console.log(`  ok  ${name}`); }
  catch (e) { fail++; console.log(`  FAIL ${name}\n       ${e.message}`); }
}

console.log('placeholder social URLs — must be caught');
const BAD = [
  'http://www.facebook.com/2008',
  'https://www.facebook.com/groups',
  'https://www.facebook.com/pages',
  'https://www.facebook.com/people',
  'https://www.facebook.com/WordPresscom',
  'https://www.facebook.com/wix',
  'https://www.facebook.com/search',
  'https://www.facebook.com/profile.php',
  'https://facebook.com',
  'https://m.facebook.com/people',
  'http://instagram.com/squarespace',
  'https://www.instagram.com/wix',
  'https://www.instagram.com/sharefaith_official',
  'https://www.instagram.com/explore',
  'https://www.instagram.com/faithstreetapp',
  'https://www.instagram.com/accounts',
  'https://www.instagram.com/reel',
  'https://www.youtube.com/user/Wix',
  'https://youtube.com',
  'https://x.com/wix',
  'https://x.com/faithstreet',
  'https://x.com/wordpressdotcom',
];
for (const v of BAD) {
  t(`caught: ${v}`, () => assert.strictEqual(G.isPlaceholderSocialUrl(v), true));
}

console.log('real / specific social values — must NOT be caught');
const GOOD = [
  'https://facebook.com/people/crescent-city-rock/100064420192613', // specific profile, not bare /people
  'https://www.facebook.com/columbiabaptistchurch',
  'austinoakschurch', // bare handle, no scheme
  'https://www.instagram.com/explore/locations/14539533/lutheran-church-of-our-saviour/', // church-specific location page
  'https://youtube.com/playlist?list=PLQcYcFAn9kC_UuGx7ASRbCQELadyvWArn', // real playlist
  'https://www.youtube.com/watch?v=4DY9zPBh-OE', // real video
  'https://youtu.be/Q-Quh7BSvlE',
  'https://x.com/LBCRoswellGA',
  null,
  undefined,
  '',
];
for (const v of GOOD) {
  t(`kept: ${JSON.stringify(v)}`, () => assert.strictEqual(G.isPlaceholderSocialUrl(v), false));
}

console.log('template-staff names — must be caught, real names kept');
for (const n of ['Ben Tompson', 'Jon Sparing', 'Nate Adams', 'Noah Allen']) {
  t(`caught: ${n}`, () => assert.strictEqual(G.isTemplateStaffName(n), true));
}
for (const n of ['Jordan Hall', 'Muche Ukegbu', 'Tim Trask', 'RAPH PETERS', 'Brian Peterson', '']) {
  t(`kept: ${n}`, () => assert.strictEqual(G.isTemplateStaffName(n), false));
}

console.log('writers actually call the guard (no silent bypass)');
t('merge-pastor-enrichments.js requires the guard and uses both checks', () => {
  const src = fs.readFileSync(path.join(repo, 'scripts/merge-pastor-enrichments.js'), 'utf8');
  assert.ok(src.includes("require('./lib/church-data-placeholder-guard.js')"));
  assert.ok(/isPlaceholderSocialUrl\(v\)/.test(src), 'applySocials must check isPlaceholderSocialUrl');
  assert.ok(/isTemplateStaffName\(s\)/.test(src), 'looksJunkName must check isTemplateStaffName');
});
t('merge-church-social.js requires the guard and checks it before writing', () => {
  const src = fs.readFileSync(path.join(repo, 'scripts/merge-church-social.js'), 'utf8');
  assert.ok(src.includes("require('./lib/church-data-placeholder-guard.js')"));
  assert.ok(/isPlaceholderSocialUrl\(val\)/.test(src));
});
t('fix-junk-pastor-names.js requires the guard and checks template names', () => {
  const src = fs.readFileSync(path.join(repo, 'scripts/fix-junk-pastor-names.js'), 'utf8');
  assert.ok(src.includes("require('./lib/church-data-placeholder-guard.js')"));
  assert.ok(/isTemplateStaffName\(s\)/.test(src));
});
t('local-pastor-extract.py has the vendor-token denylist and template-name check', () => {
  const src = fs.readFileSync(path.join(repo, 'scripts/local-pastor-extract.py'), 'utf8');
  assert.ok(src.includes('BAD_SOCIAL_VENDOR'));
  assert.ok(src.includes('TEMPLATE_STAFF_NAMES'));
});
t('scrape-church-social.js GENERIC_HANDLES covers the vendor tokens', () => {
  const src = fs.readFileSync(path.join(repo, 'scripts/scrape-church-social.js'), 'utf8');
  for (const tok of ["'wix'", "'2008'", "'wordpresscom'", "'search'", "'sharefaith_official'", "'faithstreetapp'"]) {
    assert.ok(src.includes(tok), `GENERIC_HANDLES missing ${tok}`);
  }
});

console.log('end-to-end: a simulated enrichment batch is rejected, not written');
t('merge-pastor-enrichments.js --social and pastor_name paths reject the known artifacts', () => {
  const os = require('os');
  const { execFileSync } = require('child_process');
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'chplace-guard-test-'));
  const churchesPath = path.join(tmp, 'churches.json');
  const db = {
    meta: {}, rubric: [], total_churches: 1, directory_version: 1, directory_updated: '2026-01-01',
    churches: [{
      id: 'test-church-guard', slug: 'test-church-guard', name: 'Test Church Guard',
      website: 'https://example.org', state: 'VA',
    }],
  };
  fs.writeFileSync(churchesPath, JSON.stringify(db, null, 2));
  const enriched = [{
    id: 'test-church-guard',
    website_status: '200',
    pastor_name: 'Ben Tompson',
    pastor_source_url: 'https://example.org/leadership',
    other_pastors: [{ name: 'Jon Sparing', role: 'Associate Pastor' }],
    facebook: 'https://www.facebook.com/2008',
    youtube: 'https://www.youtube.com/user/wix',
    instagram: 'https://www.instagram.com/explore',
  }];
  const enrichedPath = path.join(tmp, 'enriched.json');
  fs.writeFileSync(enrichedPath, JSON.stringify(enriched));
  execFileSync('node', [path.join(repo, 'scripts/merge-pastor-enrichments.js'), '--input', enrichedPath], {
    env: { ...process.env, MERGE_CHURCHES_PATH: churchesPath },
    stdio: 'pipe',
  });
  const after = JSON.parse(fs.readFileSync(churchesPath, 'utf8')).churches[0];
  assert.notStrictEqual(after.pastor, 'Ben Tompson', 'template pastor name must not be written');
  assert.ok(!after.pastors, 'template roster entry must not be written');
  assert.ok(!after.facebook, 'placeholder facebook must not be written');
  assert.ok(!after.youtube, 'placeholder youtube must not be written');
  assert.ok(!after.instagram, 'placeholder instagram must not be written');
  fs.rmSync(tmp, { recursive: true, force: true });
});

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
