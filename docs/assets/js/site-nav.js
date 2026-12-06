/* site-nav.js: the one shared site header for usmcmin.org, plus the mobile
 * hide-on-scroll for the sticky top bar.
 *
 * PART 1, the shared header (org-header, 2026-12-05, Principal option A).
 * One header on every page that loads this file (and on church, dictionary and
 * lexicon pages, which load it through moop-tools.js): brand mark and name,
 * then Home, Bible Tools, Churches, Citizen Scorecard (usmcmin.com),
 * Businesses (usmcmin.com), Connect, and More. Phones get a single Menu button.
 * Black band, gold shields, active page outlined in gold: the 2026-11-24
 * brand-band standard (assets/css/brand-band.css). No external fonts, scripts
 * or requests beyond the site's own shield icons.
 *
 * How it sits on a page, without touching the page's HTML:
 *  - If the page has its own top site bar (the first <nav> above the page
 *    title that links Home or carries several links), the header is built
 *    INSIDE that <nav>, and the nav's old links are hidden (not removed). The
 *    page's sticky rule, its own hide-on-scroll script and every
 *    document.querySelector('nav').offsetHeight lookup keep working.
 *    The page's dark/light toggle moves into the header; any other control in
 *    that bar (the Bible tool's language menu and text-size buttons) stays,
 *    in a slim row under the header.
 *  - If the page has no top site bar (daily reading pages: their first <nav>
 *    is the watch tabs), the header is put at the top of <body>, not sticky,
 *    and the page's own sub-navigation is left exactly as it was.
 *  - The header itself uses no <nav> element, so page scripts that look for
 *    the first <nav> still find the same element they always did.
 * Opt-out: <body data-site-header="off"> or <meta name="site-header" content="off">.
 *
 * PART 2, hide-on-scroll (unchanged since 2026-10-04, PJG-1004-NAV).
 * On MOBILE (viewport <= 820px) the sticky top nav (the first <nav> on the
 * page) slides up once you scroll past the top and comes back ONLY when you
 * return to the top. On desktop the nav never hides.
 * Opt-out: data-nav-reveal="scroll-up" on <body> or on the nav keeps the older
 * behaviour (hide on scroll-down, reveal on any scroll-up).
 *
 * Self-contained: injects its own CSS. Idempotent: safe to load twice.
 */
