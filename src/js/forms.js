/* The three forms (contact, community sightings, pharmacist reports) and the two lists of reports. */
(function(){
  "use strict";
  var G = window.GAMSA, $ = G.$, $$ = G.$$, LS = G.LS, esc = G.esc;
  /* ---------- lists of reports ---------- */
  var LAB = {in_stock:["In stock","green"], limited_qty:["Limited","amber"], out_of_stock:["None left","red"], low:["Low stock","amber"], order:["Can order","amber"], none:["None","red"]};
  function ago(t){ var h = Math.max(0, Math.round((Date.now() - t) / 36e5)); return h < 1 ? "just now" : h < 24 ? h + (h === 1 ? " hour ago" : " hours ago") : Math.round(h / 24) + (Math.round(h / 24) === 1 ? " day ago" : " days ago"); }
  function row(r, kind){ var l = LAB[r.status] || ["Reported","grey"], place = [r.pharmacy, r.suburb || r.region].filter(Boolean).join(", "), t = Date.parse(r.createdAt || r.created);
    return '<li data-s="' + esc([r.medicine, place, r.note].join(" ").toLowerCase()) + '"><div class="rr"><b>' + esc(r.medicine) + '</b><span class="st st-' + l[1] + '">' + l[0] + '</span></div><p>' + esc(place) + ' <span class="meta">' + ago(t) + (kind === "reports" ? ", unverified" : "") + "</span></p>" + (r.note ? "<p>\u201c" + esc(r.note) + "\u201d</p>" : "") + "</li>"; }
  function feed(box){
    var kind = box.dataset.feed, max = +box.dataset.max || 200;
    fetch("/api/" + kind, {headers:{accept:"application/json"}}).then(function(r){ if (!r.ok) throw 0; return r.json(); }).then(function(j){
      var L = j.reports || j.sightings || (Array.isArray(j) ? j : []);
      box.innerHTML = L.length ? '<ul class="rep-l">' + L.slice(0, max).map(function(r){ return row(r, kind); }).join("") + "</ul>" + (L.length > max ? '<p class="small muted">Showing the newest ' + max + " of " + L.length + ".</p>" : "")
        : '<p class="muted">' + (kind === "pharmacy" ? "No pharmacist reports in the last 14 days." : "Nobody has shared a sighting in the last 14 days. Yours could be the first.") + "</p>";
      box.dataset.done = 1;
    }).catch(function(){ box.innerHTML = '<p class="muted">The reports could not load just now. <button type="button" class="btn ghost sm" data-again>Try again</button></p>'; });
  }
  $$("[data-feed]").forEach(function(b){ if (b.dataset.group || !window.IntersectionObserver) feed(b); else new IntersectionObserver(function(es, io){ if (es.some(function(e){ return e.isIntersecting; })) { io.disconnect(); feed(b); } }, {rootMargin:"600px"}).observe(b);
    b.addEventListener("click", function(e){ if (e.target.closest("[data-again]")) { b.innerHTML = '<p class="muted">Loading\u2026</p>'; feed(b); } }); });
  var fq = $("#fq"); if (fq) fq.addEventListener("input", function(){ var w = fq.value.toLowerCase().trim(); $$("[data-feed] li[data-s]").forEach(function(li){ li.hidden = w && li.dataset.s.indexOf(w) < 0; }); });

  /* ---------- the spam check (Cloudflare Turnstile), fetched when a form is first used ---------- */
  var FAIL = "The spam check could not load, so this form cannot send. A content blocker or privacy setting may be stopping it. Allow challenges.cloudflare.com for gamsa.au, or try another browser.";
  var ts = null, ids = {};
  function turnstile(){ return ts || (ts = new Promise(function(ok, no){ window.gamsaTurnstile = function(){ ok(window.turnstile); }; var s = document.createElement("script"); s.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?onload=gamsaTurnstile&render=explicit"; s.onerror = function(){ ts = null; no(); }; document.head.appendChild(s); setTimeout(no, 15000); })); }
  function arm(f){ if (f.dataset.armed || !G.FILES.site) return; f.dataset.armed = 1; var box = $("[data-ts]", f), msg = $("[data-tsmsg]", f);
    turnstile().then(function(t){ msg.textContent = ""; ids[f.id] = t.render(box, {sitekey:G.FILES.site, size:"flexible", theme:document.documentElement.classList.contains("dark") ? "dark" : "light", "error-callback":function(){ msg.textContent = FAIL; }}); }, function(){ delete f.dataset.armed; msg.textContent = FAIL; }); }

  /* ---------- fields ---------- */
  function bad(el, t){ var f = el.closest(".f") || el.parentNode, e = $(".err", f); if (!t) { el.removeAttribute("aria-invalid"); if (e) e.remove(); return; }
    if (!e) { e = document.createElement("p"); e.className = "err"; e.id = el.id + "-e"; f.appendChild(e); } e.textContent = t; el.setAttribute("aria-invalid", "true"); var d = (el.getAttribute("aria-describedby") || "").split(" ").filter(function(x){ return x && x !== e.id; }); el.setAttribute("aria-describedby", d.concat(e.id).join(" ")); }
  function check(f){ var first = null;
    $$("input:not([type=radio]),textarea", f).forEach(function(el){ if (el.name === "website") return; var v = el.value.trim(), t = "", lab = ($("label[for=" + el.id + "]", f) || {}).firstChild; lab = lab ? lab.textContent.trim() : "this";
      if (el.required && !v) t = "Please fill in: " + lab.toLowerCase() + "."; else if (el.name === "message" && v.length < 5) t = "Please write a little more."; else if (el.type === "email" && v && !/^\S+@\S+\.\S+$/.test(v)) t = "That email address does not look right."; else if (el.name === "ahpra" && !/^PHA\d{10}$/i.test(v)) t = "A pharmacist\u2019s registration number is PHA and 10 numbers.";
      bad(el, t); if (t && !first) first = el; });
    if (first) first.focus(); return !first; }

  /* the words shown after sending */
  var DONE = {
    feedback: function(){ return "Thank you. Your message has been sent and will be read."; },
    reports: function(j){ if (j.published) return "Thank you. Your sighting is on the list now" + (j.noteRemoved ? ", without the note, because it may have held personal details" : "") + ".";
      return "Thank you. " + ({note:"A report with a note is checked before it shows.", medicine:"We could not match that medicine name, so it will be checked before it shows.", place:"We could not match that place, so it will be checked before it shows."}[j.held] || "It will be checked before it shows."); },
    pharmacy: function(j){ if (j.published) return "Thank you. Your report is live now" + (j.noteRemoved ? ", without the note, because it may have held personal details" : "") + ".";
      return j.held === "key" ? "Thank you. The report key did not match, so this report will be checked before it shows. If you have lost your key, use the contact page." : "Thank you. As this is your first report, your registration will be checked on the Ahpra register before it shows. You will be sent a report key, if you gave an email, so your next ones appear straight away."; } };
  var WHY = {personal:"Please leave out names, phone numbers, email addresses and links, then send again.", email:"That email address does not look right.", length:"Please write between 5 and 4,000 letters.", ahpra:"A pharmacist\u2019s registration number is PHA and 10 numbers.", fields:"Please check each box: web addresses, phone numbers and prices are not accepted there."};
  var ERR = {429:"Too many messages in a short time. Please wait a while and try again.", 403:"The spam check did not pass. Please try it again.", 413:"That is too long. Please shorten it."};
  $$("form[data-form]").forEach(function(f){
    var kind = f.dataset.form, say = $("[data-say]", f), btn = $("button[type=submit]", f), t0 = btn.textContent;
    f.addEventListener("focusin", function(){ arm(f); }); f.addEventListener("pointerdown", function(){ arm(f); });
    f.addEventListener("input", function(e){ if (e.target.getAttribute("aria-invalid")) bad(e.target, ""); });
    if (kind === "feedback") {
      var safe = $("[data-safe]", f), sh = function(){ safe.hidden = f.topic.value !== "safety"; }; f.addEventListener("change", sh); sh();
      var m = /[?&#]page=([^&]*)/.exec(location.search + location.hash); f._page = m ? decodeURIComponent(m[1]).slice(0, 200) : ""; try { if (!f._page && document.referrer && new URL(document.referrer).origin === location.origin) f._page = new URL(document.referrer).pathname; } catch(_){}
    }
    if (kind === "pharmacy") {   /* a pharmacist's own details, remembered on this device only */
      var me = null; try { me = JSON.parse(LS.get("prMe") || "null"); } catch(_){} var MF = ["prAhpra","prName","prPharm","prLoc","prKey"];
      if (me) { MF.forEach(function(i){ if (me[i]) $("#" + i).value = me[i]; }); $("[data-me]", f).hidden = false; }
      $("[data-forget]", f).addEventListener("click", function(){ LS.del("prMe"); MF.forEach(function(i){ $("#" + i).value = ""; }); $("[data-me]", f).hidden = true; $("#prAhpra").focus(); });
      f._keep = function(){ if (G.discreet()) return; var o = {}; MF.forEach(function(i){ o[i] = $("#" + i).value.trim(); }); LS.set("prMe", JSON.stringify(o)); $("[data-me]", f).hidden = false; };
    }
    f.addEventListener("submit", function(e){
      e.preventDefault(); say.textContent = ""; say.className = "say"; if (!check(f)) return; arm(f);
      if (!window.turnstile || ids[f.id] == null) { say.className = "say bad"; say.textContent = "The spam check is still loading. Wait a moment, then send again."; return; }
      var tok = turnstile_token(f); if (!tok) { say.className = "say bad"; say.textContent = "Please complete the check above the button."; return; }
      var o = {token:tok}; $$("input,textarea", f).forEach(function(el){ if (!el.name || (el.type === "radio" && !el.checked) || /^cf-/.test(el.name)) return; o[el.name] = el.value.trim(); });
      if (o.ahpra) o.ahpra = o.ahpra.toUpperCase(); if (o.key) o.key = o.key.toUpperCase(); if (kind === "feedback") o.page = f._page;
      btn.disabled = true; btn.textContent = "Sending\u2026";
      fetch("/api/" + kind, {method:"POST", headers:{"content-type":"application/json"}, body:JSON.stringify(o)}).then(function(r){ return r.json().catch(function(){ return {}; }).then(function(j){ if (!r.ok) { j.code = r.status; throw j; } return j; }); }).then(function(j){
        say.className = "say ok"; say.textContent = DONE[kind](j); if (f._keep) f._keep();
        $$("input:not([type=radio]),textarea", f).forEach(function(el){ if (kind !== "pharmacy" || /prMed|prNote/.test(el.id)) el.value = ""; });
        if (j.published) $$("[data-feed=" + kind + "]").forEach(feed);
      }).catch(function(j){ say.className = "say bad"; say.textContent = j && j.error === "blocked" ? "This registration cannot post reports. If that is a mistake, use the contact page." : (j && (WHY[j.error] || ERR[j.code])) || "That did not send. Check your connection and try again, or email enquiries@gamsa.au."; })
        .then(function(){ btn.disabled = false; btn.textContent = t0; try { window.turnstile.reset(ids[f.id]); } catch(_){} });
    });
  });
  function turnstile_token(f){ try { return window.turnstile.getResponse(ids[f.id]); } catch(_){ return ""; } }
})();
