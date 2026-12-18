// Mishkah Stats Learn portal: search, tutorial filters, copy buttons, the "on this page" marker,
// and the hand-off of outside links when the portal runs inside the desktop app.
(function () {
  "use strict";
  var root = document.body.getAttribute("data-root") || "";
  var embedded = window.parent !== window;
  if (embedded) document.documentElement.classList.add("embedded");
  if (embedded) document.body.classList.add("embedded");

  // Inside the app the portal is in a frame: outside links go to the app, which opens them in the browser.
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a) return;
    var href = a.getAttribute("href");
    if (/^https?:/i.test(href)) {
      if (embedded) {
        e.preventDefault();
        window.parent.postMessage({ type: "mishkah-learn:open-external", url: a.href }, "*");
      } else {
        a.target = "_blank";
      }
    }
  });
  if (embedded) {
    window.parent.postMessage({ type: "mishkah-learn:page", path: location.pathname, title: document.title }, "*");
  }

  // A link to a heading inside folded answers opens them.
  var openTarget = function () {
    var id = decodeURIComponent(location.hash.slice(1));
    var el = id && document.getElementById(id);
    if (!el) return;
    var sec = el.closest(".callout.answers");
    var d = (el.closest("details")) || (sec && sec.querySelector("details"));
    if (d && !d.open) { d.open = true; el.scrollIntoView(); }
  };
  window.addEventListener("hashchange", openTarget);
  openTarget();

  // Copy buttons on code blocks.
  document.querySelectorAll(".code").forEach(function (box) {
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "copy-btn";
    btn.textContent = "Copy";
    btn.addEventListener("click", function () {
      var text = box.querySelector("code").textContent;
      (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(
        function () { btn.textContent = "Copied"; setTimeout(function () { btn.textContent = "Copy"; }, 1500); },
        function () { btn.textContent = "Select and copy"; }
      );
    });
    box.appendChild(btn);
  });

  // Small screens: the side list opens from its heading.
  var side = document.querySelector(".side");
  if (side) {
    var head = side.querySelector(".side-head");
    head.addEventListener("click", function (e) {
      if (window.matchMedia("(max-width: 900px)").matches) {
        e.preventDefault();
        side.classList.toggle("open");
      }
    });
    var current = side.querySelector("[aria-current]");
    if (current && current.scrollIntoView && side.scrollHeight > side.clientHeight) {
      side.scrollTop = current.offsetTop - side.clientHeight / 3;
    }
  }

  // "On this page": mark the section being read.
  var tocLinks = document.querySelectorAll(".toc a");
  if (tocLinks.length && "IntersectionObserver" in window) {
    var byId = {};
    tocLinks.forEach(function (a) { byId[a.getAttribute("href").slice(1)] = a; });
    var seen = {};
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { seen[en.target.id] = en.isIntersecting ? en.boundingClientRect.top : undefined; });
      var best = null;
      Object.keys(seen).forEach(function (id) {
        if (seen[id] !== undefined && (best === null || seen[id] < seen[best])) best = id;
      });
      if (best) {
        tocLinks.forEach(function (a) { a.classList.remove("here"); });
        byId[best].classList.add("here");
      }
    }, { rootMargin: "-80px 0px -55% 0px" });
    Object.keys(byId).forEach(function (id) { var h = document.getElementById(id); if (h) io.observe(h); });
  }

  // Tutorials index: filter by text and level.
  var filter = document.getElementById("tut-filter");
  if (filter) {
    var level = "";
    var cards = Array.prototype.slice.call(document.querySelectorAll(".tut"));
    var count = document.getElementById("tut-count");
    var empty = document.getElementById("tut-empty");
    var apply = function () {
      var words = filter.value.toLowerCase().split(/\s+/).filter(Boolean);
      var shown = 0;
      cards.forEach(function (c) {
        var text = c.getAttribute("data-text");
        var ok = (!level || c.getAttribute("data-level") === level) &&
          words.every(function (w) { return text.indexOf(w) >= 0; });
        c.hidden = !ok;
        if (ok) shown++;
      });
      document.querySelectorAll(".track").forEach(function (t) {
        t.hidden = !t.querySelector(".tut:not([hidden])");
      });
      count.textContent = shown === cards.length ? cards.length + " pages" : shown + " of " + cards.length + " pages";
      empty.hidden = shown > 0;
    };
    filter.addEventListener("input", apply);
    document.querySelectorAll(".seg button").forEach(function (b) {
      b.addEventListener("click", function () {
        level = b.getAttribute("data-level");
        document.querySelectorAll(".seg button").forEach(function (x) {
          x.setAttribute("aria-pressed", x === b ? "true" : "false");
        });
        apply();
      });
    });
    apply();
  }

  // Home: search every page.
  var box = document.getElementById("learn-search");
  if (box) {
    var list = document.getElementById("learn-results");
    var s = document.createElement("script");
    s.src = root + "assets/search-index.js";
    document.head.appendChild(s);
    var kinds = { Course: "course", Labs: "labs", Tutorials: "tutorials", "Quick reference": "reference" };
    var esc = function (t) { return t.replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
    var run = function () {
      var idx = window.LEARN_INDEX || [];
      var words = box.value.toLowerCase().split(/\s+/).filter(Boolean);
      if (!words.length) { list.innerHTML = ""; return; }
      var scored = [];
      idx.forEach(function (p) {
        var t = p.t.toLowerCase(), rest = (p.s + " " + p.h + " " + p.d).toLowerCase();
        var score = 0;
        for (var i = 0; i < words.length; i++) {
          var w = words[i];
          if (t.indexOf(w) >= 0) score += 3;
          else if (rest.indexOf(w) >= 0) score += 1;
          else return;
        }
        scored.push([score, p]);
      });
      scored.sort(function (a, b) { return b[0] - a[0]; });
      list.innerHTML = scored.length ? scored.slice(0, 12).map(function (x) {
        var p = x[1], k = kinds[p.k] || "course";
        return '<li><a href="' + root + p.u + '"><span class="k k-' + k + '">' + esc(p.k) + "</span>" + esc(p.t) +
          '<span class="s">' + esc(p.s) + "</span></a></li>";
      }).join("") : '<li class="none">Nothing matches. Try fewer or different words.</li>';
    };
    box.addEventListener("input", run);
    s.addEventListener("load", run);
  }
})();