(function () {
  if (window.__usmSiteNav) return; window.__usmSiteNav = 1;

  /* ======================= PART 1: shared header ======================= */
  (function () {
    var body = document.body;
    if (!body || document.getElementById('usm-header')) return;
    if (body.getAttribute('data-site-header') === 'off') return;
    var meta = document.querySelector('meta[name="site-header"]');
    if (meta && /off/i.test(meta.content || '')) return;
    if (document.querySelector('meta[content*="MERGED-REDIRECT"]')) return; // dictionary redirect stubs
    try { if (window.self !== window.top) return; } catch (e) { return; }  // embedded copies

    var COM = 'https://usmcmin.com';
    var I = '/assets/icons/';
    var path = location.pathname.replace(/\/index\.html$/, '/');
    var section =
      path === '/' ? 'home'
      : /^\/(churches(\.html|-[a-z-]+\.html|\/)|near-me\.html|directory-[a-z-]+\.html)/.test(path) ? 'churches'
      : /^\/(connect|counseling-intake|mentoring-intake|serving-intake|purity-intake)\.html/.test(path) ? 'connect'
      : /^\/(bible|watchman|chronological|plan|bible-plan|memorize|lexicon|cross-references|atlas|gospel|proverbs|lbcf|lbcf-full|catechism|confessions|mbt|elevation|purpose)\.html/.test(path)
        || /^\/(readings|chapters|verse|dictionary|lexicon|lbcf|proverbs|confessions|bfm|memorize)\//.test(path) ? 'bible'
      : '';

    // [key, label, href, dark icon, light icon, domain hint]
    var MAIN = [
      ['home', 'Home', '/', 'shield-home-48.png', 'shield-home-48-lm.png', ''],
      ['bible', 'Bible Tools', '/bible.html', 'shield-bible-cross-48.png', 'shield-bible-cross-48-lm.png', ''],
      ['churches', 'Churches', '/churches.html', 'shield-church-48.png', 'shield-church-48-lm.png', 'usmcmin.org'],
      ['citizen', 'Citizen Scorecard', COM + '/citizen.html', 'shield-checklist-48.png', 'shield-checklist-48-lm.png', 'usmcmin.com'],
      ['business', 'Businesses', COM + '/fxbg/commerce/', 'shield-shop-48.png', 'shield-shop-48-lm.png', 'usmcmin.com'],
      ['connect', 'Connect', '/connect.html', 'shield-handshake.png', 'shield-handshake-lm.png', '']
    ];
    // Everything the old page bars linked to, so no destination is lost.
    var MORE = [
      ['Watchman Bible Plan', '/watchman.html'], ['Chronological 2026', '/chronological.html'],
      ['Bible Translation Engine', '/bible.html'], ['Memorize', '/memorize.html'],
      ['Lexicon', '/lexicon.html'], ['Cross-References', '/cross-references.html'],
      ['Dictionary', '/dictionary/index.html'], ['Atlas', '/atlas.html'],
      ['Worship', '/worship.html'], ['Assessments', '/assessments.html'],
      ['Blog', '/blog.html'], ['Resources', '/military-ministry-resources.html'],
      ['MOOP-Attended', '/moop-attended.html'], ['About', '/about.html'],
      ['U.S.M.C. Ministries', '/usmc-ministries.html']
    ];

    function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;'); }
    function icons(dk, lt) {
      return '<img class="usm-i usm-dk" src="' + I + dk + '" alt="" width="18" height="18">' +
             '<img class="usm-i usm-lt" src="' + I + lt + '" alt="" width="18" height="18">';
    }
    function mainLink(m, inPanel) {
      var on = m[0] === section;
      var ext = m[5] === 'usmcmin.com';
      return '<a class="usm-l' + (on ? ' usm-on' : '') + '" href="' + esc(m[2]) + '"' + (on ? ' aria-current="page"' : '') +
        (ext ? ' aria-label="' + esc(m[1]) + ' (on usmcmin.com)"' : '') + '>' + icons(m[3], m[4]) +
        '<span class="usm-t">' + esc(m[1]) + '</span>' +
        (inPanel && m[5] ? '<span class="usm-dom">' + m[5] + '</span>' : (!inPanel && ext ? '<span class="usm-dom usm-dom-s" aria-hidden="true">.com</span>' : '')) +
        '</a>';
    }

    var css = [
      // header shell: the brand-band standard (true black, #333 rule; cream in light mode)
      '#usm-header{position:relative;box-sizing:border-box;width:100%;flex:0 0 100%;background:#000;border-bottom:1px solid #333;font-family:Inter,system-ui,-apple-system,"Segoe UI",sans-serif;font-size:15px;line-height:1.2;text-align:left;z-index:1000;color:#e8e8e8}',
      '#usm-header *{box-sizing:border-box}',
      '#usm-header a::before,#usm-header a::after{content:none !important;display:none !important}',
      '#usm-header .usm-bar{display:flex;align-items:center;gap:10px;max-width:1480px;margin:0 auto;padding:8px 16px;min-height:60px}',
      '#usm-header a.usm-brand{display:inline-flex !important;align-items:center;gap:9px;flex:0 0 auto;min-width:0;margin:0 6px 0 0 !important;padding:4px 0 !important;border:0 !important;background:none !important;text-decoration:none !important;color:#D4AF37 !important;white-space:nowrap}',
      '#usm-header .usm-mark{width:28px !important;height:auto !important;flex:none;display:block;margin:0 !important}',
      '#usm-header .usm-name{font-family:"Playfair Display",Georgia,"Times New Roman",serif;font-weight:700;font-size:1.12rem;letter-spacing:.01em;overflow:hidden;text-overflow:ellipsis}',
      '#usm-header .usm-links{display:flex;align-items:center;gap:4px;flex:1 1 auto;justify-content:center;flex-wrap:nowrap;min-width:0}',
      '#usm-header .usm-links > *{flex:none}',
      '#usm-header a.usm-l{display:inline-flex !important;align-items:center;gap:7px;padding:7px 12px !important;margin:0 !important;border:1px solid transparent !important;border-radius:20px !important;background:none !important;color:#b8b8b8 !important;text-decoration:none !important;font:500 .9rem/1.2 Inter,system-ui,sans-serif !important;white-space:nowrap;transition:color .2s,border-color .2s;min-height:40px}',
      '#usm-header a.usm-l:hover,#usm-header a.usm-l:focus-visible{color:#D4AF37 !important;border-color:#333 !important}',
      '#usm-header a.usm-l.usm-on{color:#D4AF37 !important;border-color:#D4AF37 !important}',
      '#usm-header .usm-i{width:18px !important;height:18px !important;flex:none;margin:0 !important;vertical-align:middle;filter:none !important}',
      '#usm-header .usm-lt{display:none !important}',
      '#usm-header .usm-dom{font-size:.72rem;font-weight:500;color:#8a8a8a;letter-spacing:.02em}',
      '#usm-header .usm-dom-s{margin-left:-3px;padding:1px 5px;border:1px solid #333;border-radius:8px;font-size:.66rem}',
      '#usm-header button.usm-btn{display:inline-flex;align-items:center;gap:8px;height:44px;min-width:44px;padding:0 14px;margin:0;border:1px solid rgba(212,175,55,.6);border-radius:22px;background:transparent;color:#D4AF37;font:600 .9rem/1 Inter,system-ui,sans-serif;cursor:pointer;white-space:nowrap;-webkit-tap-highlight-color:transparent}',
      '#usm-header button.usm-btn:hover,#usm-header button.usm-btn[aria-expanded="true"]{background:rgba(212,175,55,.12);border-color:#D4AF37}',
      '#usm-header .usm-more-btn{height:40px !important;padding:0 12px !important;border-color:#333 !important;color:#b8b8b8 !important;font-weight:500 !important}',
      '#usm-header .usm-more-btn:hover,#usm-header .usm-more-btn[aria-expanded="true"]{color:#D4AF37 !important;border-color:#D4AF37 !important}',
      '#usm-header .usm-caret{display:inline-block;width:0;height:0;border-left:4px solid transparent;border-right:4px solid transparent;border-top:5px solid currentColor;transition:transform .15s}',
      '#usm-header [aria-expanded="true"] .usm-caret{transform:rotate(180deg)}',
      '#usm-header .usm-burger{position:relative;display:inline-block;width:16px;height:2px;background:currentColor;border-radius:1px}',
      '#usm-header .usm-burger::before,#usm-header .usm-burger::after{content:"" !important;display:block !important;position:absolute;left:0;width:16px;height:2px;background:currentColor;border-radius:1px;transition:transform .2s,top .2s}',
      '#usm-header .usm-burger::before{top:-5px}#usm-header .usm-burger::after{top:5px}',
      '#usm-header [aria-expanded="true"] .usm-burger{background:transparent}',
      '#usm-header [aria-expanded="true"] .usm-burger::before{top:0;transform:rotate(45deg)}',
      '#usm-header [aria-expanded="true"] .usm-burger::after{top:0;transform:rotate(-45deg)}',
      '#usm-header .usm-tools{display:flex;align-items:center;gap:8px;flex:none;margin-left:auto}',
      '#usm-header .usm-tools .bte-theme-toggle,#usm-header .usm-tools .theme-toggle{margin:0 !important;position:relative}',
      '#usm-header .usm-ptools .bte-theme-toggle,#usm-header .usm-ptools .theme-toggle{margin:0 0 0 auto !important;position:relative}',
      '#usm-header button.usm-menu-btn{display:none}',
      // panel: full menu on phones, the "More" list on desktop
      '#usm-header .usm-panel{position:absolute;left:0;right:0;top:100%;background:#000;border-bottom:1px solid #D4AF37;box-shadow:0 18px 40px rgba(0,0,0,.6);max-height:calc(100vh - 70px);max-height:calc(100dvh - 70px);overflow:auto;-webkit-overflow-scrolling:touch;padding:8px 16px 18px}',
      '#usm-header .usm-panel[hidden]{display:none !important}',
      '#usm-header .usm-pmain{display:flex;flex-direction:column;gap:2px;max-width:640px;margin:0 auto}',
      '#usm-header .usm-pmain a.usm-l{justify-content:flex-start;min-height:48px;border-radius:12px !important;font-size:1rem !important;padding:10px 12px !important}',
      '#usm-header .usm-pmain a.usm-l .usm-dom{margin-left:auto}',
      '#usm-header .usm-pmore{max-width:640px;margin:10px auto 0;border-top:1px solid #333;padding-top:10px}',
      '#usm-header .usm-ph{font:600 .72rem/1 Inter,system-ui,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:#8a8a8a;margin:4px 12px 8px}',
      '#usm-header .usm-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2px 8px}',
      '#usm-header .usm-grid a{display:flex !important;align-items:center;min-height:44px;padding:8px 12px !important;margin:0 !important;border:0 !important;border-radius:10px !important;background:none !important;color:#cfcfcf !important;text-decoration:none !important;font:500 .92rem/1.25 Inter,system-ui,sans-serif !important;white-space:normal !important;overflow-wrap:anywhere;min-width:0}',
      '#usm-header .usm-grid a:hover,#usm-header .usm-grid a:focus-visible{color:#D4AF37 !important;background:rgba(212,175,55,.08) !important}',
      '#usm-header .usm-ptools{display:none}',
      // desktop: "More" is a dropdown on the right
      '@media (min-width:1181px){#usm-header .usm-panel{left:auto;right:16px;width:460px;border:1px solid #D4AF37;border-radius:14px;top:calc(100% - 4px)}#usm-header .usm-pmain{display:none}#usm-header .usm-pmore{border:0;margin:0;padding-top:4px}}',
      // tablet and phone: one Menu button
      '@media (max-width:1180px){#usm-header .usm-links{display:none}#usm-header button.usm-menu-btn{display:inline-flex}}',
      '@media (min-width:1181px) and (max-width:1440px){#usm-header .usm-bar{gap:6px;padding:8px 12px}#usm-header a.usm-l{padding:7px 9px !important;gap:6px}#usm-header .usm-name{font-size:1.02rem}#usm-header .usm-dom-s{display:none}}',
      '@media (max-width:1180px){#usm-header a.usm-brand{flex:0 1 auto}}',
      '@media (max-width:520px){#usm-header .usm-bar{padding:6px 10px 6px 12px;gap:8px;min-height:56px}#usm-header .usm-name{font-size:1.02rem}#usm-header .usm-mark{width:26px !important}#usm-header .usm-menu-btn{padding:0 12px}#usm-header .usm-panel{padding:6px 10px 16px}}',
      // narrowest phones: the dark/light switch moves into the menu
      '@media (max-width:359px){#usm-header .usm-name{font-size:.95rem}#usm-header .usm-bar{gap:6px}#usm-header .usm-menu-btn{padding:0 10px;gap:6px}#usm-header .usm-ptools{display:flex;align-items:center;justify-content:space-between;max-width:640px;margin:4px auto 6px;padding:4px 12px 10px;border-bottom:1px solid #333;color:#8a8a8a;font-size:.85rem}}',
      // host <nav>: the page's own top bar, emptied of its links, carries the header
      'nav.usm-host{display:flex !important;flex-wrap:wrap !important;flex-direction:row !important;align-items:center !important;justify-content:center !important;gap:0 !important;padding:0 !important;margin:0 !important;height:auto !important;max-height:none !important;overflow:visible !important;background:#000 !important;border:0 !important;box-shadow:none !important}',
      'nav.usm-host > .usm-gone{display:none !important}',
      'nav.usm-host > .usm-tool{margin:6px 6px !important}',
      'nav.usm-host.usm-has-tools{padding-bottom:6px !important;border-bottom:1px solid #333 !important}',
      'nav.usm-host.usm-open.nav-hidden{transform:none !important}',
      '#usm-header-host{position:relative;z-index:1000}',
      // light mode (brand-band.css light palette)
      'body.light-mode #usm-header,body.light-mode #usm-header .usm-panel,body.light-mode nav.usm-host{background:#f5f3ef !important;color:#333}',
      'body.light-mode #usm-header{border-bottom-color:#d4d0c8}',
      'body.light-mode nav.usm-host.usm-has-tools{border-bottom-color:#d4d0c8 !important}',
      'body.light-mode #usm-header a.usm-brand{color:#765a06 !important}',
      'body.light-mode #usm-header a.usm-l{color:#555 !important}',
      'body.light-mode #usm-header a.usm-l:hover,body.light-mode #usm-header a.usm-l.usm-on{color:#765a06 !important;border-color:#B8960C !important}',
      'body.light-mode #usm-header .usm-dk{display:none !important}body.light-mode #usm-header .usm-lt{display:inline-block !important}',
      'body.light-mode #usm-header .usm-dom{color:#777}body.light-mode #usm-header .usm-dom-s{border-color:#d4d0c8}',
      'body.light-mode #usm-header button.usm-btn{color:#765a06;border-color:#B8960C}',
      'body.light-mode #usm-header .usm-more-btn{color:#555 !important;border-color:#d4d0c8 !important}',
      'body.light-mode #usm-header .usm-panel{border-color:#B8960C;box-shadow:0 18px 40px rgba(0,0,0,.18)}',
      'body.light-mode #usm-header .usm-pmore,body.light-mode #usm-header .usm-ptools{border-color:#d4d0c8}',
      'body.light-mode #usm-header .usm-grid a{color:#444 !important}',
      'body.light-mode #usm-header .usm-grid a:hover{color:#765a06 !important;background:rgba(184,150,12,.1) !important}',
      '@media print{#usm-header,#usm-header-host{display:none !important}nav.usm-host{display:none !important}}'
    ].join('\n');
    var st = document.createElement('style');
    st.id = 'usm-header-css';
    st.textContent = css;
    (document.head || document.documentElement).appendChild(st);

    /* ---- find the page's own top site bar ---- */
    function isSubNav(n) {
      var cls = ' ' + (n.className || '') + ' ';
      return n.getAttribute('role') === 'tablist' ||
        /breadcrumb/i.test(n.getAttribute('aria-label') || '') ||
        /\s(watch-tabs|post-nav|cpn-crumbs|breadcrumb|breadcrumbs|pagination|toc)\s/.test(cls);
    }
    var h1 = document.querySelector('h1');
    var host = null;
    var navs = document.querySelectorAll('nav');
    for (var i = 0; i < navs.length && i < 4; i++) {
      var n = navs[i];
      if (isSubNav(n)) continue;
      if (h1 && !(n.compareDocumentPosition(h1) & Node.DOCUMENT_POSITION_FOLLOWING)) break; // below the title
      var links = n.querySelectorAll('a[href]');
      var home = n.querySelector('a[href="/"],a[href="/index.html"],a[href="index.html"],a[href="../index.html"],a[href="./"],a[href="../"]');
      if (home || links.length >= 3) { host = n; break; }
    }

    /* ---- build ---- */
    var hd = document.createElement('div');
    hd.id = 'usm-header';
    hd.setAttribute('role', 'banner');
    hd.innerHTML =
      '<div class="usm-bar">' +
        '<a class="usm-brand" href="/" aria-label="U.S.M.C. Ministries, home">' +
          '<img class="usm-mark usm-dk" src="' + I + 'shield-cross.png" alt="" width="28" height="31">' +
          '<img class="usm-mark usm-lt" src="' + I + 'shield-cross-lm.png" alt="" width="28" height="31">' +
          '<span class="usm-name">U.S.M.C. Ministries</span></a>' +
        '<div class="usm-links" role="navigation" aria-label="Site">' +
          MAIN.map(function (m) { return mainLink(m, false); }).join('') +
          '<button type="button" class="usm-btn usm-more-btn" aria-expanded="false" aria-controls="usm-panel">More <span class="usm-caret" aria-hidden="true"></span></button>' +
        '</div>' +
        '<div class="usm-tools"></div>' +
        '<button type="button" class="usm-btn usm-menu-btn" aria-expanded="false" aria-controls="usm-panel"><span class="usm-burger" aria-hidden="true"></span><span class="usm-menu-t">Menu</span></button>' +
      '</div>' +
      '<div class="usm-panel" id="usm-panel" hidden>' +
        '<div class="usm-ptools"><span>Dark / bright</span></div>' +
        '<div class="usm-pmain" role="navigation" aria-label="Site menu">' + MAIN.map(function (m) { return mainLink(m, true); }).join('') + '</div>' +
        '<div class="usm-pmore"><div class="usm-ph">More from U.S.M.C. Ministries</div><div class="usm-grid">' +
          MORE.map(function (m) { return '<a href="' + esc(m[1]) + '">' + esc(m[0]) + '</a>'; }).join('') +
        '</div></div>' +
      '</div>';

    var toggle = null;
    if (host) {
      toggle = host.querySelector('.bte-theme-toggle, .theme-toggle, #themeToggle');
      var kids = [].slice.call(host.children), tools = 0;
      kids.forEach(function (c) {
        var tag = c.tagName;
        if (tag === 'STYLE' || tag === 'SCRIPT' || tag === 'TEMPLATE' || tag === 'LINK') return;
        if (c === toggle || c.contains(toggle)) { if (c !== toggle) c.classList.add('usm-gone'); return; }
        var cls = ' ' + (c.className || '') + ' ';
        // Keep only real controls (language menu, text size, search); links,
        // the old hamburger and decorative bits are hidden, never removed.
        var control = /^(BUTTON|SELECT|INPUT|TEXTAREA|FORM)$/.test(tag) ||
          c.querySelector('button,select,input,textarea,[role="button"],[role="listbox"]');
        var navToggle = /\s(hamburger|nav-toggle|menu-toggle|nav-brand|nav-links|site-icon)\s/.test(cls) ||
          (tag === 'BUTTON' && /menu/i.test((c.getAttribute('aria-label') || '') + c.textContent) && c.textContent.trim().length < 3);
        if (!control || navToggle) c.classList.add('usm-gone');
        else { c.classList.add('usm-tool'); tools++; }
      });
      host.classList.add('usm-host');
      if (tools) host.classList.add('usm-has-tools');
      host.insertBefore(hd, host.firstChild);
    } else {
      var wrap = document.createElement('div');
      wrap.id = 'usm-header-host';
      wrap.appendChild(hd);
      body.insertBefore(wrap, body.firstChild);
    }

    var toolsSlot = hd.querySelector('.usm-tools');
    var panelTools = hd.querySelector('.usm-ptools');
    if (toggle) {
      var mqNarrow = window.matchMedia('(max-width:359px)');
      var placeToggle = function () { (mqNarrow.matches ? panelTools : toolsSlot).appendChild(toggle); };
      placeToggle();
      if (mqNarrow.addEventListener) mqNarrow.addEventListener('change', placeToggle);
      else if (mqNarrow.addListener) mqNarrow.addListener(placeToggle);
    }

    /* ---- Menu / More ---- */
    var panel = hd.querySelector('#usm-panel');
    var btns = [].slice.call(hd.querySelectorAll('button[aria-controls="usm-panel"]'));
    var menuT = hd.querySelector('.usm-menu-t');
    function setOpen(open, from) {
      panel.hidden = !open;
      btns.forEach(function (b) { b.setAttribute('aria-expanded', String(open)); });
      if (menuT) menuT.textContent = open ? 'Close' : 'Menu';
      if (host) host.classList.toggle('usm-open', open);
      if (open && from) {
        var first = panel.querySelector('.usm-pmain a, .usm-grid a');
        if (from === 'key' && first) first.focus();
      }
    }
    btns.forEach(function (b) {
      b.addEventListener('click', function (e) { setOpen(panel.hidden, e.detail === 0 ? 'key' : 'click'); });
    });
    document.addEventListener('keydown', function (e) {
      if ((e.key === 'Escape' || e.key === 'Esc') && !panel.hidden) {
        setOpen(false);
        var vis = btns.filter(function (b) { return b.offsetParent !== null; })[0];
        if (vis) vis.focus();
      }
    });
    document.addEventListener('click', function (e) {
      if (!panel.hidden && !hd.contains(e.target)) setOpen(false);
    });
  })();

  /* ================== PART 2: hide-on-scroll (unchanged) ================== */
  // 1) CSS: add the slide transition + the hidden state. Each page's own
  //    `nav { position: sticky; top: 0 }` rule is untouched; we only append
  //    the transform bits, and .nav-hidden (element+class) wins on specificity.
  if (!document.getElementById('site-nav-hide-css')) {
    var css = 'nav{transition:transform .3s ease;will-change:transform}'
            + 'nav.nav-hidden{transform:translateY(-100%)}';
    var style = document.createElement('style');
    style.id = 'site-nav-hide-css';
    style.textContent = css;
    (document.head || document.documentElement).appendChild(style);
  }

  // 2) Behaviour.
  var nav = document.querySelector('nav');
  if (!nav) return;
  var OPT = 'data-nav-reveal';
  var revealOnScrollUp = (document.body && document.body.getAttribute(OPT) === 'scroll-up')
                      || nav.getAttribute(OPT) === 'scroll-up';
  var lastY = window.scrollY || window.pageYOffset || 0, ticking = false, THRESHOLD = 60;
  // Where the nav sits in normal flow: 0 for a top bar, lower for a nav below
  // a hero (e.g. the daily-readings watch tabs). Never hide above that line,
  // or the bar slides up over the content above it before it is even stuck.
  var navTop = 0;
  function measure() {
    var cs = getComputedStyle(nav).position, pos = nav.style.position, t = 0, el;
    if (cs === 'fixed') { navTop = 0; return; }
    if (cs === 'sticky') nav.style.position = 'static'; // same footprint, no shift
    for (el = nav; el; el = el.offsetParent) t += el.offsetTop;
    nav.style.position = pos;
    navTop = t;
  }
  function mobile() { return window.matchMedia('(max-width:820px)').matches; }
  function update() {
    var y = window.scrollY || window.pageYOffset || 0;
    ticking = false;
    if (!mobile() || y <= Math.max(THRESHOLD, navTop)) { nav.classList.remove('nav-hidden'); lastY = y; return; }
    if (!revealOnScrollUp) { nav.classList.add('nav-hidden'); lastY = y; return; }
    // Opt-out (old logic): hide on scroll-down, reveal on any scroll-up.
    if (y > lastY) { nav.classList.add('nav-hidden'); }
    else if (y < lastY) { nav.classList.remove('nav-hidden'); }
    lastY = y;
  }
  measure();
  window.addEventListener('load', measure);
  window.addEventListener('resize', measure);
  window.addEventListener('scroll', function () {
    if (!ticking) { window.requestAnimationFrame(update); ticking = true; }
  }, { passive: true });
})();
