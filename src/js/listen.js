/* Read aloud: loaded the first time somebody presses Read aloud. The device's own voice reads the page a sentence at a time and the
   sentence is marked on the page. One utterance at a time; GEN goes up with every action, so a late event from an old utterance can
   never speak twice. Pause = stop, and Play says the same sentence again (pause()/resume() are unreliable on phones). */
(function(){
  "use strict";
  var G = window.GAMSA, $ = G.$, $$ = G.$$, synth = window.speechSynthesis, Utt = window.SpeechSynthesisUtterance, H = document.documentElement;
  /* ---- voice: Australian first, then British, then any English on the device ---- */
  var VOICE = null;
  function pick(){ var v = []; try { v = synth.getVoices() || []; } catch(_){} if (!v.length) return;
    function lg(x){ return String(x.lang || "").replace("_", "-").toLowerCase(); } function find(fn){ for (var i = 0; i < v.length; i++) if (fn(v[i])) return v[i]; return null; }
    VOICE = find(function(x){ return lg(x) === "en-au" && !/google|online|natural/i.test(x.name); }) || find(function(x){ return lg(x) === "en-au"; }) || find(function(x){ return lg(x) === "en-gb" && !/google|online/i.test(x.name); }) || find(function(x){ return lg(x) === "en-gb"; }) || find(function(x){ return lg(x) === "en-us" && x.localService; }) || find(function(x){ return /^en/.test(lg(x)); }) || null; }
  pick(); try { synth.addEventListener("voiceschanged", pick); } catch(_){}

  /* ---- what is said: citation markers out, units, ranges and names spoken plainly ---- */
  var NAMES={estradiol:"estra-dye-ol",oestradiol:"eestra-dye-ol",oestrogen:"eestrogen",oestrogens:"eestrogens",cyproterone:"sigh-pro-ter-own",
    reandron:"ree-andron",primoteston:"pry-mo-teston",estradot:"estra-dot",estraderm:"estra-derm",sandrena:"san-dreena",estrogel:"estro-jel",
    zoladex:"zola-dex",androcur:"andro-cure",androforte:"andro-for-tay",testogel:"testo-jel",testavan:"testa-van",prometrium:"pro-mee-tree-um",
    utrogestan:"you-tro-jestan",spironolactone:"spy-rono-lactone",spiractin:"spy-ractin",aldactone:"al-dactone",norethisterone:"nor-eth-isster-own",
    goserelin:"go-se-relin",eligard:"eli-gard",sustanon:"susta-non",undecanoate:"un-deck-ah-no-ate",dydrogesterone:"dye-dro-jesterone",
    femoston:"femo-ston",kliogest:"klio-jest",kliovance:"klio-vance",trisequens:"try-see-kwens",estalis:"ess-tah-lis",angeliq:"angel-eek"};
  var ACRO={PBS:"P B S",TGA:"T G A",GP:"G P",GPs:"G Ps",IM:"intramuscular",CMI:"C M I",ARTG:"A R T G",GnRH:"G N R H",LH:"L H",FSH:"F S H",
    HRT:"H R T",SA:"S A",NRS:"N R S",TTY:"T T Y",TIS:"T I S",PDF:"P D F",RSS:"R S S",SMS:"S M S",ACSQHC:"A C S Q H C",AusPATH:"Aus Path",
    WPATH:"W Path",QLife:"Q Life",NSW:"N S W",MJA:"M J A",IUD:"I U D",ID:"I D",CPI:"C P I",UV:"U V",HIV:"H I V",STI:"S T I",DVT:"D V T"};
  var MON={Jan:"January",Feb:"February",Mar:"March",Apr:"April",Jun:"June",Jul:"July",Aug:"August",Sep:"September",Sept:"September",Oct:"October",Nov:"November",Dec:"December"};
  var reN=new RegExp("\\b("+Object.keys(NAMES).join("|")+")\\b","gi"), reA=new RegExp("(^|[^\\w-])("+Object.keys(ACRO).join("|")+")(?![\\w])","g");
  function digits(s){ return s.split("").join(" "); }
  function say(s){
    s=" "+String(s||"")+" ";
    s=s.replace(/\s*\[\d+(?:\s*[,\u2013\u2014-]\s*\d+)*\]/g,"")                   /* [1], [1, 2], [3-5] */
       .replace(/[\u2190-\u21FF\u2794\u27A1\u2B05-\u2B07\u25B6\u25A0\u25B2\u25BC\u2713\u2714]/g," ")
       .replace(/\s*[\u00B7\u2022]\s*/g,", ")
       .replace(/BPharm \(Hons\)/g,"Bachelor of Pharmacy with Honours")
       .replace(/\bA\u2013Z\b/g,"A to Z").replace(/\be\.g\./g,"for example").replace(/\bi\.e\./g,"that is").replace(/\bvs\.?\s/g,"versus ").replace(/\bapprox\.\s/g,"about ")
       .replace(/(\d)\s?\u2013\s?(\d)/g,"$1 to $2").replace(/(\d)-(\d+) (weeks?|months?|years?|days?|hours?|minutes?)/g,"$1 to $2 $3")
       .replace(/\s+[\u2014\u2013]\s+|\u2014/g,", ")
       .replace(/\s&\s/g," and ")
       .replace(/(\d)\s?\u00B0C/g,"$1 degrees").replace(/\u00D7/g," times ")
       .replace(/(\d+(?:\.\d+)?)\s?(mg|mcg|\u00B5g|\u03BCg|mL)\b/g,function(m,n,u){ var w={mg:"milligram",mL:"millilitre"}[u]||"microgram"; return n+" "+w+(n==="1"?"":"s"); })
       .replace(/\bmL\b/g,"millilitres").replace(/([pnm\u00B5])mol\/L/g,function(m,p){ return ({p:"picomoles",n:"nanomoles",m:"millimoles"}[p]||"micromoles")+" per litre"; })
       .replace(/(\d)\s?c\/km/g,"$1 cents a kilometre").replace(/\/\s?24 ?h\b/g," per 24 hours")
       .replace(/\b(\d{1,2}) (Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\b/g,function(m,d,mo){ return d+" "+MON[mo]; })
       .replace(/\b1([38])00 (\d{3}) (\d{3})\b/g,function(m,a,b,c){ return (a==="3"?"thirteen hundred, ":"1 8 hundred, ")+digits(b)+", "+digits(c); })
       .replace(/\b131 (\d{3})\b/g,function(m,b){ return "1 3 1, "+digits(b); })
       .replace(/(^|[^\d,.$])000(?!\d)/g,"$1triple zero")
       .replace(/\bMed J Aust\.?/g,"Medical Journal of Australia,").replace(/\b13YARN\b/g,"13 Yarn").replace(/LGBTIQA\+/g,"L G B T I Q A plus");
    s=s.replace(reN,function(m){ return NAMES[m.toLowerCase()]; }).replace(reA,function(m,p,w){ return p+ACRO[w]; });
    return s.replace(/\s+/g," ").replace(/\s+([,.;:!?])/g,"$1").replace(/([,;:])(?:\s*[,;:])+/g,"$1").replace(/^[\s,;:]+/,"").trim();
  }

  /* ---- sentences: split at . ! ? followed by a space (never inside 37.5 or $1,748.20), never after e.g., Dr. etc.; long ones at ; : , ---- */
  var ABBR=/^(?:e\.g|i\.e|etc|Dr|Mr|Mrs|Ms|St|No|vs|approx|Prof|Jr|Sr|Vol|al|cf|p|pp)\.$/i, MAX=180;
  function sentences(t){
    var out=[], re=/[.!?\u2026]+["'\u201D\u2019)\]]*(?=\s|$)/g, st=0, m;
    while((m=re.exec(t))){
      var end=m.index+m[0].length, w=(t.slice(0,m.index+1).match(/(\S+)$/)||["",""])[1];
      if(m[0].charAt(0)==="." && ABBR.test(w)) continue;
      var nx=t.slice(end).match(/^\s+(\S)/); if(nx && /[a-z]/.test(nx[1])) continue;
      out.push([st,end]); st=end;
    }
    out.push([st,t.length]);
    var res=[];
    out.forEach(function(p){ trimPush(t,p[0],p[1],res); });
    return res;
  }
  function trimPush(t,a,b,res){
    while(a<b && /\s/.test(t.charAt(a))) a++;
    while(b>a && /\s/.test(t.charAt(b-1))) b--;
    if(b<=a || !/[A-Za-z0-9]/.test(t.slice(a,b))) return;
    if(b-a<=MAX){ res.push([a,b]); return; }
    var seg=t.slice(a,a+MAX), cut=-1, seps=["; ",": "," \u2014 ",", "," "];
    for(var i=0;i<seps.length && cut<0;i++){ var k=seg.lastIndexOf(seps[i]); if(k>50) cut=k+seps[i].length; }
    if(cut<0) cut=MAX;
    trimPush(t,a,a+cut,res); trimPush(t,a+cut,b,res);
  }
  function T(s){ return String(s || "").replace(/\s+/g, " ").trim(); }

  /* ---- the reading plan: sections, then sentences, each tied to its place on the page ---- */
  var SKIP = "script,style,noscript,template,nav,button,input,select,textarea,label,.sr,.no-print,.toc,.toc-m,.crumb,.tools,.refs,.fz,.form,.tool,.ask,.keep,.up,.hs";
  function hidden(n){ if (n.hidden || n.getAttribute("aria-hidden") === "true") return true; var cs = getComputedStyle(n); return cs.display === "none" || cs.visibility === "hidden"; }
  function plan(){
    var view = $("#main .view.on"), P = {secs:[], ch:[]}, seg = [], pre = "";
    function sec(name, el){ flush(); P.secs.push({name:T(name), el:el, at:P.ch.length}); }
    function push(t, el, r, head){ var s = say(t); if (s) P.ch.push({say:s, el:el, r:r || null, head:!!head, s:P.secs.length - 1}); }
    function flush(head){ var S = seg; seg = []; var txt = S.map(function(x){ return x.t; }).join(""); if (!/[A-Za-z0-9]/.test(txt)) { return; }
      var el = S.filter(function(x){ return x.n; })[0]; el = el ? el.n.parentElement.closest("p,li,td,th,dd,dt,h1,h2,h3,figcaption,div") : null;
      sentences(txt).forEach(function(sp, i){ push((i ? "" : pre) + txt.slice(sp[0], sp[1]), el, rng(S, sp[0], sp[1]), head); }); pre = ""; }
    function rng(S, a, b){ var pos = 0, o = null; S.forEach(function(s){ var L = s.t.length; if (s.n) { if (!o && a < pos + L) o = [s.n, Math.max(0, a - pos), s.n, 0]; if (o && b > pos) { o[2] = s.n; o[3] = Math.min(L, b - pos); } } pos += L; }); return o; }
    function walk(el){
      for (var n = el.firstChild; n; n = n.nextSibling) {
        if (n.nodeType === 3) { if (n.nodeValue) seg.push({n:n, t:n.nodeValue}); continue; }
        if (n.nodeType !== 1 || n.matches(SKIP) || n.matches("sup.cite") || hidden(n)) continue;
        var tg = n.tagName, d = getComputedStyle(n).display;
        if (tg === "svg" || tg === "SVG") continue;
        if (tg === "BR") { seg.push({n:null, t:" "}); continue; }
        if (tg === "DETAILS" && !n.open) { flush(); var sm = $("summary", n); push("Folded section: " + T(sm.textContent) + ". Open it to have it read.", sm); continue; }
        if (tg === "H2") { sec(n.textContent, n); walk(n); flush(true); continue; }
        if (tg === "FIGURE") { flush(); var ti = $(".gf-t", n), cap = $("figcaption", n); push("Diagram: " + T(ti ? ti.textContent : ""), n); if (cap) { walk(cap); flush(); } continue; }
        if (tg === "TABLE") { table(n); continue; }
        if (tg === "DT") { flush(); pre = T(n.textContent) + ": "; continue; }
        if (tg === "OL" || tg === "UL") { flush(); [].forEach.call(n.children, function(li, i){ if (hidden(li)) return; if (tg === "OL") pre = (i + 1) + ". "; walk(li); flush(); }); continue; }
        if (d === "inline" || d === "contents") { walk(n); continue; }
        flush(); walk(n); flush();
      }
    }
    function table(t){ flush(); var hd = $$("thead th", t).map(function(c){ return T(c.textContent); }); push("Table: " + (T(($("caption", t) || {}).textContent) || t.parentNode.getAttribute("aria-label") || "") + ".", t);
      $$("tbody tr", t).forEach(function(r){ [].forEach.call(r.cells, function(c, i){ var x = c.cloneNode(true); x.querySelectorAll("sup.cite,.sr").forEach(function(y){ y.remove(); }); push((i && hd[i] ? hd[i] + ": " : "") + T(x.textContent) + ".", c); }); }); }
    P.secs.push({name:"Start of the page", el:$("h1", view), at:0}); walk(view); flush();
    var N = P.secs.length - 1; if (N > 0) { var f = P.secs[1].at; P.ch.splice(f, 0, {say:"This page has " + N + (N === 1 ? " section." : " sections."), el:null, r:null, s:0}); P.secs.forEach(function(s, i){ if (i) s.at++; }); }
    return P;
  }

  /* ---- the bar at the bottom ---- */
  var bar = document.createElement("div"); bar.className = "tts"; bar.setAttribute("role", "region"); bar.setAttribute("aria-label", "Read aloud"); bar.hidden = true;
  bar.innerHTML = '<span class="t"></span><button type="button" data-a="back" aria-label="Previous section">\u23EE\uFE0E</button><button type="button" data-a="play"></button><button type="button" data-a="next" aria-label="Next section">\u23ED\uFE0E</button><button type="button" data-a="rate"></button><button type="button" data-a="stop">Stop</button>';
  document.body.appendChild(bar);
  var lab = $(".t", bar), bPlay = $("[data-a=play]", bar), bRate = $("[data-a=rate]", bar), RATES = [.8, 1, 1.25, 1.5], RATE = parseFloat(G.LS.get("ttsrate")); if (RATES.indexOf(RATE) < 0) RATE = 1;
  var P = null, pos = 0, st = "closed", GEN = 0, dog = 0, from = null, scrolled = 0, HL = null, mark = null;
  try { if (window.CSS && CSS.highlights && window.Highlight) { HL = new Highlight(); CSS.highlights.set("tts", HL); } } catch(_){ HL = null; }
  ["wheel","touchmove","keydown"].forEach(function(t){ addEventListener(t, function(e){ if (t !== "keydown" || /^(Page|Home|End|Arrow)/.test(e.key)) scrolled = Date.now(); }, {passive:true}); });
  function unmark(){ if (mark) { mark.classList.remove("tts-on"); mark = null; } if (HL) HL.clear(); }
  function show(c){ unmark(); var r = null; if (c.r && HL) try { r = document.createRange(); r.setStart(c.r[0], c.r[1]); r.setEnd(c.r[2], c.r[3]); HL.add(r); } catch(_){ r = null; } if (!r && c.el) { c.el.classList.add("tts-on"); mark = c.el; }
    if ((!r && !c.el) || Date.now() - scrolled < 4000) return; var b = (r && r.getClientRects().length ? r : c.el).getBoundingClientRect(), top = 90, bot = innerHeight - 120; if (b.top >= top && b.bottom <= bot) return; scrollTo({top:Math.max(0, scrollY + b.top - top - (bot - top) * .2), behavior:H.classList.contains("rm") || matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth"}); }
  function label(){ var c = P && P.ch[pos], s = c ? P.secs[c.s] : null; lab.textContent = st === "done" ? "Finished" : s ? s.name : "Read aloud"; bPlay.textContent = st === "playing" ? "Pause" : "Play"; bRate.textContent = RATE + "\u00D7"; bRate.setAttribute("aria-label", "Speed " + RATE + " times"); $$("[data-listen]").forEach(function(b){ b.setAttribute("aria-pressed", st === "playing" || st === "paused" ? "true" : "false"); }); }
  function hush(){ GEN++; clearTimeout(dog); try { if (synth.speaking || synth.pending) synth.cancel(); } catch(_){} }
  function speak(){
    var c = P.ch[pos]; if (!c) { st = "done"; unmark(); label(); G.say("Finished reading the page."); return; }
    var g = ++GEN, u = new Utt(c.say), began = false, t0 = Date.now(), est = 1800 + c.say.length * 95 / RATE; clearTimeout(dog); show(c); label();
    if (VOICE) u.voice = VOICE; u.lang = (VOICE && VOICE.lang) || "en-AU"; u.rate = .95 * RATE;
    function fin(){ if (g !== GEN) return; pos++; var n = P.ch[pos]; g = ++GEN; setTimeout(function(){ if (g === GEN && st === "playing") speak(); }, n && n.s !== c.s ? 380 : 40); }
    u.onstart = function(){ began = true; }; u.onend = fin; u.onerror = function(e){ if (g === GEN && !(e && /interrupted|canceled/.test(e.error))) fin(); };
    (function watch(){ dog = setTimeout(function(){ if (g !== GEN || st !== "playing") return; var busy = false; try { busy = synth.speaking || synth.pending; } catch(_){} var t = Date.now() - t0; if (busy && t < est * 2.5 + 6000) return watch(); if (busy) { try { synth.cancel(); } catch(_){} return fin(); } if (!began && t < 2500) return watch(); if (!began) { GEN++; st = "paused"; label(); G.say("Speech did not start. Press Play to try again, and check your sound is on."); return; } fin(); }, 450); })();
    window.__u = u; try { synth.speak(u); } catch(_){ }
  }
  function start(){ hush(); from = document.activeElement; P = plan(); pos = 0; if (!P.ch.length) return; st = "playing"; bar.hidden = false; H.classList.add("tts-open"); label(); speak(); bPlay.focus({preventScroll:true}); }
  function stop(){ hush(); st = "closed"; unmark(); bar.hidden = true; H.classList.remove("tts-open"); label(); G.say("Read aloud stopped."); if (from && from.isConnected) from.focus({preventScroll:true}); }
  function jump(d){ if (!P) return; var c = P.ch[Math.min(pos, P.ch.length - 1)], s = c ? c.s : 0; if (d < 0 && P.ch[pos] && pos - P.secs[s].at > 1) s++; s = Math.max(0, Math.min(P.secs.length - 1, s + d)); if (d > 0 && c && s === c.s) { pos = P.ch.length; } else pos = P.secs[s].at; scrolled = 0; st = "playing"; hush(); label(); var g = ++GEN; setTimeout(function(){ if (g === GEN) speak(); }, 70); }
  bar.addEventListener("click", function(e){ var b = e.target.closest("button"); if (!b) return; var a = b.dataset.a;
    if (a === "stop") stop(); else if (a === "back") jump(-1); else if (a === "next") jump(1);
    else if (a === "rate") { RATE = RATES[(RATES.indexOf(RATE) + 1) % RATES.length]; G.LS.set("ttsrate", String(RATE)); label(); if (st === "playing") { hush(); speak(); } }
    else if (st === "playing") { hush(); st = "paused"; label(); } else if (st === "done") { pos = 0; st = "playing"; speak(); } else { st = "playing"; hush(); speak(); } });
  /* Esc pauses, and is not marked as used, so Esc twice still leaves the site */
  addEventListener("keydown", function(e){ if (e.key === "Escape" && !e.defaultPrevented && st === "playing") { hush(); st = "paused"; label(); } });
  addEventListener("pagehide", function(){ try { synth.cancel(); } catch(_){} });
  G.listen = { toggle:function(){ if (st === "closed" || st === "done") start(); else stop(); }, plan:function(){ return plan(); }, state:function(){ return {st:st, pos:pos}; } };
})();
