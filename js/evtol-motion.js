/*! evtol-motion.js v1.1 — zero-dependency eVTOL animations for static sites
 *  bleu-canard éditions 2026 · Edmaster & Claudius
 *
 *  Put it in <head> (NOT defer/async, so the loader shows before the page paints):
 *    <script src="/js/evtol-motion.js" data-loader data-flight data-hud></script>
 *
 *  Opt-in features (attributes on the <script> tag):
 *    data-loader   → lift-off loading screen (rotors spin up, aircraft takes off, page revealed)
 *    data-flight   → aircraft flies a route across the page as you scroll, lands at the bottom
 *    data-hud      → small ALT / SPD readout tied to the scroll flight
 *    data-layer="behind" → fly behind your content instead of over it (shows only where there's no card background)
 *    data-accent="#d4a64a"  data-body="#e9eef5"  data-bg="#0b1220"  data-rotor="rgba(...)" → colours
 *    data-halo="#f4efe3" → thin light outline around the flying craft, so a dark craft stays readable
 *                           when it crosses a dark band or lands on the footer
 *    data-minwidth="900" → scroll flight only when the viewport is at least this wide (re-checked on resize)
 *    data-route="gutter" data-content="840" → fly in the page margin beside a centred content column of that
 *                           width (right gutter, left gutter on dir="rtl"), never across the text; hidden when
 *                           the gutter is too narrow for the aircraft
 *  Per element:
 *    <h2 data-evtol-drop>Vertiports</h2>  → a delivery drone flies in and drops the heading
 *    <figure class="hero-illo" data-craft><svg>…</svg></figure> → the scroll flight flies THIS drawing
 *                           (top view, nose into the direction of travel, .rot parts turning) instead of
 *                           the built-in side-view craft; .paper/.grid/.dim parts are stripped
 *
 *  Respects prefers-reduced-motion (everything off, content shown normally). No JS = content shown normally.
 */
