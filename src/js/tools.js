/* The small tools: what a script costs, when the next dose is due, and units on blood test results. */
(function(){
  "use strict";
  var G = window.GAMSA, $ = G.$, $$ = G.$$, esc = G.esc, money = function(x){ return "$" + x.toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ","); };
  $$("form[data-tool]").forEach(function(f){ f.addEventListener("submit", function(e){ e.preventDefault(); }); });

  var c = $("#calc");
  if (c) {
    var d = G.json("ca-d"), out = $("#ca-out"), calc = function(){
      var con = $("#ca-card").value === "c", it = d.i[+$("#ca-med").value], n = +$("#ca-n").value, oth = Math.max(0, Math.min(40, +$("#ca-o").value || 0)), each = con ? d.con : it[0], net = con ? d.sc : d.sg, co = con ? d.con : d.cop;
      var month = each * n / 12 + oth * co, reach = month > 0 ? net / month : 99, yr = each * n;
      var h = '<p class="big">' + money(each) + '</p><p style="margin:.1rem 0 0">each time you fill it' + (con ? ", with a concession card" : each < d.cop ? ", because it costs less than the " + money(d.cop) + " co-payment" : ", the general co-payment") + '.</p><dl><dt>In a year (' + n + (n === 1 ? " time" : " times") + ")</dt><dd>" + money(yr) + "</dd>" + (oth ? "<dt>With your other scripts</dt><dd>" + money(month * 12) + "</dd>" : "") + "<dt>PBS Safety Net for the year</dt><dd>" + money(net) + "</dd></dl>";
      h += '<p class="small" style="margin:.7rem 0 0">' + (reach <= 12 ? "At this rate your household reaches the Safety Net after about " + Math.ceil(reach) + (Math.ceil(reach) === 1 ? " month" : " months") + " of the calendar year. After that, PBS scripts " + (con ? "are free" : "cost the concession price") + " for the rest of the year." : "On its own this does not reach the Safety Net, but every PBS script your household fills counts towards it.") + "</p>";
      out.innerHTML = h; };
    c.addEventListener("input", calc); c.addEventListener("change", calc); calc();
  }

  var p = $("#plan");
  if (p) {
    var pd = $("#pl-d"), po = $("#pl-out"), dates = [], fmt = function(x){ return x.toLocaleDateString("en-AU", {weekday:"short", day:"numeric", month:"short", year:"numeric"}); }, iso = function(x){ return x.getFullYear() + "-" + ("0" + (x.getMonth() + 1)).slice(-2) + "-" + ("0" + x.getDate()).slice(-2); };
    if (!pd.value) pd.value = iso(new Date());
    var plan = function(){
      var k = $("#pl-k").value, own = k === "w" || k === "m"; $("#pl-nw").hidden = !own; $("#pl-u").textContent = k === "m" ? "months" : "weeks";
      var m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(pd.value), n = Math.max(1, Math.min(52, +$("#pl-n").value || 1)); dates = []; if (!m) { po.innerHTML = "<p>Choose a date to see the next ones.</p>"; $("#pl-b").hidden = true; return; }
      var a = new Date(+m[1], +m[2] - 1, +m[3]), i, x;
      for (i = 1; i <= 8; i++) { if (k === "m") { x = new Date(a.getFullYear(), a.getMonth() + n * i, 1); x.setDate(Math.min(a.getDate(), new Date(x.getFullYear(), x.getMonth() + 1, 0).getDate())); } else { var days = k === "w" ? n * 7 * i : k === "3.5" ? Math.floor(i / 2) * 7 + (i % 2 ? 3 : 0) : +k * i; x = new Date(a.getFullYear(), a.getMonth(), a.getDate() + days); } dates.push(x); }
      po.innerHTML = "<p style=\"margin:0;font-weight:700\">" + (k === "3.5" ? "Your change days: " + a.toLocaleDateString("en-AU", {weekday:"long"}) + " and " + dates[0].toLocaleDateString("en-AU", {weekday:"long"}) : "The next one: " + fmt(dates[0])) + '</p><ol class="dates">' + dates.map(function(y){ return "<li>" + fmt(y) + "</li>"; }).join("") + "</ol>"; $("#pl-b").hidden = false; };
    p.addEventListener("input", plan); p.addEventListener("change", plan); plan();
    $("#pl-ics").addEventListener("click", function(){
      var st = new Date().toISOString().replace(/[-:]|\.\d+/g, ""), L = ["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Reminder//EN"]; dates.forEach(function(x, i){ var z = iso(x).replace(/-/g, ""), e = iso(new Date(x.getFullYear(), x.getMonth(), x.getDate() + 1)).replace(/-/g, ""); L.push("BEGIN:VEVENT","UID:" + st + "-" + i + "@reminder","DTSTAMP:" + st,"DTSTART;VALUE=DATE:" + z,"DTEND;VALUE=DATE:" + e,"SUMMARY:Reminder","TRANSP:TRANSPARENT","BEGIN:VALARM","ACTION:DISPLAY","DESCRIPTION:Reminder","TRIGGER:PT9H","END:VALARM","END:VEVENT"); }); L.push("END:VCALENDAR");
      var a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([L.join("\r\n") + "\r\n"], {type:"text/calendar"})); a.download = "reminders.ics"; document.body.appendChild(a); a.click(); a.remove(); setTimeout(function(){ URL.revokeObjectURL(a.href); }, 5000); G.say("Calendar file saved"); });
  }

  var sc = $("#scr");
  if (sc) {
    var scr = function(){
      var a = parseInt($("#sc-a").value, 10), has = {}, L = [], add = function(t, h, w){ L.push('<li><a href="' + h + '">' + t + "</a>: " + w + "</li>"); };
      $$("input[type=checkbox]", sc).forEach(function(x){ has[x.value] = x.checked; });
      if (!(a >= 16 && a <= 110)) { $("#sc-out").innerHTML = '<p style="margin:0">Enter your age to see which checks fit you.</p>'; return; }
      if (has.cx) { if (a >= 25 && a <= 74) add("Cervical screening", "#cervical-screening", "every 5 years. You can usually collect it yourself"); else if (a < 25) add("Cervical screening", "#cervical-screening", "starts at 25"); }
      if (has.br || has.e5) { if (a >= 50 && a <= 74) add("Breast screen", "#breast-and-chest-screening", "every 2 years, free"); else if (a >= 40) add("Breast screen", "#breast-and-chest-screening", "free if you ask. Talk it through with your GP"); else add("Breast screen", "#breast-and-chest-screening", "free from 40, and offered from 50"); }
      if (has.pr && a >= 40) add("Prostate", "#prostate-checks", "no set program. Talk with your GP, and tell them you take hormones");
      if (a >= 45 && a <= 74) add("Bowel test at home", "#bowel-lung-and-skin", "every 2 years, free");
      if (has.sm && a >= 50 && a <= 70) add("Lung scan", "#bowel-lung-and-skin", "ask your GP if your smoking history qualifies");
      if (a <= 79 && (a >= 45 || (has.di && a >= 35) || (has.at && a >= 30))) add("Heart risk check", "#heart-health", "ask your GP");
      add("Blood pressure and hormone reviews", "/monitoring", "at your usual check-ups, if you take hormones");
      $("#sc-out").innerHTML = '<p style="margin:0;font-weight:700">Checks to ask about at ' + a + '</p><ul style="margin:.5rem 0 0">' + L.join("") + "</ul>"; };
    sc.addEventListener("input", scr); sc.addEventListener("change", scr); scr();
  }

  var u = $("#units");
  if (u) {
    var conv = function(){ var e = $("#un-t").value === "e", o = $("#un-u"), v = parseFloat($("#un-v").value); o.options[0].textContent = (e ? "pg/mL" : "ng/dL") + " (overseas)"; o.options[1].textContent = (e ? "pmol/L" : "nmol/L") + " (Australia)";
      var k = e ? 3.671 : 0.0347, from = o.value === "o", r = from ? v * k : v / k, dp = r < 10 ? 1 : 0; $("#un-out").innerHTML = isNaN(v) ? "<p style=\"margin:0\">Enter a number to change it over.</p>" : '<p class="big">' + r.toLocaleString("en-AU", {maximumFractionDigits:dp}) + " " + (from ? (e ? "pmol/L" : "nmol/L") : (e ? "pg/mL" : "ng/dL")) + '</p><p style="margin:.1rem 0 0">is the same as ' + v.toLocaleString("en-AU") + " " + (from ? (e ? "pg/mL" : "ng/dL") : (e ? "pmol/L" : "nmol/L")) + ".</p>"; };
    u.addEventListener("input", conv); u.addEventListener("change", conv); conv();
  }
})();
