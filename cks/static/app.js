/* Keyboard support for Course Knowledge Search. Everything here also works with a mouse;
   these are shortcuts, never the only way to do something. */
(function () {
  "use strict";
  var dialog = document.getElementById("kbd");
  var routes = { h: "/home", s: "/search", a: "/ask", b: "/browse", v: "/saved", m: "/manage", n: "/manage/doc/new" };
  var gAt = 0;

  function typing(el) {
    return el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName));
  }
  function results() { return Array.prototype.slice.call(document.querySelectorAll(".results .result")); }

  // Results: one Tab stop for the list, arrows / j k inside it (roving tabindex).
  var items = results();
  items.forEach(function (el, i) {
    el.tabIndex = i === 0 ? 0 : -1;
    el.addEventListener("focus", function () {
      items.forEach(function (x) { x.tabIndex = -1; });
      el.tabIndex = 0;
    });
    el.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && e.target === el) {
        var a = el.querySelector(".ttl a"); if (a) a.click();
      }
    });
  });
  function move(step) {
    if (!items.length) return false;
    var i = items.indexOf(document.activeElement);
    var next = i < 0 ? 0 : Math.max(0, Math.min(items.length - 1, i + step));
    items[next].focus();
    return true;
  }

  document.addEventListener("keydown", function (e) {
    if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return;
    if (dialog && dialog.open) return;                 // <dialog> handles Esc itself
    var inResults = items.indexOf(document.activeElement) >= 0;
    if (inResults && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
      e.preventDefault(); move(e.key === "ArrowDown" ? 1 : -1); return;
    }
    if (typing(e.target)) {
      if (e.key === "Escape") e.target.blur();
      return;
    }
    if (gAt && Date.now() - gAt < 1000 && routes[e.key]) {
      gAt = 0; e.preventDefault(); window.location.href = routes[e.key]; return;
    }
    gAt = 0;
    if (e.key === "g") { gAt = Date.now(); return; }
    if (e.key === "?") { e.preventDefault(); if (dialog && dialog.showModal) dialog.showModal(); return; }
    if (e.key === "/") {
      var q = document.getElementById("q");
      e.preventDefault();
      if (q) { q.focus(); q.select(); } else { window.location.href = "/search"; }
      return;
    }
    if (e.key === "j" || e.key === "k") { if (move(e.key === "j" ? 1 : -1)) e.preventDefault(); }
  });

  // After a search, move focus to the result summary so screen readers hear the outcome.
  var status = document.getElementById("search-status");
  if (status && document.querySelector("#q") && document.querySelector("#q").value) {
    status.setAttribute("tabindex", "-1");
    status.focus({ preventScroll: true });
  }
})();

/* The header gains a hairline shadow once the page is scrolled (its size never changes). */
(function () {
  "use strict";
  var top = document.getElementById("top");
  if (!top) return;
  var onScroll = function () { top.classList.toggle("scrolled", window.scrollY > 8); };
  onScroll();
  window.addEventListener("scroll", onScroll, { passive: true });
})();

/* Hero snowfall: flakes at three depths drift down slowly; nearer ones are larger, faster and
   brighter. Pauses when the hero is off-screen; not drawn at all for reduced motion. */
(function () {
  "use strict";
  var cv = document.querySelector(".hero .snow");
  if (!cv || !cv.getContext) return;
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  var ctx = cv.getContext("2d"), dpr = Math.min(window.devicePixelRatio || 1, 2), W = 0, H = 0, flakes = [], run = true, t0 = 0;
  function size() {
    W = cv.clientWidth; H = cv.clientHeight; cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    var n = Math.round(W * H / 16000); flakes = [];
    for (var i = 0; i < n; i++) {
      var z = Math.random();                      // depth 0 (far) .. 1 (near)
      flakes.push({ x: Math.random() * W, y: Math.random() * H, r: 0.5 + z * 1.8, v: 8 + z * 22,
                    a: 0.18 + z * 0.45, p: Math.random() * 6.28, w: 0.3 + Math.random() * 0.7 });
    }
  }
  function frame(t) {
    if (!run) return;
    var dt = Math.min(0.05, (t - (t0 || t)) / 1000); t0 = t;
    ctx.clearRect(0, 0, W, H);
    for (var i = 0; i < flakes.length; i++) {
      var f = flakes[i];
      f.y += f.v * dt; f.p += f.w * dt; f.x += Math.sin(f.p) * 0.35;
      if (f.y > H + 4) { f.y = -4; f.x = Math.random() * W; }
      ctx.globalAlpha = f.a; ctx.beginPath(); ctx.arc(f.x, f.y, f.r, 0, 6.283); ctx.fillStyle = "#fbf6ec"; ctx.fill();
    }
    requestAnimationFrame(frame);
  }
  size(); window.addEventListener("resize", size);
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(function (e) { var was = run; run = e[0].isIntersecting; if (run && !was) { t0 = 0; requestAnimationFrame(frame); } }).observe(cv);
  }
  requestAnimationFrame(frame);
})();
