/* The visitor's saved settings, before the page is drawn: the same keys and classes as template.html's first script. */
(function(){try{var c=document.documentElement.classList,g=function(k){return localStorage.getItem("gamsa."+k)},v=g("theme"),t=g("ts");
if(v==="dark"||(!v&&matchMedia("(prefers-color-scheme: dark)").matches))c.add("dark");
if(g("hc")==="1")c.add("hc");
if(t==="1.25")c.add("ts125");if(t==="1.5")c.add("ts150");if(t==="1.75")c.add("ts175");}catch(e){}})();
