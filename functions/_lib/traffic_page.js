// The "Visits and downloads" page (/admin/traffic, Dec 2026). Served by functions/admin/traffic.js with a fresh nonce for
// its one <style> and one <script>; the colours are the hub's. Its numbers: /admin/api/traffic (functions/_lib/traffic.js)
// and, for the week-by-week chart, data/analytics.json on GitHub. No outside code; bars are plain elements sized from
// script (the page's Content-Security-Policy refuses style="..." in the HTML).
// A day is picked by tapping its column; every chart is also in the table at the bottom.
const CSS = `
@font-face{font-family:"Public Sans";font-style:normal;font-weight:100 900;font-display:swap;src:url(/fonts/public-sans-latin-wght-normal.woff2) format("woff2")}
@font-face{font-family:"Plus Jakarta Sans";font-style:normal;font-weight:200 800;font-display:swap;src:url(/fonts/plus-jakarta-sans-latin-wght-normal.woff2) format("woff2")}
:root{--bg:#EDF5F9;--sf:#fff;--so:#E1EDF3;--ln:#D3E2EA;--l2:#B4CAD5;--ink:#0D2430;--i2:#4A5E6A;--ac:#0B5D7A;--on-ac:#fff;--fc:#D63C72;--pk:#F7B6C3;--v:#1583B8;--v2:#A9D3E8;--d:#B8245B;--dg:#B3261E;--dp:"Plus Jakarta Sans","Public Sans",system-ui,sans-serif}
@media (prefers-color-scheme:dark){:root{--bg:#0E1A21;--sf:#132129;--so:#1B2F3A;--ln:#263944;--l2:#3B5564;--ink:#EAF2F6;--i2:#A9BDC8;--ac:#7FD3F5;--on-ac:#06202B;--fc:#F4879F;--v:#2B8FC0;--v2:#1F4E66;--d:#E8688F;--dg:#FF9C90;color-scheme:dark}}
*{box-sizing:border-box}[hidden]{display:none!important}
body{margin:0;background:var(--bg);color:var(--ink);font:400 1rem/1.5 "Public Sans",system-ui,sans-serif;-webkit-text-size-adjust:100%;font-variant-numeric:tabular-nums}
a{color:var(--ac);text-underline-offset:3px}:focus-visible{outline:3px solid var(--fc);outline-offset:2px}
button{font:inherit;color:inherit}
header{background:var(--sf)}.in{max-width:1120px;margin:0 auto;padding:0 24px}
.top{display:flex;flex-wrap:wrap;align-items:center;gap:0 18px;padding-top:14px;padding-bottom:10px}.brand{font:800 1.25rem var(--dp);margin:0 auto 0 0}
.top a{font-weight:600;min-height:44px;display:inline-flex;align-items:center}
.flag{height:4px;background:linear-gradient(90deg,#5BCEFA 0 20%,var(--pk) 20% 40%,#fff 40% 60%,var(--pk) 60% 80%,#5BCEFA 80%)}
h1,h2,h3{font-family:var(--dp);font-weight:800;line-height:1.25;margin:0;letter-spacing:-.01em}
.head{display:flex;flex-wrap:wrap;align-items:end;gap:12px 24px;margin:28px 0 16px}.head>div:first-child{margin-right:auto}
h1{font-size:1.75rem}.sub{margin:4px 0 0;color:var(--i2);font-size:.9375rem}
.seg{display:flex;padding:4px;border-radius:999px;background:var(--so)}
.seg button{border:0;background:none;min-height:40px;padding:0 16px;border-radius:999px;font-weight:600;white-space:nowrap;cursor:pointer}
.seg button[aria-pressed="true"]{background:var(--ac);color:var(--on-ac)}
.grid{display:grid;gap:16px;grid-template-columns:repeat(12,minmax(0,1fr));padding-bottom:40px}
.card{grid-column:span 12;background:var(--sf);border:1px solid var(--ln);border-radius:18px;padding:20px 24px;min-width:0}
.kpi{grid-column:span 3;padding:16px 20px}.half{grid-column:span 6}.third{grid-column:span 4}
.kpi p{margin:0;color:var(--i2);font-size:.9375rem}.kpi b{display:block;font:800 2.5rem/1.15 var(--dp);color:var(--ink);letter-spacing:-.02em}
.kpi .k{display:flex;align-items:center;gap:8px;font-weight:600;color:var(--ink)}
.dot{flex:none;width:12px;height:12px;border-radius:4px;background:var(--v)}.dot.pv{background:var(--v2)}.dot.dl{background:var(--d)}.dot.ln{background:var(--i2)}
.ch{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 16px;margin-bottom:14px}.ch h2{font-size:1.125rem;margin-right:auto}
.lg{display:inline-flex;align-items:center;gap:6px;font-size:.875rem;color:var(--i2)}
.plot{position:relative;display:grid;grid-template-columns:2.25rem minmax(0,1fr);column-gap:8px}
.pt{grid-column:2;margin:0 0 4px;font-size:.875rem;font-weight:600}
.ax{position:relative}.ax span{position:absolute;right:0;transform:translateY(50%);font-size:.75rem;color:var(--i2);line-height:1}
.area{position:relative;border-bottom:1px solid var(--l2)}.area.v{height:190px}.area.d{height:100px}.area.w{height:150px}
.gl{position:absolute;left:0;right:0;border-top:1px solid var(--ln)}
.cols{position:absolute;inset:0;display:flex}
.col{position:relative;flex:1 1 0;min-width:0;height:100%;border:0;padding:0;background:none;cursor:pointer;display:flex;flex-direction:column;justify-content:flex-end;align-items:center}
div.col{cursor:default}.col:focus-visible{outline-offset:-2px;z-index:2}
.col.on,.col.hov{background:var(--so)}
.bar{width:min(68%,26px);min-width:3px}.bar.v{background:var(--v)}.bar.p{background:var(--v2)}.bar.d{background:var(--d)}
.col.since::before{content:"";position:absolute;inset:0 auto 0 -1px;border-left:2px dashed var(--i2)}.bar.tip{border-radius:4px 4px 0 0}.bar.p+.bar.v{border-top:2px solid var(--sf)}.col.on .bar.p+.bar.v,.col.hov .bar.p+.bar.v{border-top-color:var(--so)}
.none{width:min(68%,26px);height:14px;border:1px dashed var(--l2);border-bottom:0;border-radius:4px 4px 0 0}
.num{font-size:.75rem;line-height:1.3;color:var(--i2)}.col.on .num{color:var(--ink);font-weight:700}
.xs{grid-column:2;display:flex}.xs span{flex:1 1 0;min-width:0;text-align:center;font-size:.75rem;line-height:1.25;color:var(--i2);padding-top:4px;white-space:nowrap}.xs.sp span:last-child{display:flex;justify-content:flex-end}.xs span.on{color:var(--ink);font-weight:700}
.gap{grid-column:1/-1;height:18px}
.day{margin-top:18px;padding:16px 20px;border-radius:12px;background:var(--so);display:grid;gap:8px 28px;grid-template-columns:repeat(auto-fit,minmax(13rem,1fr))}
.day h3{grid-column:1/-1;font-size:1.0625rem}.day h4{margin:0 0 4px;font-size:.875rem;font-weight:600;color:var(--i2)}
.day ul{list-style:none;margin:0;padding:0}.day li{display:flex;gap:10px;padding:3px 0;font-size:.9375rem;overflow-wrap:anywhere}.day li b{min-width:1.5rem;text-align:right}
.heat{overflow-x:auto;overscroll-behavior-x:contain;position:relative}
table{border-collapse:separate;border-spacing:2px;width:100%}
.hm th{font-weight:400;font-size:.75rem;color:var(--i2);text-align:center;padding:0;line-height:1.25}
.hm th.f{position:sticky;left:0;z-index:1;background:var(--sf);font-size:.9375rem;color:var(--ink);text-align:left;padding:4px 12px 4px 0;line-height:1.3;overflow-wrap:break-word}
.hm td{height:32px;border-radius:5px;background:var(--so);text-align:center;font-size:.8125rem;padding:0}
.hm.many td{height:28px;border-radius:3px}.hm{table-layout:fixed}.hm th i{font-style:normal;display:inline-block;margin:0 -24px;white-space:nowrap}.hm td.t{background:none;font-weight:700;font-size:1rem;text-align:right}
.hm td.on{outline:2px solid var(--ink);outline-offset:-1px}
.br{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 12px;list-style:none;margin:0;padding:0}
.br li{display:contents}.br .n{font-size:.9375rem;overflow-wrap:anywhere}.br .q{font-weight:700;text-align:right}
.br .tr{grid-column:1/-1;height:8px;border-radius:4px;background:var(--so);margin-bottom:9px;overflow:hidden}.br .tr i{display:block;height:100%;border-radius:4px;background:var(--v);min-width:3px}.br.ln .tr i{background:var(--i2)}
.br .m{color:var(--i2);font-size:.8125rem;margin-left:6px}
.note{margin:12px 0 0;color:var(--i2);font-size:.875rem;max-width:75ch}.bad{color:var(--dg);font-weight:600}
.lk{border:0;background:none;padding:0;min-height:44px;color:var(--ac);font-weight:600;text-decoration:underline;text-underline-offset:3px;cursor:pointer}
details summary{cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center;color:var(--ac)}
.tb{overflow-x:auto}.tb table{border-spacing:0;font-size:.9375rem}.tb th,.tb td{text-align:right;padding:6px 10px;border-top:1px solid var(--ln);white-space:nowrap}.tb th:first-child{text-align:left}.tb td:last-child,.tb th:last-child{text-align:left;white-space:normal}
#tip{position:fixed;z-index:9;pointer-events:none;background:var(--ink);color:var(--bg);border-radius:10px;padding:8px 12px;font-size:.875rem;line-height:1.4;max-width:260px}
#tip b{display:block}
@media (max-width:56rem){.kpi{grid-column:span 6}.half,.third{grid-column:span 12}}
@media (max-width:40rem){.in{padding:0 14px}.card{padding:16px}.kpi b{font-size:2rem}.grid{gap:10px}.head{margin-top:20px}.seg{width:100%}.seg button{flex:1 1 auto;padding:0 4px}.day{grid-template-columns:1fr;padding:14px 16px}.hm th.f{font-size:.8125rem;padding-right:8px}.area.v{height:160px}.num.x{display:none}.plot{grid-template-columns:1.5rem minmax(0,1fr)}}
@media print{body{background:#fff}.seg,.top a,#tip{display:none}.card{break-inside:avoid}}
`;

