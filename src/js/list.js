/* Lists you can narrow: Medicines A-Z, Supply today, and "Make your own feed" on the alerts page. */
(function(){
  "use strict";
  var G = window.GAMSA, $ = G.$, $$ = G.$$, q = $("#mq");
  if (q) {
    var items = $$("[data-s]"), K = "all", chips = $("#mchips"), none = $("#mnone");
    var draw = function(){
      var ws = q.value.toLowerCase().replace(/oestradiol/g, "estradiol").trim().split(/\s+/).filter(Boolean), n = 0;
      items.forEach(function(li){ var on = (K === "all" || li.dataset.c === K) && ws.every(function(w){ return li.dataset.s.indexOf(w) > -1; }); li.hidden = !on; if (on) n++; });
      $$("[data-g]").forEach(function(g){ g.hidden = !$("[data-s]:not([hidden])", g); $$("ul.az", g).forEach(function(u){ var e = !$("li:not([hidden])", u); u.hidden = e; var h = u.previousElementSibling; while (h && !/^(H2|UL)$/.test(h.tagName)) { h.hidden = e; h = h.previousElementSibling; } }); });
      if (none) none.hidden = $("#aff") ? !!$("#aff li:not([hidden])") : n > 0;
      $("#mc").textContent = ws.length || K !== "all" ? n + (n === 1 ? " match" : " matches") : "";
      if (chips) $$("button", chips).forEach(function(b){ b.setAttribute("aria-pressed", b.dataset.f === K ? "true" : "false"); });
    };
    q.addEventListener("input", draw);
    if (chips) chips.addEventListener("click", function(e){ var b = e.target.closest("button"); if (b) { K = b.dataset.f; draw(); } });
    if (q.value) draw();
  }
  var fm = $("#feedMake");
  if (fm) {
    var url = $("#feedUrl"), cb = $("#feedCopy"), upd = function(){ var ids = $$("input:checked", fm).map(function(i){ return i.value; }); url.textContent = "https://gamsa.au/feed" + (ids.length ? "?m=" + ids.join(",") : ".xml"); $("#feedLbl").textContent = "Your feed (" + (ids.length ? ids.length + (ids.length === 1 ? " medicine" : " medicines") : "all medicines") + ")"; };
    fm.addEventListener("change", upd); upd();
    cb.addEventListener("click", function(){ var s = $("span", cb), done = function(t){ s.textContent = t; setTimeout(function(){ s.textContent = "Copy address"; }, 2500); };
      if (navigator.clipboard) navigator.clipboard.writeText(url.textContent).then(function(){ done("Copied"); G.say("Address copied"); }, sel); else sel();
      function sel(){ var r = document.createRange(); r.selectNodeContents(url); var g = getSelection(); g.removeAllRanges(); g.addRange(r); done("Selected: copy it now"); } });
  }
})();
