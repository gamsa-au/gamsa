/* Runs before the page is drawn (the only inline script; build.py puts its hash in the security policy).
   1. Applies the reader's saved display choices, so nothing flashes. 2. Owner's own visits are not counted.
   3. A ?ref= tag on a link is counted once and dropped from the address. */
(function(){
  var h = document.documentElement, c = h.classList, get = function(k){ return localStorage.getItem("gamsa." + k); };
  c.add("js");
  try {
    var v = get("theme");
    if (v === "dark" || (v !== "light" && matchMedia("(prefers-color-scheme: dark)").matches)) c.add("dark");
    [["hc","hc"],["ul","ul"],["rm","rm"],["cb","cb"],["dyslexic","dys"],["easyread","easy"]].forEach(function(x){ if (get(x[0]) === "1") c.add(x[1]); });
    var ts = get("ts"); if (/^1\.(25|5|75)$/.test(ts)) c.add({"1.25":"ts125","1.5":"ts150","1.75":"ts175"}[ts]);
    ["lh","sp","cur"].forEach(function(k){ var x = get(k); if (x === "1" || x === "2") c.add(k + x); });
    
    // the narrow header (Menu button), for big or widely spaced text on a screen that would otherwise show the full menu
    (window.gamsaFit = function(){ var t = c.contains("ts125") ? 1.25 : c.contains("ts150") ? 1.5 : c.contains("ts175") ? 1.75 : 1, wide = c.contains("dys") || c.contains("sp1");
      if (c.contains("easy")) t *= 1.18;   // "Bigger text" makes the whole page larger, as 10-base.css does
      var big = Math.min(1.5, Math.max(1, 1 + (innerWidth - 1440) * .0095 / 16));   // 10-base.css makes everything larger on wide screens
      var k = t * (c.contains("sp2") ? 1.2 : wide ? 1.12 : 1);
      [["one", 800], ["tight", 525], ["mini", 345]].forEach(function(x){ c.toggle(x[0], k > 1 && innerWidth / k / big < x[1]); });   // the layouts of a narrower screen
      var u = innerWidth / t / big, more = t > 1 || wide, small = c.contains("sp2") || (t > 1 && wide) || (more && u < (wide ? 1130 : 1060));
      c.toggle("compact", small); c.toggle("snug", !small && more && u < 1360); })();
    var q = location.search;
    if (/[?&]owner(=|&|$)/.test(q)) {
      if (/[?&]owner=off/.test(q)) localStorage.removeItem("gamsa.owner"); else localStorage.setItem("gamsa.owner", "1");
      history.replaceState(null, "", location.pathname + location.hash);
    }
    if (get("owner") === "1") {
      c.add("own");
      var cf = /cloudflareinsights/, sb = navigator.sendBeacon, fe = window.fetch, xo = XMLHttpRequest.prototype.open;
      navigator.sendBeacon = function(u){ return cf.test(u) ? true : sb.apply(navigator, arguments); };
      window.fetch = function(u){ return cf.test(u && u.url || u) ? Promise.resolve(new Response("", {status:204})) : fe.apply(window, arguments); };
      XMLHttpRequest.prototype.open = function(m, u){ if (cf.test(u)) arguments[1] = "data:,"; return xo.apply(this, arguments); };
      new MutationObserver(function(){ document.querySelectorAll('script[src*="cloudflareinsights"]').forEach(function(x){ x.remove(); }); }).observe(document, {childList:true, subtree:true});
      var od = function(e){ var a = e.target && e.target.closest && e.target.closest("a[href]");
        if (a && a.origin === location.origin && /\.(pdf|zip)$/i.test(a.pathname) && !/[?&]own=/.test(a.search)) a.search = (a.search ? a.search.slice(1) + "&" : "") + "own=1"; };
      document.addEventListener("click", od, true); document.addEventListener("auxclick", od, true);
    }
  } catch(e){}
  try {
    if (/[?&]ref=/.test(location.search)) {
      var sp = new URLSearchParams(location.search), rf = sp.get("ref") || "", ow = false; sp.delete("ref");
      try { ow = get("owner") === "1"; } catch(e){}
      if (!ow && /^[a-z0-9-]{1,30}$/.test(rf) && /^https?:$/.test(location.protocol) && navigator.sendBeacon) navigator.sendBeacon("/api/ref", rf);
      var s2 = sp.toString(); history.replaceState(history.state, "", location.pathname + (s2 ? "?" + s2 : "") + location.hash);
    }
  } catch(e){}
})();