const SCRIPT = String.raw`(function(){'use strict';
var ACCESS=document.body.getAttribute('data-mode')==='access',TZ='Australia/Adelaide';
var $=function(id){return document.getElementById(id);},D=null,W=null,N=14,PICK=null,ALL=false,ROWS=12;
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e;}
function add(p){for(var i=1;i<arguments.length;i++)if(arguments[i])p.appendChild(arguments[i]);return p;}
function fmt(n){return Number(n).toLocaleString('en-AU');}
function one(n,w){return fmt(n)+' '+w+(n===1?'':'s');}
function noon(d){return new Date(d+'T12:00:00Z');}
function shift(d,n){var x=noon(d);x.setUTCDate(x.getUTCDate()+n);return x.toISOString().slice(0,10);}
function say(d,o){return noon(d).toLocaleDateString('en-AU',Object.assign({timeZone:'UTC'},o));}
var LONG={weekday:'long',day:'numeric',month:'long'},SHORT={day:'numeric',month:'short'};
function sum(a,i){return a.reduce(function(n,r){return n+r[i];},0);}
function range(from,to){var o=[];for(var d=from;d<=to;d=shift(d,1))o.push(d);return o;}
function group(rows,k,n){var m={};rows.forEach(function(r){m[r[k]]=(m[r[k]]||0)+r[n];});return Object.keys(m).map(function(x){return [x,m[x]];}).sort(function(a,b){return b[1]-a[1]||(a[0]<b[0]?-1:1);});}
function tidy(s){s=s.replace(/\.(pdf|zip)$/i,'').replace(/-/g,' ');return s.charAt(0).toUpperCase()+s.slice(1);}
function fileName(p){return D.labels[p]||tidy(p.split('/').pop());}
function pageName(p){if(p==='/')return 'Home';return p.split('/').filter(Boolean).map(tidy).join(' › ');}
function site(h){if(!h)return 'Typed in, saved or unknown';var m=[[/(^|\.)facebook\.com$/,'Facebook'],[/(^|\.)instagram\.com$/,'Instagram'],[/(^|\.)google\./,'Google'],[/(^|\.)bing\.com$/,'Bing'],[/(^|\.)duckduckgo\.com$/,'DuckDuckGo'],[/(^|\.)linkedin\.com$/,'LinkedIn'],[/(^|\.)yandex\./,'Yandex'],[/chatgpt\.com$/,'ChatGPT'],[/(^|\.)reddit\.com$/,'Reddit']];for(var i=0;i<m.length;i++)if(m[i][0].test(h))return m[i][1];return h.replace(/^www\./,'');}
function country(c){try{return new Intl.DisplayNames(['en-AU'],{type:'region'}).of(c)||c;}catch(e){return c;}}
function nice(m){if(m<=4)return {top:4,step:2};var p=Math.pow(10,Math.floor(Math.log10(m))),s=[.2,.25,.5,1,2,2.5,5].map(function(x){return x*p;}).filter(function(x){return x>=1&&x%1===0&&m/x<=4;})[0]||p;return {top:Math.ceil(m/s)*s,step:s};}

// ---- tooltip (mouse only; a tap or the keyboard picks the day instead) ----
var tip=$('tip');
function hover(e,lines){e.addEventListener('pointermove',function(ev){if(ev.pointerType==='touch')return;tip.textContent='';lines().forEach(function(t,i){tip.appendChild(el(i?'span':'b','',t));if(i)tip.appendChild(document.createElement('br'));});tip.hidden=false;var w=tip.offsetWidth,h=tip.offsetHeight;tip.style.left=Math.max(8,Math.min(ev.clientX+14,innerWidth-w-8))+'px';tip.style.top=(ev.clientY-h-14<8?ev.clientY+18:ev.clientY-h-14)+'px';});e.addEventListener('pointerleave',function(){tip.hidden=true;});}

// ---- one bar panel: items {k,parts:[[class,n]],none,label,lines()} on a shared scale ----
function panel(box,cls,title,items,every,pick){
  var max=0;items.forEach(function(x){max=Math.max(max,x.parts.reduce(function(n,p){return n+p[1];},0));});
  var s=nice(max),top=s.top*1.08,ax=el('div','ax'),ar=el('div','area '+cls),cols=el('div','cols');
  if(title)add(box,el('p','pt',title));
  for(var g=0;g<=s.top;g+=s.step){var l=el('span','',fmt(g));l.style.bottom=(g/top*100)+'%';ax.appendChild(l);if(g){var q=el('div','gl');q.style.bottom=(g/top*100)+'%';ar.appendChild(q);}}
  items.forEach(function(x){
    var c=el(pick?'button':'div','col'+(pick&&x.k===PICK?' on':'')+(x.since?' since':'')),tot=x.parts.reduce(function(n,p){return n+p[1];},0),first=true;
    c.setAttribute('data-k',x.k);
    if(pick){c.type='button';c.setAttribute('aria-label',x.lines().join(', '));c.setAttribute('aria-pressed',String(x.k===PICK));c.addEventListener('click',function(){PICK=x.k;var id=cls;draw();var b=document.querySelector('.area.'+id+' .col[data-k="'+x.k+'"]');if(b)b.focus({preventScroll:true});});}
    if(x.none)c.appendChild(el('span','none'));
    else{if(tot&&items.length<=16)c.appendChild(el('span','num',fmt(tot)));
      x.parts.forEach(function(p){if(!p[1])return;var b=el('span','bar '+p[0]+(first?' tip':''));first=false;b.style.height=(p[1]/top*100)+'%';c.appendChild(b);});}
    hover(c,x.lines);
    c.addEventListener('pointerenter',function(){mark(x.k,true);});c.addEventListener('pointerleave',function(){mark(x.k,false);});
    cols.appendChild(c);});
  add(ar,cols);add(box,ax,ar);
  if(every){var xs=el('div','xs'+(every>1?' sp':''));xs.setAttribute('aria-hidden','true');items.forEach(function(x,i){xs.appendChild(el('span',pick&&x.k===PICK?'on':'',(items.length-1-i)%every?'':x.label));});add(box,xs);}
}
function mark(k,on){document.querySelectorAll('#days .col').forEach(function(c){if(c.getAttribute('data-k')===k)c.classList.toggle('hov',on);});}

function bars(id,list,max,unit,extra){
  var u=$(id);u.textContent='';if(!list.length){add(u,el('li','note','Nothing recorded in these days.'));return;}
  var rest=list.slice(max),top=list[0][1];list.slice(0,max).forEach(function(r){var li=el('li'),n=el('span','n',r[0]),t=el('span','tr'),i=el('i');if(extra&&extra(r))add(n,el('span','m',extra(r)));i.style.width=(r[1]/top*100)+'%';add(t,i);add(li,n,el('span','q',fmt(r[1])),t);u.appendChild(li);});
  if(rest.length)add(u,el('li','note','and '+one(sum(rest,1),unit)+' across '+rest.length+' more'));
}
// Since this day robots are left out of the downloads (robots.js), so numbers from before it are not compared with later ones.
var CLEAN='2026-12-29';
function kpi(id,now,was,note){$(id).textContent=now==null?'–':fmt(now);$(id+'2').textContent=note||(was==null?'':was===now?'Same as the '+N+' days before':fmt(was)+' in the '+N+' days before');}

function draw(){
  var today=D.today,firsts=[D.days[0]&&D.days[0][0],D.files[0]&&D.files[0][0]].filter(Boolean).sort();
  var from=N?shift(today,1-N):(firsts[0]||today),list=range(from,today),many=list.length>31;
  if(PICK&&(PICK<from||PICK>today))PICK=null;
  var inR=function(r){return r[0]>=from;},T={},F={},O={};
  D.days.forEach(function(r){T[r[0]]=r;});
  var files=D.files.filter(inR),direct=D.direct.filter(inR),links=D.links.filter(inR),det=D.detail.filter(inR),days=D.days.filter(inR);
  files.forEach(function(r){(F[r[0]]=F[r[0]]||[]).push(r);});direct.forEach(function(r){(O[r[0]]=O[r[0]]||[]).push(r);});
  var start=D.days.length?D.days[0][0]:null;

  $('when').textContent=say(from,SHORT)+' to '+say(today,SHORT)+'. Tap a day to see what happened on it.';
  // headline numbers, compared only when the earlier stretch was recorded too
  var pf=shift(from,-list.length),prev=function(a){return a.filter(function(r){return r[0]>=pf&&r[0]<from;});};
  var okT=N&&start&&start<=pf,okF=N&&D.files.length&&D.files[0][0]<=pf,late=start&&start>from?'Counted by day since '+say(start,SHORT):null;
  kpi('kV',days.length?sum(days,2):null,okT?sum(prev(D.days),2):null,late);kpi('kP',days.length?sum(days,1):null,okT?sum(prev(D.days),1):null,late);
  var ever=N?null:'Since '+say(from,SHORT);
  var od=sum(direct,2),mixed=from<CLEAN;kpi('kD',sum(files,2),okF&&(pf>=CLEAN||today<CLEAN)?sum(prev(D.files),2):null,(od?'Plus '+fmt(od)+' opened directly'+(mixed||ever?'. ':''):'')+(mixed?'Includes robots before '+say(CLEAN,SHORT):ever||''));kpi('kL',sum(links,2),okF?sum(prev(D.links),2):null,ever);

  // day by day
  var box=$('days');box.textContent='';
  function lines(d){var t=T[d],n=sum(F[d]||[],2);return [say(d,LONG)].concat(t?[(t[3]?'about ':'')+one(t[2],'visit'),(t[3]?'about ':'')+one(t[1],'page view')]:['visits not recorded'],[one(n,'download')],O[d]?[fmt(sum(O[d],2))+' opened directly']:[]);}
  var every=list.length<=16?1:Math.ceil(list.length/3),lab=function(d){return list.length<=16?say(d,{day:'numeric'}):say(d,SHORT);};
  var item=function(d,parts,none){return {k:d,parts:parts,none:none,label:lab(d),lines:function(){return lines(d);}};};
  panel(box,'v','Visits and page views',list.map(function(d){var t=T[d];return item(d,t?[['p',t[1]-t[2]],['v',t[2]]]:[],!t);}),0,true);
  add(box,el('div','gap'));
  panel(box,'d','Downloads',list.map(function(d){var x=item(d,[['d',sum(F[d]||[],2)]],false);x.since=d===CLEAN&&d>from;return x;}),every,true);
  $('gapNote').hidden=!list.some(function(d){return !T[d];});

  // the picked day
  var dy=$('day');dy.hidden=!PICK;dy.textContent='';
  if(PICK){var on=function(k){return D.detail.filter(function(r){return r[0]===PICK&&r[1]===k;});};
    add(dy,el('h3','',lines(PICK).join(' · ')));
    [['Downloads',(F[PICK]||[]).map(function(r){return [fileName(r[1]),r[2]];}).sort(function(a,b){return b[1]-a[1];}),'No downloads'],
     ['Opened directly',(O[PICK]||[]).map(function(r){return [fileName(r[1]),r[2]];}).sort(function(a,b){return b[1]-a[1];}),''],
     ['Most viewed pages',group(on('page').map(function(r){return [pageName(r[2]),r[3]];}),0,1).slice(0,8),'Not recorded'],
     ['Visits came from',group(on('from').map(function(r){return [site(r[2]),r[4]];}),0,1).slice(0,8),'Not recorded']].forEach(function(b){if(!b[1].length&&!b[2])return;
      var d=el('div'),u=el('ul');add(d,el('h4','',b[0]));b[1].forEach(function(r){u.appendChild(add(el('li'),el('b','',fmt(r[1])),el('span','',r[0])));});if(!b[1].length)add(u,el('li','',b[2]));add(dy,add(d,u));});}

  // which files, on which days (whole weeks when there are more than 31 days)
  var tb=$('heat');tb.textContent='';tb.className='hm'+(list.length>16?' many':'');
  var cols=many?[]:list.map(function(d){return [d,d];});
  if(many)for(var e=today;e>=from;e=shift(e,-7))cols.unshift([shift(e,-6)<from?from:shift(e,-6),e]);
  var fl=group(files,1,2),peak=1,cell={};
  files.forEach(function(r){for(var i=0;i<cols.length;i++)if(r[0]>=cols[i][0]&&r[0]<=cols[i][1]){var k=r[1]+'|'+i;cell[k]=(cell[k]||0)+r[2];peak=Math.max(peak,cell[k]);}});
  $('hU').textContent=many?'Each square is a week.':'Each square is a day.';
  var small=innerWidth<640,fw=small?136:300,cw=list.length<=16||many?28:16,cg=el('colgroup'),c1=el('col'),c3=el('col');c1.style.width=fw+'px';c3.style.width='44px';add(cg,c1);cols.forEach(function(){cg.appendChild(el('col'));});add(cg,c3);tb.appendChild(cg);tb.style.minWidth=(fw+44+cols.length*(cw+2))+'px';
  var hr=add(el('tr'),el('th','f',''));cols.forEach(function(c,i){var th=add(el('th'),el('i','',(many?small&&(cols.length-1-i)%2:list.length>16&&(cols.length-1-i)%5)?'':many?say(c[1],SHORT):lab(c[0])));th.scope='col';hr.appendChild(th);});
  add(hr,el('th','','Total'));add(tb,add(el('thead'),hr));var body=el('tbody');
  (ALL?fl:fl.slice(0,ROWS)).forEach(function(f){var tr=el('tr'),th=el('th','f',fileName(f[0]));th.scope='row';tr.appendChild(th);
    cols.forEach(function(c,i){var n=cell[f[0]+'|'+i]||0,td=el('td',!many&&c[0]===PICK?'on':'',n&&(list.length<=16||many)?String(n):'');
      var w=many?say(c[0],SHORT)+' to '+say(c[1],SHORT):say(c[0],LONG);
      if(n){var a=Math.round(25+75*n/peak);td.style.background='color-mix(in srgb,var(--d) '+a+'%,var(--sf))';td.style.color=a>55?'var(--sf)':'var(--ink)';}
      hover(td,function(){return [fileName(f[0]),w,one(n,'download')];});tr.appendChild(td);});
    tr.appendChild(el('td','t',fmt(f[1])));body.appendChild(tr);});
  add(tb,body);$('hNone').hidden=!!fl.length;$('hBots').hidden=from>=CLEAN;
  var m=$('hMore');m.hidden=fl.length<=ROWS;m.textContent=ALL?'Show fewer files':'Show all '+fl.length+' files';
  var hb=$('heatBox');hb.scrollLeft=hb.scrollWidth;

  // ranked lists
  bars('pages',group(det.filter(function(r){return r[1]==='page';}).map(function(r){return [pageName(r[2]),r[3]];}),0,1),10,'view');
  bars('from',group(det.filter(function(r){return r[1]==='from'&&r[4];}).map(function(r){return [site(r[2]),r[4]];}),0,1),8,'visit');
  bars('lands',group(det.filter(function(r){return r[1]==='country'&&r[4];}).map(function(r){return [country(r[2]),r[4]];}),0,1),6,'visit');
  bars('devs',group(det.filter(function(r){return r[1]==='device'&&r[4];}).map(function(r){return [{desktop:'Computer',mobile:'Phone',tablet:'Tablet'}[r[2]]||tidy(r[2]),r[4]];}),0,1),4,'visit');
  var last={};links.forEach(function(r){last[r[1]]=r[0];});
  bars('refs',group(links,1,2),10,'visit',function(r){return 'last '+say(last[r[0]],SHORT);});

  // the same numbers as a table
  var t=$('tbl');t.textContent='';var h=el('tr');['Day','Visits','Page views','Downloads','Which files','Opened directly'].forEach(function(x){h.appendChild(el('th','',x));});add(t,h);
  list.slice().reverse().forEach(function(d){var r=T[d],f=(F[d]||[]).slice().sort(function(a,b){return b[2]-a[2];}),o=O[d]||[],nm=function(x){return fileName(x[1])+(x[2]>1?' ×'+x[2]:'');},tr=el('tr'),th=el('th','',say(d,{weekday:'short',day:'numeric',month:'short'}));th.scope='row';add(tr,th);
    [r?fmt(r[2]):'–',r?fmt(r[1]):'–',fmt(sum(f,2)),f.map(nm).join(', '),o.map(nm).join(', ')].forEach(function(x){tr.appendChild(el('td','',x));});add(t,tr);});
}

function weeks(){
  var box=$('weeks');box.textContent='';var w=(W||[]).filter(function(x){return x&&/^\d{4}-\d\d-\d\d$/.test(x.week);}).sort(function(a,b){return a.week<b.week?-1:1;});
  while(w.length&&!w[0].pageViews)w.shift();
  if(!w.length){add(box,el('p','note','The weekly numbers could not be loaded from GitHub just now.'));return;}
  var by={};w.forEach(function(x){by[x.week]=x;});var all=[];for(var d=w[0].week;d<=w[w.length-1].week;d=shift(d,7))all.push(d);all=all.slice(-26);
  panel(box,'w','',all.map(function(d){var x=by[d];return {k:d,none:!x,parts:x?[['p',x.pageViews-x.visits],['v',x.visits]]:[],label:say(d,SHORT),lines:function(){return ['Week of '+say(d,SHORT)].concat(x?[one(x.visits,'visit'),one(x.pageViews,'page view')]:['Not recorded']);}};}),Math.ceil(all.length/(innerWidth<640?5:12)),false);
  var s=w[w.length-1].speed;$('speed').textContent=s&&s.lcpP75Seconds!=null?'Page speed last week: '+(s.slow?'slow. ':'good. ')+'Three in four page loads showed their main content within '+s.lcpP75Seconds+' seconds (2.5 or less is good).':'';
}

function fail(m,link){var p=$('msg');p.hidden=false;p.className='bad';p.textContent=m;if(link){p.appendChild(document.createTextNode(' '));var a=el('a','',link[1]);a.href=link[0];p.appendChild(a);}}
function load(){
  var h={};if(!ACCESS){var t='';try{t=sessionStorage.getItem('gamsaAdminToken')||'';}catch(e){}if(t)h.Authorization='Bearer '+t;}
  fetch('/admin/api/traffic',{credentials:'same-origin',headers:h,cache:'no-store'}).then(function(r){return r.json().then(function(j){j.status=r.status;return j;});}).then(function(j){
    if(!j.ok){if(j.status===401)fail(ACCESS?'Your sign-in has run out. Reload the page to sign in again.':'This page needs the admin key.',ACCESS?null:['/admin','Open the review inbox, paste the key there, then come back in the same tab.']);else fail('The numbers could not load. Wait a minute, then reload the page.');return;}
    D=j;$('msg').hidden=true;$('main').hidden=false;$('at').textContent='Read '+new Date(j.at).toLocaleTimeString('en-AU',{timeZone:TZ,hour:'numeric',minute:'2-digit'})+' Adelaide time.';
    if(!PICK){var f=j.files.filter(function(r){return r[0]<=j.today;});PICK=f.length?f[f.length-1][0]:null;}
    draw();
  }).catch(function(){fail('The numbers could not load. Check the internet connection, then reload the page.');});
  fetch('https://raw.githubusercontent.com/gamsa-au/gamsa/main/data/analytics.json',{cache:'no-store'}).then(function(r){return r.json();}).then(function(j){W=j.weeks;weeks();}).catch(weeks);
}
document.querySelectorAll('.seg button').forEach(function(b){b.addEventListener('click',function(){N=Number(b.getAttribute('data-n'));document.querySelectorAll('.seg button').forEach(function(x){x.setAttribute('aria-pressed',String(x===b));});if(D)draw();});});
document.addEventListener('visibilitychange',function(){if(!document.hidden&&D&&Date.now()-Date.parse(D.at)>9e5)load();});
$('hMore').addEventListener('click',function(){ALL=!ALL;draw();});
load();
})();`;

