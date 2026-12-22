/* shint docs: the Install page's Download table (docs/build.py, downloads_html). Marks the
   row for the reader's system and names that file above the table. It is a guess from what the
   browser says about itself - Chromium says the architecture too, other browsers only the system
   (and Safari says "Intel" on every Mac) - so it only marks: every file stays in the table. */
(function () {
  "use strict";
  var box = document.querySelector(".downloads");
  if (!box) return;
  var ua = (navigator.userAgent || "").toLowerCase();
  var uad = navigator.userAgentData;
  var plat = ((uad && uad.platform) || navigator.platform || "").toLowerCase();
  var both = plat + " " + ua;

  function system() {
    if (/android/.test(ua)) return "android";
    if (/iphone|ipad|ipod/.test(ua)) return "";
    if (/mac/.test(plat) || /mac os x/.test(ua)) return "darwin";
    if (/win/.test(plat) || /windows/.test(ua)) return "windows";
    if (/freebsd/.test(both)) return "freebsd";
    if (/openbsd/.test(both)) return "openbsd";
    if (/netbsd/.test(both)) return "netbsd";
    if (/sunos|solaris/.test(both)) return "solaris";
    if (/linux|x11|cros/.test(both)) return "linux";
    return "";
  }

  function archFromUA(os) {
    if (os === "darwin") return "";   // every Mac browser but Chromium says Intel
    if (/aarch64|arm64/.test(both)) return "arm64";
    if (/armv[67]/.test(both)) return "arm";
    if (/x86_64|x64|amd64|win64|wow64/.test(both)) return "amd64";
    return "";
  }

  function mark(os, arch) {
    var row = box.querySelector('tr[data-os="' + os + '"]');
    if (!row) return;
    var links = Array.prototype.slice.call(row.querySelectorAll("a[data-arch]"));
    var mine = links.filter(function (a) { return !arch || a.getAttribute("data-arch") === arch; });
    if (!mine.length) mine = links;
    if (!mine.length) return;
    row.classList.add("mine");
    var note = box.querySelector(".downloads-you");
    note.textContent = mine.length > 1 ? "For this computer, one of these: " : "For this computer: ";
    mine.forEach(function (a, i) {
      a.classList.add("mine");
      var link = a.cloneNode(true);
      link.removeAttribute("data-arch");
      link.textContent = a.getAttribute("href").split("/").pop();
      if (i) note.appendChild(document.createTextNode(i === mine.length - 1 ? " or " : ", "));
      note.appendChild(link);
      note.appendChild(document.createTextNode(" for " + a.getAttribute("data-label")));
    });
    note.hidden = false;
  }

  var os = system();
  if (!os) return;
  if (uad && uad.getHighEntropyValues) {
    uad.getHighEntropyValues(["architecture", "bitness"]).then(function (v) {
      var a = v.architecture === "arm" ? (v.bitness === "32" ? "arm" : "arm64") : v.architecture === "x86" ? "amd64" : "";
      mark(os, a || archFromUA(os));
    }, function () { mark(os, archFromUA(os)); });
  } else {
    mark(os, archFromUA(os));
  }
})();