(function () {
  'use strict';
  var script = document.currentScript || {};
  var ds = script.dataset || {};
  var has = function (k) { return ds[k] !== undefined && ds[k] !== 'false'; };
  var RM = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var root = document.documentElement;
  var C = {
    body: ds.body || '#e9eef5',
    accent: ds.accent || '#d4a64a',
    bg: ds.bg || '#0b1220',
    rotor: ds.rotor || 'rgba(170,215,255,.35)',
    halo: ds.halo || ''
  };
  var HALO = C.halo ? 'drop-shadow(0 0 1px ' + C.halo + ') drop-shadow(0 0 1px ' + C.halo + ') drop-shadow(0 0 1.5px ' + C.halo + ') ' : '';

  /* ---------- Aircraft art (original lift + cruise tilt-rotor, side view, faces right) ---------- */
  function evtol() {
    return '<svg class="evm-craft" viewBox="0 0 120 56" aria-hidden="true" focusable="false">' +
      '<path d="M44 38v5M84 38v5" stroke="' + C.body + '" stroke-width="1.6" stroke-linecap="round" opacity=".8"/>' +
      '<circle cx="44" cy="45" r="2.6" fill="#1b2435" stroke="' + C.body + '" stroke-width="1"/>' +
      '<circle cx="84" cy="45" r="2.6" fill="#1b2435" stroke="' + C.body + '" stroke-width="1"/>' +
      '<path d="M30 30L14 14h7l19 14z" fill="' + C.body + '"/>' +
      '<circle class="evm-blink" cx="15.5" cy="14" r="1.4" fill="#ff4d4d"/>' +
      '<path d="M30 28q2-4 16-4l40 .5q17 1.5 22 7.5-5 6-18 7H40q-10 0-12-5z" fill="' + C.body + '"/>' +
      '<path d="M86 26.5q13 1 18 5H88z" fill="#7fb8ff" opacity=".85"/>' +
      '<path d="M44 34.5h50" stroke="' + C.accent + '" stroke-width="1.6" stroke-linecap="round"/>' +
      '<rect x="50" y="22" width="32" height="3" rx="1.5" fill="' + C.body + '"/>' +
      /* rear lift rotor (fixed) */
      '<rect x="52.5" y="15" width="2" height="8" fill="' + C.body + '"/>' +
      '<ellipse cx="53.5" cy="14.5" rx="13" ry="1.8" fill="' + C.rotor + '"/>' +
      '<rect class="evm-blade" x="40.5" y="13.8" width="26" height="1.4" rx=".7" fill="' + C.body + '"/>' +
      /* front tilt rotor (rotates 0° hover → 90° cruise) */
      '<g class="evm-tilt">' +
        '<rect x="78.5" y="14" width="3" height="9.5" rx="1.5" fill="' + C.body + '"/>' +
        '<ellipse cx="80" cy="13.5" rx="13" ry="1.8" fill="' + C.rotor + '"/>' +
        '<rect class="evm-blade" x="67" y="12.8" width="26" height="1.4" rx=".7" fill="' + C.body + '"/>' +
      '</g></svg>';
  }

  /* ---------- Delivery quadcopter (front view) ---------- */
  function drone() {
    var r = function (x) {
      return '<ellipse cx="' + x + '" cy="8" rx="10" ry="1.6" fill="' + C.rotor + '"/>' +
        '<rect class="evm-blade" x="' + (x - 10) + '" y="7.3" width="20" height="1.4" rx=".7" fill="' + C.body + '"/>';
    };
    return '<svg class="evm-drone-art" viewBox="0 0 80 40" aria-hidden="true" focusable="false">' +
      '<path d="M14 10v4h52v-4M26 14l-4 8M54 14l4 8" stroke="' + C.body + '" stroke-width="2" fill="none" stroke-linecap="round"/>' +
      '<rect x="28" y="11" width="24" height="9" rx="4" fill="' + C.body + '"/>' +
      '<circle cx="40" cy="15.5" r="2" fill="' + C.accent + '"/>' +
      '<path d="M40 20v12" stroke="' + C.body + '" stroke-width="1" stroke-dasharray="2 2"/>' +
      r(14) + r(66) + '</svg>';
  }

  /* ---------- Styles (injected once) ---------- */
  var css =
    '.evm-craft,.evm-drone-art{display:block;width:100%;height:auto;overflow:visible}' +
    '.evm-tilt{transform-box:view-box;transform-origin:80px 23px;transform:rotate(var(--evm-tilt,0deg))}' +
    '.evm-blade{transform-box:fill-box;transform-origin:center;animation:evm-spin var(--evm-rpm,.08s) linear infinite}' +
    '@keyframes evm-spin{50%{transform:scaleX(-1)}}' +
    '.evm-blink{animation:evm-blink 1.2s steps(1) infinite}@keyframes evm-blink{50%{opacity:.15}}' +
    /* loader */
    'html.evm-loading,html.evm-loading body{overflow:hidden}' +
    'html.evm-loading body>*:not(.evm-loader){visibility:hidden}' +
    '.evm-loader{position:fixed;inset:0;z-index:2147483000;background:' + C.bg + ';display:grid;place-items:center;transition:opacity .6s ease,visibility .6s}' +
    '.evm-loader.evm-out{opacity:0;visibility:hidden}' +
    '.evm-stage{position:relative;width:min(220px,50vw);--evm-rpm:.45s}' +
    '.evm-stage.evm-spool{--evm-rpm:.06s}' +
    '.evm-pad{position:absolute;left:50%;bottom:-14px;width:150%;height:26px;transform:translateX(-50%);border-radius:50%;' +
      'background:radial-gradient(closest-side,rgba(255,255,255,.10),transparent);border:1px solid rgba(255,255,255,.18)}' +
    '.evm-pad:after{content:"H";position:absolute;inset:0;display:grid;place-items:center;font:700 13px/1 system-ui,sans-serif;color:' + C.accent + ';opacity:.8}' +
    '.evm-lc{position:relative;z-index:1}' +
    '.evm-stage.evm-spool .evm-pad{animation:evm-wash .5s ease-in-out infinite alternate}' +
    '@keyframes evm-wash{to{box-shadow:0 0 28px 6px rgba(170,215,255,.18);border-color:rgba(255,255,255,.35)}}' +
    '.evm-stage.evm-spool .evm-lc{animation:evm-hum .12s linear infinite}' +
    '@keyframes evm-hum{50%{transform:translateY(-.6px)}}' +
    '.evm-stage.evm-go .evm-lc{animation:evm-takeoff 1.7s cubic-bezier(.55,0,.25,1) forwards}' +
    '.evm-stage.evm-go .evm-tilt{--evm-tilt:90deg;transition:transform .7s .55s ease-in-out}' +
    '@keyframes evm-takeoff{0%{transform:none}40%{transform:translateY(-18vh)}100%{transform:translate(75vw,-55vh) rotate(-7deg)}}' +
    '.evm-stage.evm-go .evm-pad{opacity:.35;transition:opacity .8s}' +
    '.evm-status{margin-top:34px;text-align:center;font:600 11px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.18em;text-transform:uppercase;color:' + C.body + ';opacity:.7}' +
    /* scroll flight */
    '.evm-sky{position:fixed;inset:0;z-index:' + (ds.layer === 'behind' ? '-1' : '40') + ';pointer-events:none}' +
    '.evm-sky svg.evm-route{position:absolute;inset:0;width:100%;height:100%;overflow:visible}' +
    '.evm-fc{position:absolute;left:0;top:0;width:clamp(46px,6.5vw,88px);will-change:transform;filter:' + HALO + 'drop-shadow(0 6px 10px rgba(0,0,0,.35))}' +
    '.evm-flip{transition:transform .35s ease}' +
    '.evm-fc.evm-top{width:clamp(56px,7vw,110px);filter:' + HALO + 'drop-shadow(0 10px 12px rgba(0,0,0,.28))}' +
    '.evm-plate{overflow:visible}.evm-plate .rot{transform-box:fill-box;transform-origin:center;animation:evm-rot var(--evm-rot,.45s) linear infinite}' +
    '.evm-plate .rot.ccw{animation-direction:reverse}@keyframes evm-rot{to{transform:rotate(360deg)}}' +
    '.evm-sky .evm-padmark{transition:opacity .4s}' +
    '.evm-hud{position:fixed;left:14px;bottom:14px;z-index:41;pointer-events:none;padding:6px 10px;border-radius:8px;' +
      'background:rgba(8,14,26,.72);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);border:1px solid rgba(255,255,255,.12);' +
      'font:600 11px/1.3 ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.08em;color:' + C.body + '}' +
    '.evm-hud b{color:' + C.accent + ';font-weight:700}' +
    /* drone drop */
    'html.evm-js [data-evtol-drop]{opacity:0;transform:translateY(-12px)}' +
    'html.evm-js [data-evtol-drop].evm-dropped{opacity:1;transform:none;transition:opacity .45s ease,transform .55s cubic-bezier(.2,1.6,.4,1)}' +
    '.evm-drone{position:fixed;left:0;top:0;width:64px;z-index:45;pointer-events:none;--evm-rpm:.05s}' +
    '@media (max-width:700px){.evm-trail{stroke-opacity:.3;stroke-width:1.5}.evm-plan{stroke-opacity:.08}}' +
    '@media (prefers-reduced-motion:reduce){.evm-blade,.evm-blink{animation:none}}';

  if (RM) return; /* reduced motion: do nothing, page stays exactly as authored */

  var st = document.createElement('style');
  st.id = 'evtol-motion-css';
  st.textContent = css;
  (document.head || root).appendChild(st);
  root.classList.add('evm-js');

  var API = window.EvtolMotion = {};

  /* =============== 1. LIFT-OFF LOADER =============== */
  function runLoader(isReplay) {
    var L = document.createElement('div');
    L.className = 'evm-loader';
    L.setAttribute('aria-hidden', 'true');
    L.innerHTML = '<div><div class="evm-stage"><div class="evm-pad"></div><div class="evm-lc">' + evtol() +
      '</div></div><div class="evm-status">Pre-flight check</div></div>';
    document.body.appendChild(L);
    var stage = L.querySelector('.evm-stage'), status = L.querySelector('.evm-status');
    var t0 = Date.now(), done = false;

    function takeoff() {
      if (done) return; done = true;
      var wait = Math.max(0, (isReplay ? 500 : 700) - (Date.now() - t0));
      setTimeout(function () {
        stage.classList.add('evm-spool'); status.textContent = 'Rotors spinning up';
        setTimeout(function () {
          stage.classList.add('evm-go'); status.textContent = 'Lift-off';
          setTimeout(function () {
            root.classList.remove('evm-loading');
            L.classList.add('evm-out');
            setTimeout(function () { L.remove(); }, 700);
          }, 1050);
        }, 650);
      }, wait);
    }
    if (isReplay || document.readyState === 'complete') takeoff();
    else window.addEventListener('load', takeoff, { once: true });
    setTimeout(takeoff, 3500); /* never hold a slow page hostage */
  }
  API.replayLoader = function () { root.classList.add('evm-loading'); runLoader(true); };

  if (has('loader')) {
    root.classList.add('evm-loading');
    onReady(function () { runLoader(false); });
  }

  /* =============== 2. SCROLL FLIGHT =============== */
  function initFlight() {
    var NS = 'http://www.w3.org/2000/svg';
    var sky = document.createElement('div');
    sky.className = 'evm-sky'; sky.setAttribute('aria-hidden', 'true');
    sky.innerHTML =
      '<svg class="evm-route" xmlns="' + NS + '">' +
      '<path class="evm-plan" fill="none" stroke="' + C.body + '" stroke-opacity=".14" stroke-width="1.5" stroke-dasharray="2 9" stroke-linecap="round"/>' +
      '<path class="evm-trail" fill="none" stroke="' + C.accent + '" stroke-opacity=".55" stroke-width="2" stroke-linecap="round"/>' +
      '<g class="evm-padmark evm-p0"><ellipse rx="34" ry="7" fill="none" stroke="' + C.body + '" stroke-opacity=".35"/>' +
      '<text text-anchor="middle" dy="4" font-size="10" font-weight="700" fill="' + C.accent + '">H</text></g>' +
      '<g class="evm-padmark evm-p1"><ellipse rx="34" ry="7" fill="none" stroke="' + C.body + '" stroke-opacity=".35"/>' +
      '<text text-anchor="middle" dy="4" font-size="10" font-weight="700" fill="' + C.accent + '">H</text></g>' +
      '</svg><div class="evm-fc"><div class="evm-flip">' + evtol() + '</div></div>';
    document.body.appendChild(sky);

    var plan = sky.querySelector('.evm-plan'), trail = sky.querySelector('.evm-trail');
    var fc = sky.querySelector('.evm-fc'), flip = sky.querySelector('.evm-flip');
    var tilt = fc.querySelector('.evm-tilt');
    var p0 = sky.querySelector('.evm-p0'), p1 = sky.querySelector('.evm-p1');
    /* the page's own drawing flies, when it has one: no second drawing of the same aircraft anywhere */
    var hero = document.querySelector('.hero-illo[data-craft] svg'), top = false;
    if (hero) {
      var k = hero.cloneNode(true);
      k.removeAttribute('role'); k.removeAttribute('aria-label'); k.setAttribute('aria-hidden', 'true');
      k.setAttribute('class', 'evm-craft evm-plate');
      Array.prototype.forEach.call(k.querySelectorAll('.paper,.grid,.dim'), function (n) { n.parentNode.removeChild(n); });
      flip.innerHTML = ''; flip.appendChild(k); fc.className += ' evm-top'; tilt = null; top = true;
      try {                                              /* crop the canvas to the drawing, so the craft fills its box */
        var bb = k.getBBox(), pad = 6;
        if (bb.width > 0) k.setAttribute('viewBox', (bb.x - pad) + ' ' + (bb.y - pad) + ' ' + (bb.width + 2 * pad) + ' ' + (bb.height + 2 * pad));
      } catch (e) {}
    }
    var hud = null;
    if (has('hud')) { hud = document.createElement('div'); hud.className = 'evm-hud'; hud.setAttribute('aria-hidden', 'true'); document.body.appendChild(hud); }

    var len = 0, W = 0, H = 0, cur = 0, target = 0, running = false, facing = 1, craftW = 80;
    var minW = parseInt(ds.minwidth, 10) || 0;
    var ss = function (a, b, x) { x = Math.min(1, Math.max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x); };

    function build() {
      W = innerWidth; H = innerHeight;
      if (W < minW) { sky.style.display = 'none'; if (hud) hud.style.display = 'none'; return; }
      sky.style.display = ''; if (hud) hud.style.display = '';
      craftW = fc.offsetWidth || 80;
      var narrow = W < 700;
      var sx = narrow ? .80 : .88, ex = narrow ? .50 : .50;
      var d, sxp = W * sx, syp = H * .80, exp = W * ex, eyp = H * .82;
      if (ds.route === 'gutter') {
        /* vertical descent in the margin: pad under the header, pad above the fold's end, a lazy S between */
        var cw = parseInt(ds.content, 10) || 840, gw = (W - cw) / 2;
        if (gw < craftW * 1.5) { sky.style.display = 'none'; if (hud) hud.style.display = 'none'; return; }
        var rtl = (document.documentElement.getAttribute('dir') || '').toLowerCase() === 'rtl';
        var cx = rtl ? gw / 2 : W - gw / 2, amp = Math.min(gw * .2, 60);
        var pts = [], n = 5, i;
        for (i = 0; i <= n; i++) pts.push([cx + (i === 0 || i === n ? 0 : amp * (i % 2 ? 1 : -1) * (rtl ? -1 : 1)), H * (.20 + .44 * i / n)]);
        d = 'M' + pts[0][0] + ' ' + pts[0][1];
        for (i = 0; i < n; i++) {           /* Catmull-Rom to cubic Bézier */
          var q0 = pts[Math.max(0, i - 1)], q1 = pts[i], q2 = pts[i + 1], q3 = pts[Math.min(n, i + 2)];
          d += ' C' + (q1[0] + (q2[0] - q0[0]) / 6) + ' ' + (q1[1] + (q2[1] - q0[1]) / 6) + ' ' +
               (q2[0] - (q3[0] - q1[0]) / 6) + ' ' + (q2[1] - (q3[1] - q1[1]) / 6) + ' ' + q2[0] + ' ' + q2[1];
        }
        sxp = pts[0][0]; syp = pts[0][1]; exp = pts[n][0]; eyp = pts[n][1];
      } else
      /* route lives in the margins on desktop; on phones it is a lazy S */
      d = 'M' + (W * sx) + ' ' + (H * .80) +
        ' L' + (W * sx) + ' ' + (H * .58) +
        ' C' + (W * sx) + ' ' + (H * .30) + ' ' + (W * .14) + ' ' + (H * .52) + ' ' + (W * .10) + ' ' + (H * .30) +
        ' S' + (W * .62) + ' ' + (H * .10) + ' ' + (W * .90) + ' ' + (H * .34) +
        ' S' + (W * .32) + ' ' + (H * .58) + ' ' + (W * ex) + ' ' + (H * .60) +
        ' L' + (W * ex) + ' ' + (H * .82);
      plan.setAttribute('d', d); trail.setAttribute('d', d);
      len = plan.getTotalLength();
      trail.style.strokeDasharray = len;
      p0.setAttribute('transform', 'translate(' + sxp + ' ' + (syp + craftW * .2) + ')');
      p1.setAttribute('transform', 'translate(' + exp + ' ' + (eyp + craftW * .2) + ')');
      draw(cur);
    }

    function draw(p) {
      if (!len) return;
      var L = p * len;
      var a = plan.getPointAtLength(L);
      var b = plan.getPointAtLength(Math.min(len, L + 2)), z = plan.getPointAtLength(Math.max(0, L - 2));
      var dx = b.x - z.x, dy = b.y - z.y, m = Math.hypot(dx, dy) || 1;
      var hor = Math.abs(dx) / m;                        /* 0 = vertical climb/descent, 1 = level cruise */
      var cruise = ss(.25, .75, hor);
      if (Math.abs(dx) > .4) facing = dx < 0 ? -1 : 1;   /* turn to face direction of travel */
      if (top) {                                         /* top view: nose into the direction of travel */
        var hdg = Math.atan2(dy, dx) * 57.3, ch = fc.offsetHeight || craftW / 2;
        fc.style.transform = 'translate(' + (a.x - craftW / 2) + 'px,' + (a.y - ch / 2) + 'px) rotate(' + hdg.toFixed(1) + 'deg)';
        fc.style.setProperty('--evm-rot', (p < .005 || p > .995) ? '1.4s' : '.45s');
      } else {
        var pitch = Math.max(-14, Math.min(14, Math.atan2(dy, Math.abs(dx)) * 57.3)) * cruise;
        fc.style.transform = 'translate(' + (a.x - craftW / 2) + 'px,' + (a.y - craftW * .3) + 'px) rotate(' + (pitch * facing) + 'deg)';
        flip.style.transform = 'scaleX(' + facing + ')';
        if (tilt) tilt.style.setProperty('--evm-tilt', (90 * cruise).toFixed(1) + 'deg');
      }
      trail.style.strokeDashoffset = (len - L).toFixed(1);
      p0.style.opacity = 1 - ss(.02, .10, p);
      p1.style.opacity = ss(.85, .95, p);
      fc.style.setProperty('--evm-rpm', (p < .005 || p > .995) ? '.5s' : '.06s'); /* idle on the pads */
      if (hud) {
        var alt = Math.round(1500 * ss(0, .14, p) * (1 - ss(.86, 1, p)) / 10) * 10;
        var spd = Math.round(150 * cruise * Math.min(1, Math.abs(target - cur) * 40 + .35));
        hud.innerHTML = 'ALT <b>' + alt + '</b> ft · SPD <b>' + (p < .005 || p > .995 ? 0 : spd) + '</b> kt';
      }
    }

    function progress() {
      var max = (document.documentElement.scrollHeight - innerHeight) || 1;
      return Math.min(1, Math.max(0, scrollY / max));
    }
    function loop() {
      cur += (target - cur) * .12;
      if (Math.abs(target - cur) < .0004) { cur = target; running = false; }
      draw(cur);
      if (running) requestAnimationFrame(loop);
    }
    function kick() { target = progress(); if (!running) { running = true; requestAnimationFrame(loop); } }

    addEventListener('scroll', kick, { passive: true });
    addEventListener('resize', function () { build(); kick(); });
    build(); cur = target = progress(); draw(cur);
  }
  if (has('flight')) onReady(initFlight);

  /* =============== 3. DRONE DELIVERS HEADINGS =============== */
  function initDrops() {
    var els = document.querySelectorAll('[data-evtol-drop]');
    if (!els.length) return;
    if (!('IntersectionObserver' in window) || !Element.prototype.animate) {
      els.forEach(function (e) { e.classList.add('evm-dropped'); }); return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        io.unobserve(en.target); deliver(en.target);
      });
    }, { threshold: .6, rootMargin: '0px 0px -12% 0px' });
    els.forEach(function (e) { io.observe(e); });
  }
  function deliver(el) {
    var d = document.createElement('div');
    d.className = 'evm-drone'; d.setAttribute('aria-hidden', 'true'); d.innerHTML = drone();
    document.body.appendChild(d);
    var alive = true;
    (function follow() {               /* stay glued to the heading even if the user keeps scrolling */
      if (!alive) return;
      var r = el.getBoundingClientRect();
      d.style.top = (r.top - 46) + 'px';
      d.style.left = (r.left + Math.min(r.width, 260) * .25) + 'px';
      requestAnimationFrame(follow);
    })();
    var a = d.animate([
      { transform: 'translate(-60vw,-30px) rotate(10deg)' },
      { transform: 'translate(-6px,0) rotate(4deg)', offset: .42 },
      { transform: 'translate(0,0) rotate(0)', offset: .5 },
      { transform: 'translate(0,2px) rotate(0)', offset: .62 },
      { transform: 'translate(70vw,-90px) rotate(-12deg)' }
    ], { duration: 1700, easing: 'cubic-bezier(.45,.05,.35,1)', fill: 'forwards' });
    setTimeout(function () { el.classList.add('evm-dropped'); }, 900);
    a.onfinish = function () { alive = false; d.remove(); };
  }
  onReady(initDrops);

  function onReady(fn) {
    if (document.readyState !== 'loading') fn();
    else document.addEventListener('DOMContentLoaded', fn, { once: true });
  }
})();
