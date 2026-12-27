/* shint docs: copy buttons, theme toggle, mobile-nav close, the panel's open groups, "on this page" highlight.
   Everything here is progressive enhancement - the pages read fine without it. */
(function () {
  "use strict";

  // Copy buttons on code blocks.
  document.querySelectorAll(".codeblock").forEach(function (block) {
    var bar = block.querySelector(".codebar");
    if (!bar) {
      bar = document.createElement("div");
      bar.className = "codebar";
      block.insertBefore(bar, block.firstChild);
    }
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "copybtn";
    btn.textContent = "Copy";
    btn.addEventListener("click", function () {
      var text = block.querySelector("pre").innerText.replace(/\n$/, "");
      var done = function () {
        btn.textContent = "Copied";
        setTimeout(function () { btn.textContent = "Copy"; }, 1400);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, function () {});
      } else {
        var ta = document.createElement("textarea");
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand("copy"); done(); } catch (e) {}
        document.body.removeChild(ta);
      }
    });
    bar.appendChild(btn);
  });

  // Theme: follow the OS by default; the button cycles auto -> light -> dark.
  var root = document.documentElement;
  var themeBtn = document.getElementById("themebtn");
  function saved() { try { return localStorage.getItem("shint-theme"); } catch (e) { return null; } }
  function save(v) { try { v ? localStorage.setItem("shint-theme", v) : localStorage.removeItem("shint-theme"); } catch (e) {} }
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var cur = root.getAttribute("data-theme");
      var next = cur === null ? "light" : cur === "light" ? "dark" : null;
      if (next) { root.setAttribute("data-theme", next); } else { root.removeAttribute("data-theme"); }
      save(next);
      themeBtn.title = "Theme: " + (next || "auto");
    });
    themeBtn.title = "Theme: " + (saved() || "auto");
  }

  // Close the mobile navigation after choosing a page.
  var toggle = document.getElementById("nav-toggle");
  document.querySelectorAll(".sidebar a").forEach(function (a) {
    a.addEventListener("click", function () { if (toggle) toggle.checked = false; });
  });

  // The left panel's folding groups: keep the ones the reader opened from page to page.
  // The group of the page being read is open already (build.py).
  var groups = document.querySelectorAll(".navtree");
  var opened = [];
  try { opened = (localStorage.getItem("shint-nav") || "").split(","); } catch (e) {}
  groups.forEach(function (g) {
    if (opened.indexOf(g.dataset.group) >= 0) g.open = true;
    g.querySelector("summary").addEventListener("click", function () {
      setTimeout(function () { // after the click has opened or closed it
        var now = [];
        groups.forEach(function (o) { if (o.open) now.push(o.dataset.group); });
        try { localStorage.setItem("shint-nav", now.join(",")); } catch (e) {}
      }, 0);
    });
  });
  // A long panel starts where the page being read is.
  var active = document.querySelector(".sidebar a.active");
  if (active) {
    var panel = active.closest(".sidebar");
    if (active.offsetTop > panel.clientHeight - 60) panel.scrollTop = active.offsetTop - panel.clientHeight / 2;
  }

  // Highlight the current section in "On this page".
  var links = document.querySelectorAll(".toc a");
  if (links.length && "IntersectionObserver" in window) {
    var byId = {};
    links.forEach(function (a) { byId[a.getAttribute("href").slice(1)] = a; });
    var obs = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) {
          links.forEach(function (a) { a.classList.remove("current"); });
          var a = byId[e.target.id];
          if (a) a.classList.add("current");
        }
      });
    }, { rootMargin: "-72px 0px -70% 0px" });
    Object.keys(byId).forEach(function (id) {
      var h = document.getElementById(id);
      if (h) obs.observe(h);
    });
  }
})();