const kpi = (id, dot, name) => `<div class="card kpi"><p class="k"><span class="dot ${dot}"></span>${name}</p><b id="${id}">–</b><p id="${id}2"></p></div>`;
const LEGEND = `<span class="lg"><span class="dot"></span>Visits</span><span class="lg"><span class="dot pv"></span>More pages in the same visits</span>`;

export const TRAFFIC_PAGE = `<!doctype html><html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex, nofollow"><meta name="referrer" content="no-referrer"><title>GAMSA visits and downloads</title>
<style nonce="{{nonce}}">${CSS}</style></head><body data-mode="{{mode}}">
<header><div class="in top"><p class="brand">GAMSA admin</p><a href="/admin/hub">Hub</a><a href="/admin">Review inbox</a><a href="/admin/guide">Handover guide</a>{{signout}}</div><div class="flag"></div></header>
<main class="in">
<div class="head"><div><h1>Visits and downloads</h1><p class="sub" id="when">Loading…</p></div>
<div class="seg" role="group" aria-label="How many days"><button type="button" data-n="7" aria-pressed="false">7 days</button><button type="button" data-n="14" aria-pressed="true">14 days</button><button type="button" data-n="30" aria-pressed="false">30 days</button><button type="button" data-n="0" aria-pressed="false">All</button></div></div>
<p id="msg" role="status" hidden></p>
<div class="grid" id="main" hidden>
${kpi("kV", "", "Visits")}${kpi("kP", "pv", "Page views")}${kpi("kD", "dl", "Downloads")}${kpi("kL", "ln", "Visits from links you sent")}
<section class="card"><div class="ch"><h2>Day by day</h2>${LEGEND}<span class="lg"><span class="dot dl"></span>Downloads</span></div>
<div class="plot" id="days"></div><p class="note" id="gapNote" hidden>A dashed box is a day with no saved visit numbers.</p><div class="day" id="day" aria-live="polite" hidden></div></section>
<section class="card"><div class="ch"><h2>Which files, and when</h2><span class="lg" id="hU"></span></div>
<div class="heat" id="heatBox" tabindex="0" role="region" aria-label="Downloads per file and day"><table id="heat"></table></div><p class="note" id="hNone" hidden>No downloads in these days.</p>
<button type="button" class="lk" id="hMore" hidden></button>
<p class="note" id="hBots">Robots are left out from 29 December (the dashed line in the chart). Before that many downloads were robots, most of all for the pharmacy visit checklist and the PBS card. Those days can't be cleaned, because only daily totals were kept.</p></section>
<section class="card half"><div class="ch"><h2>Most viewed pages</h2><span class="lg">page views</span></div><ul class="br" id="pages"></ul></section>
<section class="card half"><div class="ch"><h2>Where visits come from</h2><span class="lg">visits</span></div><ul class="br" id="from"></ul></section>
<section class="card third"><div class="ch"><h2>Countries</h2><span class="lg">visits</span></div><ul class="br" id="lands"></ul></section>
<section class="card third"><div class="ch"><h2>Devices</h2><span class="lg">visits</span></div><ul class="br" id="devs"></ul></section>
<section class="card third"><div class="ch"><h2>Links you sent</h2><span class="lg">visits</span></div><ul class="br ln" id="refs"></ul></section>
<section class="card"><div class="ch"><h2>Week by week</h2>${LEGEND}</div><div class="plot" id="weeks"></div><p class="note" id="speed"></p></section>
<section class="card"><details><summary>Show the days as a table</summary><div class="tb"><table id="tbl"></table></div></details>
<p class="note">A visit is someone arriving from outside the site; page views count every page opened. Both come from Cloudflare, without cookies, and are saved here every 3 hours. The site counts downloads itself, straight away: a download is someone pressing the file's link on gamsa.au, and &ldquo;opened directly&rdquo; is a file opened from somewhere else, such as Google, an email or a QR code. Robots are left out as far as they can be told apart. Everything is totals only. Days are Adelaide days, except downloads before 28 December, which changed day at 10:30 am. <span id="at"></span></p></section>
</div></main><div id="tip" hidden></div><script nonce="{{nonce}}">${SCRIPT}</script></body></html>`;
