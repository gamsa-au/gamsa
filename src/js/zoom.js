/* A diagram opened large, in a window of its own. */
(function(){
  "use strict";
  var G = window.GAMSA, d = null, z = 1, stage;
  function set(v){ z = Math.min(2.5, Math.max(.8, v)); stage.style.fontSize = z + "em"; stage.firstChild.style.setProperty("--zf", z); d.querySelector("[data-lvl]").textContent = Math.round(z * 100) + "%"; }
  G.zoom = function(f){
    if (!d) {
      d = document.createElement("dialog"); d.className = "win zw"; d.setAttribute("aria-labelledby", "zw-t");
      d.innerHTML = '<div class="win-h"><h2 id="zw-t"></h2><div class="zw-b"><button type="button" class="btn ghost sm" data-z="-">Smaller</button><span data-lvl aria-live="polite">100%</span><button type="button" class="btn ghost sm" data-z="+">Larger</button><button type="button" class="btn sm" data-shut>Close</button></div></div><div class="win-b"><div class="zw-s"></div></div>';
      document.body.appendChild(d); stage = d.querySelector(".zw-s");
      d.addEventListener("click", function(e){ var b = e.target.closest("button"); if (e.target === d || (b && b.hasAttribute("data-shut"))) d.close(); else if (b && b.dataset.z) set(z + (b.dataset.z === "+" ? .25 : -.25)); });
      d.addEventListener("close", function(){ document.documentElement.classList.remove("navlock"); stage.innerHTML = ""; if (d._from) d._from.focus({preventScroll:true}); });
    }
    d._from = f.querySelector("[data-zoom]");
    var t = f.querySelector(".gf-t"); d.querySelector("#zw-t").textContent = t ? t.textContent : "Diagram";
    var c = f.cloneNode(true); c.querySelectorAll("[data-zoom]").forEach(function(x){ x.remove(); });
    /* the copy needs ids of its own */
    var h = c.outerHTML.replace(/\bgf([a-z0-9]+)-/g, "gfz$1-"); stage.innerHTML = h; document.documentElement.classList.add("navlock"); d.showModal(); set(1);
  };
})();
