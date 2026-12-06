/* Daily-reading auto-scroll. Slow, Steady, Brisk, March.
   Word, Line, and Page follow the spoken word when a word-time file exists.
   No clock-guess highlight. A finger or wheel pauses the walk.

   Reusable beyond the readings (2026-11-20, first used on the deep verse
   studies). A page opts in with:
     [data-read-follow] + id   a follow root, like a section.watch; its id keys
                               the words file ({"watches": {id: [{t, w}]}})
     [data-no-follow]          text inside is not wrapped or followed
     meta read-follow-words    URL of the words file (readings derive it from
                               the date in the path)
     meta read-follow-docks=bottom   docks sit at the bottom, clear of the
                               sticky top nav; a .read-follow-host element (made
                               by follow-player.js) holds Word/Line/Page
     [data-read-scroll-anchor] the Scroll bar goes after this element
     [data-follow-ui]          touches here do not pause the page follow
   The readings pages use none of these, so they behave exactly as before. */
(function () {
  if (window.__readScrollLoaded) return;
  window.__readScrollLoaded = true;
  var ROOTS = "section.watch, [data-read-follow]";
  if (!document.querySelector(ROOTS)) return;
  var docksMeta = document.querySelector('meta[name="read-follow-docks"]');
  if (docksMeta && docksMeta.content === "bottom") document.documentElement.classList.add("read-docks-bottom");

  if (!document.getElementById("read-scroll-css")) {
    var style = document.createElement("style");
    style.id = "read-scroll-css";
    style.textContent = [
      ".read-scroll-bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:0 0 16px;position:relative;z-index:25;background:#000;padding:8px 0}",
      "html.read-scroll-on .read-scroll-bar{position:absolute;width:1px;height:1px;margin:0;padding:0;overflow:hidden;clip:rect(0 0 0 0);opacity:0;pointer-events:none}",
      ".read-scroll-dock{display:none;position:fixed;top:max(8px,env(safe-area-inset-top));right:10px;z-index:40;gap:6px;align-items:center}",
      "html.read-scroll-on .read-scroll-dock{display:flex}",
      ".read-scroll-slower,.read-scroll-faster,.read-scroll-stop{min-height:36px;min-width:36px;padding:6px 10px;border-radius:999px;border:1px solid #D4AF37;background:#111;color:#D4AF37;font-family:Inter,system-ui,sans-serif;font-size:.85rem;font-weight:700}",
      ".read-scroll-dock-name{color:#D4AF37;font-size:.75rem;font-weight:700;min-width:52px;text-align:center}",
      ".read-scroll-toggle,.read-scroll-follow{appearance:none;-webkit-appearance:none;min-height:44px;padding:8px 14px;border-radius:999px;border:1px solid #333;background:#111;color:#888;font-family:Inter,system-ui,sans-serif;font-size:.85rem;font-weight:600}",
      ".read-scroll-toggle.is-on,.read-scroll-follow.is-on{background:#D4AF37;color:#000;border-color:#D4AF37}",
      ".read-scroll-speed{display:flex;flex-direction:column;gap:4px;min-width:180px;flex:1 1 180px;color:#888;font-size:.75rem}",
      ".read-scroll-speed-name{color:#D4AF37;font-weight:700;font-size:.85rem}",
      ".read-scroll-speed input{width:100%;accent-color:#D4AF37;min-height:44px}",
      ".read-scroll-ticks{display:flex;justify-content:space-between;color:#888}",
      ".watch-word.is-hot{background:#D4AF37;color:#000;border-radius:3px}",
      ".read-word-line{display:none;position:absolute;height:2px;background:#D4AF37;pointer-events:none;z-index:26}",
      "html.read-line-on .read-word-line.is-live{display:block}",
      ".read-follow-dock{display:flex;position:fixed;top:max(8px,env(safe-area-inset-top));left:10px;z-index:40;gap:6px}",
      ".read-follow-word,.read-follow-line,.read-follow-screen{min-height:32px;padding:4px 8px;border-radius:999px;border:1px solid #333;background:#111;color:#888;font-family:Inter,system-ui,sans-serif;font-size:.72rem;font-weight:700}",
      ".read-follow-word.is-on,.read-follow-line.is-on,.read-follow-screen.is-on{background:#D4AF37;color:#000;border-color:#D4AF37}",
      "@media (prefers-reduced-motion:reduce){.read-scroll-bar{display:none}}",
      /* Bottom docks (meta read-follow-docks=bottom): never under the top nav. */
      "html.read-docks-bottom .read-scroll-dock{top:auto;bottom:calc(84px + env(safe-area-inset-bottom))}",
      ".read-follow-host .read-follow-dock{position:static;top:auto;left:auto}",
      /* Top docks float over the page's first line (the back link) on phones and
         narrow windows, so give them their own band. The stuck watch tabs drop
         below the dock where they stay pinned (above 820px; below it site-nav
         slides them away on scroll). Filming issue 6, 2026-12-06. */
      "@media (max-width:1100px){html.read-follow-top body{padding-top:calc(36px + env(safe-area-inset-top))}}",
      "@media (min-width:821px) and (max-width:1100px){html.read-follow-top .watch-tabs{top:calc(44px + env(safe-area-inset-top))}}",
      /* Under 375px the speed dock (top right) runs into Word/Line/Page (top
         left); drop its Steady/Brisk name there, the - and + still work. */
      "@media (max-width:374px){html.read-follow-top .read-scroll-dock-name{display:none}}",
      /* Light mode (pages with body.light-mode; the readings pages have none). */
      "body.light-mode .read-scroll-bar{background:transparent}",
      "body.light-mode .read-scroll-toggle,body.light-mode .read-scroll-follow,body.light-mode .read-follow-word,body.light-mode .read-follow-line,body.light-mode .read-follow-screen,body.light-mode .read-scroll-slower,body.light-mode .read-scroll-faster,body.light-mode .read-scroll-stop{background:#FBF6EA;color:#5c4a1e;border-color:#cdbf9a}",
      "body.light-mode .read-scroll-toggle.is-on,body.light-mode .read-scroll-follow.is-on,body.light-mode .read-follow-word.is-on,body.light-mode .read-follow-line.is-on,body.light-mode .read-follow-screen.is-on{background:#D4AF37;color:#000;border-color:#b8962a}",
      "body.light-mode .read-scroll-speed,body.light-mode .read-scroll-ticks{color:#6b6355}",
      "body.light-mode .read-scroll-speed-name,body.light-mode .read-scroll-dock-name{color:#8a6a1a}",
      "body.light-mode .read-word-line{background:#8a6a1a}"
    ].join("");
    document.head.appendChild(style);
  }

  var KEY = "moop-read-scroll-v1";
  var SPEEDS = [
    { id: "slow", label: "Slow", px: 22 },
    { id: "steady", label: "Steady", px: 42 },
    { id: "brisk", label: "Brisk", px: 72 },
    { id: "march", label: "March", px: 110 }
  ];
  var REDUCE = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function speedIndex(id) {
    for (var i = 0; i < SPEEDS.length; i++) if (SPEEDS[i].id === id) return i;
    return 1;
  }
  function readPref() {
    try {
      var raw = JSON.parse(localStorage.getItem(KEY) || "{}");
      var speed = speedIndex(raw.speed) >= 0 && SPEEDS.some(function (s) { return s.id === raw.speed; }) ? raw.speed : "steady";
      return { on: !!raw.on, speed: speed, word: raw.word !== false, line: raw.line !== false, screen: raw.screen !== false };
    } catch (e) {
      return { on: false, speed: "steady", word: true, line: true, screen: true };
    }
  }
  function writePref(p) {
    try { localStorage.setItem(KEY, JSON.stringify(p)); } catch (e) {}
  }

  var pref = readPref();
  if (REDUCE) pref.on = false;
  var pendingPx = 0;
  var raf = 0;
  var last = 0;
  var userHoldUntil = 0;
  var words = [];
  var marks = null;
  var aligned = {};

  var bar = document.createElement("div");
  bar.className = "read-scroll-bar";
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", "Auto scroll");
  bar.innerHTML =
    '<button type="button" class="read-scroll-toggle" aria-pressed="false">Scroll</button>' +
    '<label class="read-scroll-speed" hidden>Speed <span class="read-scroll-speed-name">Steady</span>' +
    '<input type="range" min="0" max="3" step="1" value="1" aria-label="Scroll speed" aria-valuemin="0" aria-valuemax="3" aria-valuetext="Steady">' +
    '<span class="read-scroll-ticks"><span>Slow</span><span>Steady</span><span>Brisk</span><span>March</span></span></label>' +
    '<button type="button" class="read-scroll-follow" aria-pressed="true" hidden>Follow voice</button>';
  var copyBar = document.querySelector(".copy-bar, [data-read-scroll-anchor]");
  if (copyBar) copyBar.insertAdjacentElement("afterend", bar);
  else {
    var box = document.querySelector(".container") || document.body;
    box.insertBefore(bar, box.firstChild);
  }

  var toggle = bar.querySelector(".read-scroll-toggle");
  var speedLabel = bar.querySelector(".read-scroll-speed");
  var slider = speedLabel.querySelector("input");
  var speedName = bar.querySelector(".read-scroll-speed-name");
  var followBtn = bar.querySelector(".read-scroll-follow");
  var dock = document.createElement("div");
  dock.className = "read-scroll-dock";
  dock.innerHTML = '<button type="button" class="read-scroll-slower" aria-label="Slower">\u2212</button><span class="read-scroll-dock-name">Steady</span><button type="button" class="read-scroll-faster" aria-label="Faster">+</button><button type="button" class="read-scroll-stop">Stop</button>';
  document.body.appendChild(dock);
  var slowerBtn = dock.querySelector(".read-scroll-slower");
  var fasterBtn = dock.querySelector(".read-scroll-faster");
  var dockName = dock.querySelector(".read-scroll-dock-name");
  var stopBtn = dock.querySelector(".read-scroll-stop");
  var followDock = document.createElement("div");
  followDock.className = "read-follow-dock";
  followDock.innerHTML = '<button type="button" class="read-follow-word">Word</button><button type="button" class="read-follow-line">Line</button><button type="button" class="read-follow-screen">Page</button>';
  var followHost = document.querySelector(".read-follow-host");
  (followHost || document.body).appendChild(followDock);
  if (!followHost) document.documentElement.classList.add("read-follow-top");
  /* Sentence underline: one 2px rule per wrapped line of the spoken sentence.
     Pool of divs anchored to the document, not the window, so a rule rides with
     its text while the page scrolls. A fixed rule stays put between audio ticks
     and the text slides up through it, which reads as a strikethrough.
     Unused ones stay hidden. (Principal, 2026-10-30: highlight the word,
     underline the sentence.) */
  var linePool = [];
  var followRaf = 0;
  var followLast = 0;
  function lineAt(i) {
    while (linePool.length <= i) {
      var el = document.createElement("div");
      el.className = "read-word-line";
      el.setAttribute("aria-hidden", "true");
      document.body.appendChild(el);
      linePool.push(el);
    }
    return linePool[i];
  }

  function guideY() {
    var tabs = document.querySelector(".watch-tabs");
    var floor = tabs ? tabs.getBoundingClientRect().bottom + 36 : 140;
    return Math.max(floor + 48, Math.round(window.innerHeight * 0.46));
  }
  function activeSection() {
    var hash = (location.hash || "").replace("#", "");
    if (hash && hash !== "all") {
      var hashed = document.getElementById(hash);
      if (hashed) return hashed;
    }
    var sections = Array.prototype.slice.call(document.querySelectorAll(ROOTS));
    var mark = window.innerHeight * 0.28;
    var best = sections[0];
    sections.forEach(function (s) {
      var r = s.getBoundingClientRect();
      if (r.top < mark && r.bottom > 80) best = s;
    });
    return best;
  }

  function wrapWords(root) {
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: function (node) {
        if (!node.nodeValue || !node.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
        var p = node.parentElement;
        /* .audio-slot: the "🎙️ Audio — Third Watch — …" caption is never spoken; wrapping
           it put 10 unspoken spans between the opener and the reference, so the
           spoken book name needed a confirm it could not get (PJG-1124-REF). */
        if (!p || p.closest("button, audio, script, style, .read-scroll-bar, .audio-speed, .audio-slot, [data-no-follow]")) return NodeFilter.FILTER_REJECT;
        if (p.classList && p.classList.contains("watch-word")) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    var nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach(function (node) {
      var frag = document.createDocumentFragment();
      node.nodeValue.split(/(\s+)/).forEach(function (part) {
        if (!part) return;
        if (!part.trim()) {
          frag.appendChild(document.createTextNode(part));
          return;
        }
        var span = document.createElement("span");
        span.className = "watch-word";
        span.textContent = part;
        frag.appendChild(span);
        words.push(span);
        span.__block = blockOf(node.parentElement);
      });
      node.parentNode.replaceChild(frag, node);
    });
  }
  function blockOf(el) {
    while (el && el !== document.body) {
      var d = window.getComputedStyle(el).display;
      if (d === "block" || d === "list-item" || d === "table-cell" || d === "flex") return el;
      el = el.parentElement;
    }
    return document.body;
  }
  Array.prototype.forEach.call(document.querySelectorAll(ROOTS), wrapWords);

  /* Group word spans into sentences: a sentence ends at a word that closes with
     . ! ? (plus any trailing quote/bracket) or at a block boundary (heading,
     paragraph, list item). Each span gets __sent = [firstIndex, lastIndex]. */
  (function groupSentences() {
    var start = 0;
    for (var i = 0; i < words.length; i++) {
      var txt = words[i].textContent;
      var ends = /[.!?][\"'”’)\]]*$/.test(txt) && !/^[0-9]+[.:]$/.test(txt) && !/^[A-Za-z]\.$/.test(txt);
      var nextBlock = i + 1 < words.length ? words[i + 1].__block : null;
      if (ends || nextBlock !== words[i].__block || i === words.length - 1) {
        for (var k = start; k <= i; k++) words[k].__sent = [start, i];
        start = i + 1;
      }
    }
  })();

  function norm(s) {
    return String(s || "").toLowerCase().replace(/[’']/g, "").replace(/[^a-z0-9]/g, "");
  }
  function clearHot() {
    Array.prototype.forEach.call(document.querySelectorAll(".watch-word.is-hot"), function (el) {
      el.classList.remove("is-hot");
    });
  }
  function hideLine() {
    document.documentElement.classList.remove("read-line-on");
    linePool.forEach(function (el) { el.classList.remove("is-live"); });
  }
  function playingAudio() {
    return Array.prototype.slice.call(document.querySelectorAll("audio")).find(function (a) {
      return !a.paused && !a.ended && a.currentTime > 0;
    }) || null;
  }
  /* Forward aligner. A match that skips ahead of the cursor must be confirmed
     by the next spoken word landing within three spans of it, or it is a
     false jump (2026-10-30: "wisdom"/"friends" repeats threw a whole watch
     off for 100+ s). After six straight misses the window widens to 60 and
     accepts an unconfirmed match so the follow can re-find its place. */
  function alignSection(section, spoken) {
    var spans = words.filter(function (w) { return section.contains(w); });
    var keys = spans.map(function (s) { return norm(s.textContent); });
    var el = [];
    (spoken || []).forEach(function (sp) {
      var k = norm(sp.w);
      /* Skip bare numbers: whisper says the reference as "2," "1-10)" while the
         page prints "2:1-10", so a number never matches and it blocked the
         confirm on the book name (Principal 2026-11-24: "Ephesians 2:1-10" was
         never lit on any watch). */
      if (k.length >= 3 && !/^[0-9]+$/.test(k)) el.push({ t: sp.t, k: k });
    });
    var si = 0;
    var miss = 0;
    var pairs = [];
    for (var i = 0; i < el.length; i++) {
      var target = el[i].k;
      /* Confirm against the next three spoken words, not just one: the narrator
         says "Ephesians 5, 1 through 14," and "through" is not on the page, so a
         one-word confirm left the reference dark (PJG-1124-REF). Only within
         three spans of the cursor: a far match confirmed by any of three common
         words ("the", "and") is a false jump and sank a whole watch in test. */
      var nexts = el.slice(i + 1, i + 4).map(function (e) { return e.k; });
      var next = nexts.length ? nexts[0] : null;
      /* After 20 straight misses (a stretch the transcript dropped or the page
         holds unspoken text) look up to 300 spans ahead, but only take a
         confirmed match that far out. */
      var win = miss >= 20 ? 300 : miss >= 6 ? 60 : 18;
      var limit = Math.min(keys.length, si + win);
      var found = -1;
      var loose = -1;
      for (var j = si; j < limit; j++) {
        if (keys[j] !== target) continue;
        if (j === si) { found = j; break; }
        var ok = false;
        if (next) {
          for (var c = j + 1; c < Math.min(keys.length, j + 4); c++) if (keys[c] === next || (j - si <= 3 && nexts.indexOf(keys[c]) >= 0)) { ok = true; break; }
        }
        if (ok) { found = j; break; }
        if (loose < 0 && j - si < 60) loose = j;
      }
      if (found < 0 && miss >= 6 && loose >= 0) found = loose;
      if (found >= 0) {
        pairs.push({ t: el[i].t, el: spans[found] });
        si = found + 1;
        miss = 0;
      } else {
        miss++;
      }
    }
    aligned[section.id] = pairs;
  }
  function alignAll() {
    if (!marks || !marks.watches) return;
    Array.prototype.forEach.call(document.querySelectorAll(ROOTS), function (section) {
      alignSection(section, marks.watches[section.id] || []);
    });
  }
  function spokenEl(section, time) {
    var pairs = aligned[section.id];
    if (!pairs || !pairs.length) return null;
    var best = null;
    for (var i = 0; i < pairs.length; i++) {
      if (pairs[i].t <= time + 0.08) best = pairs[i];
      else break;
    }
    return best ? best.el : null;
  }
  /* Underline the whole sentence that holds the spoken word: one rule per
     visual line the sentence occupies, from its first word to its last. */
  function placeLine(el) {
    if (!pref.line || !el) { hideLine(); return; }
    var sent = el.__sent || null;
    var first = sent ? words[sent[0]] : el;
    var last = sent ? words[sent[1]] : el;
    var range = document.createRange();
    range.setStartBefore(first);
    range.setEndAfter(last);
    var rects = Array.prototype.slice.call(range.getClientRects());
    var rows = [];
    rects.forEach(function (r) {
      if (r.width < 2 || r.height < 2) return;
      var row = null;
      for (var i = 0; i < rows.length; i++) {
        if (Math.abs(rows[i].bottom - r.bottom) < 4) { row = rows[i]; break; }
      }
      if (row) {
        row.left = Math.min(row.left, r.left);
        row.right = Math.max(row.right, r.right);
      } else {
        rows.push({ left: r.left, right: r.right, bottom: r.bottom });
      }
    });
    if (!rows.length) {
      var rect = el.getBoundingClientRect();
      rows.push({ left: rect.left, right: rect.right, bottom: rect.bottom });
    }
    rows.forEach(function (row, i) {
      var ln = lineAt(i);
      var left = Math.max(8, row.left);
      var top = Math.round(row.bottom - 1 + window.scrollY);
      var held = parseFloat(ln.style.top);
      ln.style.left = left + window.scrollX + "px";
      ln.style.width = Math.max(8, row.right - left) + "px";
      /* Rounding can flip a pixel between measures. Move only on a real change. */
      if (!ln.classList.contains("is-live") || isNaN(held) || Math.abs(held - top) > 1) ln.style.top = top + "px";
      ln.classList.add("is-live");
    });
    for (var k = rows.length; k < linePool.length; k++) linePool[k].classList.remove("is-live");
    document.documentElement.classList.add("read-line-on");
  }
  function followVoice() {
    var audio = playingAudio();
    document.documentElement.classList.toggle("read-audio-on", !!audio);
    if (!audio) { clearHot(); hideLine(); return false; }
    var section = audio.closest(ROOTS);
    if (!section) return false;
    var el = spokenEl(section, audio.currentTime);
    if (!el) { clearHot(); hideLine(); return false; }
    clearHot();
    if (pref.word) el.classList.add("is-hot");
    if (pref.line) placeLine(el);
    else hideLine();
    /* Scroll lives in followTick, not here. timeupdate fires in bursts,
       and a snap on each burst is what made the page jump. */
    ensureFollow();
    return true;
  }
  /* Teleprompter scroll (Principal 2026-11-05: "smooth like the guitar tab
     app"). Each visual line gets a keyframe: the time its first spoken word
     starts and its page position. The target slides between keyframes at a
     steady rate, so the page moves continuously instead of waiting for a gap
     and then catching up. Keyframes rebuild when the layout changes. */
  var lineKeys = {};
  var followY = null;
  function layoutKey() {
    return window.innerWidth + "x" + document.documentElement.scrollHeight;
  }
  function keyframesFor(section) {
    var cached = lineKeys[section.id];
    var lk = layoutKey();
    if (cached && cached.lk === lk) return cached.frames;
    var frames = [];
    (aligned[section.id] || []).forEach(function (pair) {
      var y = pair.el.getBoundingClientRect().top + window.scrollY;
      var last = frames[frames.length - 1];
      if (!last || Math.abs(y - last.y) > 4) frames.push({ t: pair.t, y: y });
    });
    lineKeys[section.id] = { lk: lk, frames: frames };
    return frames;
  }
  function targetY(section, time) {
    var f = keyframesFor(section);
    if (!f.length) return null;
    if (time <= f[0].t) return f[0].y;
    for (var i = 0; i < f.length - 1; i++) {
      if (time < f[i + 1].t) {
        var span = f[i + 1].t - f[i].t;
        var k = span > 0 ? (time - f[i].t) / span : 1;
        return f[i].y + (f[i + 1].y - f[i].y) * k;
      }
    }
    return f[f.length - 1].y;
  }
  function followStep(now, prev) {
    if (!pref.screen || now < userHoldUntil) { followY = null; return; }
    var audio = playingAudio();
    var section = audio && audio.closest(ROOTS);
    if (!section) return;
    var y = targetY(section, audio.currentTime);
    if (y === null) return;
    var want = Math.max(0, y - guideY());
    /* Keep our own fractional position so slow motion is not lost to whole-pixel
       rounding; resync if anything else moved the page. */
    if (followY === null || Math.abs(window.scrollY - followY) > 3) followY = window.scrollY;
    var gap = want - followY;
    if (Math.abs(gap) > window.innerHeight) {
      followY = want; /* seek or tab change: go straight there */
    } else {
      var dt = prev ? Math.min(48, Math.max(8, now - prev)) : 16;
      followY += gap * (1 - Math.pow(0.9, dt / 16));
    }
    window.scrollTo({ left: window.scrollX, top: followY, behavior: "instant" });
  }
  function followTick(now) {
    var prev = followLast;
    followLast = now;
    var audio = playingAudio();
    if (!audio || !pref.screen) {
      followRaf = 0;
      followLast = 0;
      return;
    }
    followStep(now, prev);
    followRaf = requestAnimationFrame(followTick);
  }
  function ensureFollow() {
    if (followRaf || !pref.screen || !playingAudio()) return;
    followRaf = requestAnimationFrame(followTick);
  }
  function currentSpeed() {
    return SPEEDS[speedIndex(pref.speed)] || SPEEDS[1];
  }
  function tick(now) {
    if (!pref.on) return;
    if (!last) last = now;
    var dt = Math.min(64, Math.max(0, now - last));
    last = now;
    var audio = playingAudio();
    followVoice();
    if (audio && pref.screen) {
      raf = requestAnimationFrame(tick);
      return;
    }
    if (now > userHoldUntil) {
      var max = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
      pendingPx += (currentSpeed().px * dt) / 1000;
      if (window.scrollY < max - 2 && pendingPx >= 1) {
        var step = Math.floor(pendingPx);
        pendingPx -= step;
        window.scrollBy(0, step);
      } else if (window.scrollY >= max - 2 && max > 40) {
        stop(false);
        return;
      }
    }
    raf = requestAnimationFrame(tick);
  }
  function paint() {
    var speed = currentSpeed();
    var idx = speedIndex(speed.id);
    toggle.setAttribute("aria-pressed", pref.on ? "true" : "false");
    toggle.classList.toggle("is-on", pref.on);
    toggle.textContent = pref.on ? "Scrolling" : "Scroll";
    speedLabel.hidden = !pref.on;
    followBtn.hidden = true;
    ["word", "line", "screen"].forEach(function (key) {
      var btn = followDock.querySelector(".read-follow-" + key);
      btn.classList.toggle("is-on", !!pref[key]);
      btn.setAttribute("aria-pressed", pref[key] ? "true" : "false");
    });
    slider.value = String(idx);
    slider.setAttribute("aria-valuenow", String(idx));
    slider.setAttribute("aria-valuetext", speed.label);
    speedName.textContent = speed.label;
    dockName.textContent = speed.label;
    document.documentElement.classList.toggle("read-scroll-on", pref.on);
    if (!pref.line) hideLine();
  }
  function start() {
    pref.on = true;
    writePref(pref);
    paint();
    last = 0;
    pendingPx = 0;
    cancelAnimationFrame(raf);
    raf = requestAnimationFrame(tick);
  }
  function stop(clear) {
    pref.on = false;
    writePref(pref);
    cancelAnimationFrame(raf);
    if (clear !== false) clearHot();
    paint();
  }

  toggle.addEventListener("click", function () {
    if (pref.on) stop(true);
    else start();
  });
  stopBtn.addEventListener("click", function (ev) {
    ev.stopPropagation();
    stop(true);
  });
  function bump(dir) {
    var i = Math.max(0, Math.min(SPEEDS.length - 1, speedIndex(pref.speed) + dir));
    pref.speed = SPEEDS[i].id;
    last = 0;
    pendingPx = 0;
    writePref(pref);
    paint();
  }
  slowerBtn.addEventListener("click", function (ev) { ev.stopPropagation(); bump(-1); });
  fasterBtn.addEventListener("click", function (ev) { ev.stopPropagation(); bump(1); });
  slider.addEventListener("input", function () {
    pref.speed = SPEEDS[Number(slider.value) || 0].id;
    last = 0;
    pendingPx = 0;
    writePref(pref);
    paint();
  });
  ["word", "line", "screen"].forEach(function (key) {
    followDock.querySelector(".read-follow-" + key).addEventListener("click", function (ev) {
      ev.stopPropagation();
      pref[key] = !pref[key];
      writePref(pref);
      if (!pref.word) clearHot();
      if (!pref.line) hideLine();
      paint();
      followVoice();
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll("audio"), function (audio) {
    ["timeupdate", "play", "seeked"].forEach(function (name) {
      audio.addEventListener(name, followVoice);
    });
    ["pause", "ended"].forEach(function (name) {
      audio.addEventListener(name, function () {
        if (!playingAudio()) { clearHot(); hideLine(); document.documentElement.classList.remove("read-audio-on"); }
      });
    });
  });
  var wordsMeta = document.querySelector('meta[name="read-follow-words"]');
  var day = (location.pathname || "").match(/(\d{4}-\d{2}-\d{2})/);
  var wordsUrl = wordsMeta && wordsMeta.content ? wordsMeta.content : day ? "/assets/readings/" + day[1] + "-words.json" : "";
  if (wordsUrl) {
    fetch(wordsUrl)
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) { marks = data; alignAll(); })
      .catch(function () {});
  }
  ["wheel", "touchstart"].forEach(function (name) {
    window.addEventListener(name, function (ev) {
      if (ev.target && ev.target.closest && ev.target.closest(".read-scroll-dock, .read-scroll-bar, [data-follow-ui]")) return;
      userHoldUntil = performance.now() + 2500;
    }, { passive: true });
  });

  paint();
  window.__readScroll = {
    start: start,
    stop: stop,
    words: words.length,
    setIndex: function (i) {
      pref.speed = SPEEDS[i].id;
      last = 0;
      pendingPx = 0;
      writePref(pref);
      paint();
    },
    spokenAt: function (sectionId, time) {
      var section = document.getElementById(sectionId);
      var el = section ? spokenEl(section, time) : null;
      return el ? el.textContent : "";
    },
    alignedCount: function (sectionId) { return (aligned[sectionId] || []).length; },
    sentenceAt: function (sectionId, time) {
      var section = document.getElementById(sectionId);
      var el = section ? spokenEl(section, time) : null;
      if (!el) return null;
      var s = el.__sent || null;
      placeLine(el);
      return {
        word: el.textContent,
        sentence: s ? words.slice(s[0], s[1] + 1).map(function (w) { return w.textContent; }).join(" ") : el.textContent,
        rules: linePool.filter(function (l) { return l.classList.contains("is-live"); }).length
      };
    },
    tickFor: function (ms) {
      var startY = window.scrollY;
      var t0 = performance.now();
      var now = t0;
      while (now - t0 < ms) {
        now += 16;
        tick(now);
      }
      return { startY: startY, endY: window.scrollY, label: speedName.textContent };
    }
  };
})();
