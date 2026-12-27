/* Explore GAMSA (/explore): the page script. Every page of the site has a room and a spot in the clinic; the list,
   the medicine boxes, the supply board and the costs questions come from this build's own data (/explore/site.js,
   written by explore.py from content/ and data/). Tapping a page opens the real page. Nothing is sent anywhere:
   the stamps and ticks live in this tab's sessionStorage only, and Quick exit clears them. */
'use strict';
const P=[
 {id:'start',name:'Start here',room:'Front desk',col:'#34667F',blurb:'First steps with hormones, blood tests, health checks, travel, the latest news and how to contact us.',
  links:[['Your medicines: start here','/trans'],['Where to start with hormones','/where-to-start'],['Working with your pharmacy','/pharmacy'],['Blood tests and monitoring','/monitoring'],['Health checks and screening','/health-checks'],['Travelling with hormones','/travel'],['Harm reduction for DIY hormones','/diy-hormones']]},
 {id:'meds',name:'Medicines',room:'Pharmacy counter',col:'#0B5D7A',blurb:'A page for every medicine, how to use each form, working with your pharmacy, and doses compared.',
  links:[['Medicines A–Z','/medicines'],['How to use your medicine','/using'],['Hormone doses and formulations','/doses']]},
 {id:'supply',name:'Supply & shortages',room:'Stock room',col:'#D5B64D',ink:'#735B0D',blurb:'Which medicines are short right now, checked daily, and where stock has been seen.',
  links:[['Supply & shortages','/supply'],['Shortage alerts','/alerts'],['Pharmacy stock reports','/pharmacy-reports'],['Stock seen by the community','/sightings']]},
 {id:'costs',name:'Costs and the PBS',room:'Payments desk',col:'#BF9A3F',ink:'#735B0D',blurb:'What your medicines cost at the pharmacy, and ways to pay less.',
  links:[['Hormone costs and the PBS','/costs'],['What you pay at the counter','/costs/at-the-counter'],['Ways to pay less for your medicine','/costs/paying-less'],['Which medicines the PBS covers','/costs/pbs-medicines']]},
 {id:'allies',name:'Family & carers',room:'Family lounge',col:'#884983',blurb:'For family, friends, parents and carers, plus plain words about gender.',
  links:[['Family & carers: start here','/allies'],['Parents and carers of under-18s','/parents'],['Words and terms','/terminology']]},
 {id:'clin',name:'Clinicians',room:'Consulting room',col:'#2E6B5E',blurb:'For prescribers, nurses and pharmacists: a GP guide and a clinician reference.',
  links:[['Clinicians: start here','/clinicians'],['Clinician reference','/clinician-guide'],['Starting hormones: a GP guide','/starting-hormones']]},
 {id:'guides',name:'Guides & Easy Read',room:'Reading corner',col:'#5D589D',blurb:'Easy Read guides, guides to print, other services, about GAMSA and privacy.',
  links:[['Easy Read guides','/easy'],['Guides to print','/downloads'],['Other services and links','/resources'],['About GAMSA','/about']]}
];
P.forEach(p=>p.ink=p.ink||p.col);
/* every page of the site has a room and a spot in that room (site/pages.js, built from a copy of gamsa.au) */
const PG=window.SITE.pages,LIVE=window.SITE.live;PG.forEach((g,k)=>g.k=k);
let DISCREET=false;try{DISCREET=sessionStorage.getItem('gamsa.dm')==='1'}catch(e){}
const SP=[
 [['desk','Front desk','First steps, news and contact',10.3,8.85,1.55],['wait','Waiting chairs','Health checks, travel and more',8.4,7.5,1.15],['tests','Health check corner','Blood tests and monitoring',8.45,6.25,1.5]],
 [['shelf','Medicine shelves','Every medicine, A to Z',4.75,.3,1.95],['counter','Counter','How to use your medicine',5.55,2.62,1.6],['doses','Doses table','Doses compared',4.6,1.55,.95]],
 [['racks','Stock racks','What is short right now',7.9,.4,1.95],['trolley','Reports trolley','Stock seen and reported',9.05,3.15,.6]],
 [['till','Payments desk','Costs, the PBS and paying less',10.8,1.7,1.25]],
 [['sofa','Family sofa','For family, friends and carers',4.5,8,1.1]],
 [['consult','Consulting desk','For prescribers and pharmacists',3.3,6.1,1.45]],
 [['books','Easy Read shelf','Easy Read guides',1.5,.3,1.95],['table','Reading table','Guides to print and other services',1.55,1.5,.95],['about','Armchair','About GAMSA and privacy',.75,2.7,1.3]]];
P.forEach((p,i)=>{p.spots=SP[i].map(([id,name,sub,x,y,z])=>({id,name,sub,at:[x,y,z],pages:PG.filter(g=>g.r===i&&g.s===id)}));p.pages=PG.filter(g=>g.r===i);
  p.blurb=p.blurb+` ${p.pages.length} pages.`});
let read=new Set();try{read=new Set(JSON.parse(sessionStorage.getItem('gx-read')||'[]'))}catch(e){}
document.getElementById('pcount').textContent=PG.length;
const ICON={start:'<path d="M12 3v18M12 5h6l2 2.5-2 2.5h-6M12 12H6l-2 2.5L6 17h6"/>',
meds:'<rect x="6" y="8" width="12" height="13" rx="2"/><rect x="7.5" y="3" width="9" height="5" rx="1"/><path d="M9.5 13h5M9.5 16.5h5"/>',
supply:'<path d="M3 7.5 12 3l9 4.5v9L12 21l-9-4.5zM3 7.5l9 4.5 9-4.5M12 12v9"/>',
costs:'<path d="M3 12.5V4a1 1 0 0 1 1-1h8.5l8.5 8.5-8.5 8.5z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
allies:'<circle cx="8" cy="8" r="3"/><circle cx="16.5" cy="9.5" r="2.5"/><path d="M3 20c0-3 2.4-5 5-5s5 2 5 5M14.5 20c0-2.5 1.4-4.2 3.3-4.2S21 17.5 21 20"/>',
clin:'<rect x="5" y="4" width="14" height="17" rx="2"/><rect x="9" y="2.5" width="6" height="3" rx="1"/><path d="M8.5 11h7M8.5 15h5"/>',
guides:'<path d="M12 6.5C10 5 7 4.5 3 5v13c4-.5 7 0 9 1.5 2-1.5 5-2 9-1.5V5c-4-.5-7 0-9 1.5zM12 6.5V19"/>'};
const KW={'/using':'patch patches gel injection injections needle tablet tablets implant cream','/medicines':'estradiol oestrogen estrogen testosterone progesterone blocker','/doses':'dose dosage strength','/supply':'shortage short out of stock','/alerts':'tga notice rss','/sightings':'seen in stock','/pharmacy-reports':'in stock pharmacist','/costs':'price pay concession safety net script','/pharmacy':'chemist pharmacist script','/monitoring':'blood test levels','/health-checks':'screening cancer bone heart','/travel':'plane holiday overseas','/diy-hormones':'without a prescription','/parents':'under 18 child teen young','/terminology':'words terms language pronouns','/clinicians':'gp doctor nurse pharmacist prescriber','/easy':'easy read simple','/downloads':'print pdf log checklist','/where-to-start':'first steps begin new'};
const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
const ic=id=>`<svg class="ico" viewBox="0 0 24 24" aria-hidden="true" focusable="false">${ICON[id]}</svg>`;
const pgb=g=>`<a class="pg${read.has(g.u)?' read':''}" href="${g.u}" data-pg="${g.k}">${esc(g.t)}</a>`;
function shade(hex,f){const n=parseInt(hex.slice(1),16),c=[n>>16,n>>8&255,n&255].map(v=>Math.round(f>0?v+(255-v)*f:v*(1+f)));return'#'+c.map(v=>v.toString(16).padStart(2,'0')).join('')}

/* the room list (works for everyone, with or without the 3D map) */
let dsel=0;
const pct=(a,b)=>b?Math.round(a/b*100):0;
function drawLines(){document.getElementById('lines').innerHTML=P.map((p,i)=>`<li><button type="button" class="rtile" data-dir="${i}" aria-expanded="${i===dsel}" aria-controls="rpanel" style="--pc:${p.ink}"><span class="n">${ic(p.id)}</span><b>${esc(p.name)}</b><small>${esc(p.room)} · ${p.pages.length} pages</small><span class="meter" aria-hidden="true"><i style="width:${pct(p.pages.filter(g=>read.has(g.u)).length,p.pages.length)}%"></i></span></button></li>`).join('');drawDir()}
function drawDir(){const p=P[dsel],el=document.getElementById('rpanel'),n=p.pages.filter(g=>read.has(g.u)).length;el.style.setProperty('--pc',p.ink);
  el.innerHTML=`<div class="rph"><div><h3 id="rph" tabindex="-1">${esc(p.name)}</h3><p>${esc(p.room)}. ${esc(p.blurb)} ${n?`You have read ${n}.`:''}</p></div><button type="button" class="btn go" data-room="${dsel}">Go to the ${esc(p.room)}</button></div><div class="grps">${p.spots.map(s=>`<div class="grp"><h4>${esc(s.name)} <span>${s.pages.length}</span></h4><ul>${s.pages.map(g=>`<li>${pgb(g)} ${pgSt(g)}</li>`).join('')}</ul></div>`).join('')}</div>`;
  drawTally()}
function drawTally(){const t=document.getElementById('tally');if(!t)return;const n=PG.filter(g=>read.has(g.u)).length;
  t.innerHTML=`<span>Pages read: ${n} of ${PG.length}</span><span class="meter" aria-hidden="true"><i style="width:${pct(n,PG.length)}%"></i></span>`}
function dirTo(i,focus){dsel=i;document.querySelectorAll('.rtile').forEach(b=>b.setAttribute('aria-expanded',+b.dataset.dir===i));drawDir();if(focus)document.getElementById('rph').focus({preventScroll:true})}
document.addEventListener('click',e=>{const b=e.target.closest('[data-dir]');if(b)dirTo(+b.dataset.dir,false)});

/* ---------- the clinic map: a 3D model (explore3d.js) with real buttons on top ---------- */
const world=document.getElementById('world');
const pinHTML=(p,i)=>`<button type="button" class="pin" data-i="${i}" aria-pressed="false" aria-label="${esc(p.room)}: ${esc(p.name)}" style="--pc:${p.ink}"><span class="in"><span class="n" aria-hidden="true">${ic(p.id)}</span><span class="t">${esc(p.name)}</span></span></button>`;
world.innerHTML=`<canvas aria-hidden="true"></canvas><div class="vig" aria-hidden="true"></div><div class="labels">${P.map(pinHTML).join('')}</div><div class="load" aria-hidden="true"><span>Setting up the map</span></div><button type="button" class="btn whole" id="whole" hidden><svg class="ico" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M9 4H4v5M15 4h5v5M9 20H4v-5M15 20h5v-5"/></svg>Whole map</button><div class="banner" id="banner" aria-hidden="true"></div><div class="zoom" id="zoom" role="group" aria-label="Zoom the map"><button type="button" class="zb" id="zin" aria-label="Zoom in"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 5v14M5 12h14"/></svg></button><button type="button" class="zb" id="zout" aria-label="Zoom out"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M5 12h14"/></svg></button></div><p class="tip" aria-hidden="true"><span class="d">Drag to turn. Pinch or use + and − to zoom</span><span class="p">Swipe to turn, pinch to zoom</span></p>`;
world.append(document.getElementById('motion'));/* the motion switch sits on the map */
const GX={P,ICON,cur:-1,still:false,view:null};window.GX=GX;
GX.idle=()=>!GX.view||GX.view.idle();
function fallback(){
  if(GX.dead)return;GX.dead=true;GX.view=null;
  document.querySelector('.bar').append(document.getElementById('motion'));/* keep the switch when the map is plain buttons */
  world.className='world fb';
  world.innerHTML=`<p>The 3D map could not open on this device, so here are its rooms as buttons.</p><div class="fbgrid">${P.map(pinHTML).join('')}</div>`;
  markPins();
}
world.addEventListener('click',e=>{const t=e.target.closest('.pin');if(t)show(+t.dataset.i,e.detail===0);const sp=e.target.closest('.spot');if(sp)openSpot(+sp.dataset.i,+sp.dataset.s,true)});
/* opening a page: tick it here, then go to the real page (with Discreet browsing on, without adding to Back) */
function markRead(u){read.add(u);try{sessionStorage.setItem('gx-read',JSON.stringify([...read]))}catch(e){}}
function go(u){markRead(u);if(DISCREET)location.replace(u);else location.href=u}
document.addEventListener('click',e=>{const a=e.target.closest('a[data-pg]');if(!a||e.defaultPrevented||e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
  const g=PG[+a.dataset.pg];if(!g)return;markRead(g.u);if(DISCREET){e.preventDefault();location.replace(g.u)}});
const hov=e=>{const t=e.type==='mouseout'||e.type==='focusout'?null:e.target.closest('.pin');if(GX.view)GX.view.hover(t?+t.dataset.i:-1)};
['mouseover','mouseout','focusin','focusout'].forEach(n=>world.addEventListener(n,hov));
const whole=document.getElementById('whole');
whole.addEventListener('click',()=>{if(GX.view)GX.view.overview(GX.still)});
GX.mode=m=>{const w=document.getElementById('whole');if(w)w.hidden=m==='all'};
world.addEventListener('click',e=>{const z=e.target.closest('.zb');if(z&&GX.view)GX.view.zoom(z.id==='zin'?.72:1.38)});
addEventListener('keydown',e=>{if(e.key==='Escape'&&e.target.id!=='q'&&GX.view&&GX.cur>=0&&!document.getElementById('whole').hidden){GX.view.overview(GX.still);e.preventDefault()}
  if(GX.view&&/^[-+=_]$/.test(e.key)&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&(world.contains(e.target)||e.target===document.body)){e.preventDefault();GX.view.zoom(/[+=]/.test(e.key)?.72:1.38)}});

/* motion */
const body=document.body,mbtn=document.getElementById('motion');
function setStill(v){GX.still=v;body.classList.toggle('still',v);mbtn.textContent=v?'Play motion':'Pause motion';if(GX.view)GX.view.setStill(v)}
mbtn.addEventListener('click',()=>setStill(!GX.still));
let rm=false;try{rm=localStorage.getItem('gamsa.rm')==='1'}catch(e){}
setStill(rm||matchMedia('(prefers-reduced-motion: reduce)').matches);

/* room title card over the map, like entering a new area */
let bt=0;function banner(i){const b=document.getElementById('banner');if(!b||GX.dead)return;const p=P[i];
  b.style.setProperty('--pc',p.ink);b.innerHTML=`<small>Room ${i+1} of ${P.length}</small><b>${esc(p.room)}</b><span>${esc(p.name)} · ${p.pages.length} pages</span>`;
  b.classList.remove('on');void b.offsetWidth;b.classList.add('on');clearTimeout(bt);bt=setTimeout(()=>b.classList.remove('on'),2600)}
/* stamps (kept only in this browser tab) */
let got=new Set();try{got=new Set(JSON.parse(sessionStorage.getItem('gx-stamps')||'[]'))}catch(e){}
const stampsEl=document.getElementById('stamps');
function drawStamps(){stampsEl.innerHTML=`<b aria-hidden="true">Stamps</b>`+P.map(p=>`<span class="stamp${got.has(p.id)?' got':''}" style="--pc:${p.ink}" aria-hidden="true">${ic(p.id)}</span>`).join('')+`<span class="sn">${got.size} of ${P.length} rooms visited</span>`}
drawStamps();

/* the dialog */
let cur=-1;
function markPins(){document.querySelectorAll('.pin').forEach(b=>b.setAttribute('aria-pressed',b.dataset.i==cur))}
function show(i,focus,keepHash){
  cur=i;GX.cur=i;const p=P[i],pan=document.getElementById('panel');
  pan.style.setProperty('--pc',p.ink);
  const badge=document.getElementById('pbadge');badge.style.setProperty('--pc',p.ink);badge.innerHTML=ic(p.id);
  document.getElementById('ptitle').textContent=p.name;
  document.getElementById('pmeta').textContent=`${p.room} · ${i+1} of ${P.length}`;
  const fresh=!got.has(p.id);got.add(p.id);try{sessionStorage.setItem('gx-stamps',JSON.stringify([...got]))}catch(e){}drawStamps();
  if(fresh){const st=stampsEl.querySelectorAll('.stamp')[i];if(st&&!GX.still)st.classList.add('new')}
  banner(i);
  const note=fresh?(got.size===P.length?'Stamp collected. You have visited every room!':`Stamp collected: ${got.size} of ${P.length}.`):'';
  drawPanel(i,note);
  markPins();document.getElementById('prev').hidden=false;
  document.getElementById('say').textContent=`${p.room}: ${p.name} opened`;
  document.getElementById('pos').textContent=`${i+1} of ${P.length}`;document.getElementById('next').textContent='Next room';
  if(!keepHash)history.replaceState(null,'','#'+p.id);
  if(dsel!==i&&typeof drawDir==='function'&&document.querySelector('.rtile'))dirTo(i,false);
  if(GX.view)GX.view.select(i,GX.still);
  say(sayRoom(i));
  if(focus)document.getElementById('ptitle').focus();
}
GX.show=show;
const ST=u=>(LIVE.medlist||[]).find(m=>m.u===u),SHORT=u=>(LIVE.shortlist||[]).find(m=>m.u===u);
const stCls=t=>/short|discontinued/i.test(t)?'bad':/limited|funding/i.test(t)?'warn':'ok';
const chip=t=>t?`<span class="st ${stCls(t)}">${esc(t)}</span>`:'';
const pgOf=u=>PG.find(g=>g.u===u);
const pgSt=g=>{const m=ST(g.u);return m&&m.st!=='Available'?chip(m.st):''};
drawLines();
/* extra things in a room's panel: the same things you can tap in the 3D room, for keyboards and screen readers */
function extras(i){let h='';
  if(i===2&&(LIVE.shortlist||[]).length){h+=`<details data-x="racks"><summary>On the racks now<small>${LIVE.shortlist.length} medicine${LIVE.shortlist.length>1?'s':''}</small></summary><ul>${LIVE.shortlist.map(m=>{const g=pgOf(m.u),n=(ST(m.u)||m).n;return g?`<li><a class="pg${read.has(g.u)?' read':''}" href="${g.u}" data-pg="${g.k}">${esc(n)}</a> ${chip(m.st)}${m.some?' <small>not every brand or strength</small>':''}</li>`:''}).join('')}</ul><p class="small">TGA records checked ${esc(LIVE.checked)}.</p></details>`}
  if(i===0&&(LIVE.news||[]).length)h+=`<details data-x="news"><summary>Notice board: latest changes<small>${LIVE.news.length}</small></summary><ul>${LIVE.news.map(c=>{const g=pgOf(c.u);return `<li><span class="small">${esc(c.d)}</span> ${g?`<a class="pg" href="${g.u}" data-pg="${g.k}">${esc(c.t)}</a>`:esc(c.t)}</li>`}).join('')}</ul><p class="small">Every change is on <a class="pg" href="/changes" data-pg="${pgOf('/changes').k}">What’s changed</a>.</p></details>`;
  if(i===2&&GX.seen&&GX.seen.length)h+=`<details data-x="seen"><summary>Stock reports lately<small>${GX.seen.length}</small></summary><ul>${GX.seen.slice(0,6).map(r=>`<li>${esc(r.m)}: ${esc(r.s)} <span class="small">${esc(r.w)}</span></li>`).join('')}</ul><p class="small">Reports from the last 14 days. Community reports are not checked. See <a class="pg" href="/sightings" data-pg="${pgOf('/sightings').k}">Stock seen by the community</a> and <a class="pg" href="/pharmacy-reports" data-pg="${pgOf('/pharmacy-reports').k}">Pharmacy stock reports</a>.</p></details>`;
  if(i===3&&(LIVE.quiz||[]).length)h+=`<p><button type="button" class="btn till" data-till>What will I pay? 4 questions</button></p>`;
  if(i===3&&LIVE.sn&&pgOf('/costs/paying-less'))h+=`<p class="small">The jar on the desk is the PBS Safety Net: $${esc(LIVE.sn.g)} this year, or $${esc(LIVE.sn.c)} with a concession card. <a class="pg" href="/costs/paying-less" data-pg="${pgOf('/costs/paying-less').k}">How it builds up</a></p>`;
  if(i===5){const al=['/monitoring','/pharmacy-reports','/alerts'].map(pgOf).filter(Boolean);if(al.length)h+=`<details data-x="also"><summary>Also useful here<small>${al.length} pages in other rooms</small></summary><ul>${al.map(g=>`<li>${pgb(g)} <span class="small">in ${esc(P[g.r].name)}</span></li>`).join('')}</ul></details>`}
  if(i===6&&(LIVE.pdfs||[]).length)h+=`<details data-x="pdfs"><summary>Guides to print<small>${LIVE.pdfs.length} PDFs</small></summary><ul>${LIVE.pdfs.map(d=>`<li><a href="${esc(d.u)}" target="_blank" rel="noopener">${esc(d.t)}</a> <span class="small">PDF</span></li>`).join('')}</ul></details>`;
  const fs=(LIVE.figs||[]).filter(f=>{const g=pgOf(f.u);return g&&g.r===i});
  if(fs.length)h+=`<details data-x="walls"><summary>Diagrams in this room<small>${fs.length}</small></summary><ul>${fs.map(f=>{const g=pgOf(f.u);return `<li><a class="pg" href="${f.u}" data-pg="${g.k}">${esc(f.t)}</a> <span class="small">on ${esc(g.t)}</span></li>`}).join('')}</ul></details>`;
  return h}
document.addEventListener('click',e=>{if(e.target.closest('[data-till]'))till()});
function openUrl(u){const g=pgOf(u.split('#')[0]);say(`Opening “${g?g.t:u}”…`);go(u)}
GX.openUrl=openUrl;
/* the payments desk: the costs page's own four questions, one at a time */
function till(){if(cur!==3)show(3,false);const Q=LIVE.quiz,pb=document.getElementById('pbody');let n=0;
  say('Four questions decide what you pay for one script. Want to try?');if(GX.view)GX.view.spot(3,0);
  const step=()=>{const q=Q[n];return `<div class="quiz" style="--pc:${P[3].ink}"><p class="qn">Question ${n+1} of ${Q.length}</p><p class="qq" tabindex="-1">${esc(q.q)}</p><div class="qa">${q.a.map((a,j)=>`<button type="button" class="btn" data-qa="${j}">${esc(a[0])}</button>`).join('')}</div><p class="qr" aria-live="polite"></p></div>`};
  const back=`<p><button type="button" class="pg" data-room="3">Back to the Payments desk</button></p>`;
  pb.innerHTML=`<h3 class="qh">What will I pay?</h3><div id="qbox">${step()}</div><p class="small">${esc((LIVE.qnote||'').replace(/\s+\./g,'.'))} From <a class="pg" href="/costs/at-the-counter" data-pg="${pgOf('/costs/at-the-counter').k}">What you pay at the counter</a>.</p>${back}`;
  const box=pb.querySelector('#qbox');pb.querySelector('.qq').focus();
  box.addEventListener('click',e=>{const b=e.target.closest('[data-qa]');if(!b)return;const q=Q[n],a=q.a[+b.dataset.qa];
    box.querySelectorAll('[data-qa]').forEach(x=>{x.disabled=true;x.classList.toggle('go',x===b)});
    const end=n===0&&/^no$/i.test(a[0]);box.querySelector('.qr').innerHTML=`<b>${esc(a[0])}:</b> ${esc(a[1])}`;
    say(`${a[0]}: ${a[1]}`);
    if(!end&&n<Q.length-1){const nx=document.createElement('button');nx.type='button';nx.className='btn go';nx.textContent='Next question';
      nx.addEventListener('click',()=>{n++;box.innerHTML=step();box.querySelector('.qq').focus()});box.querySelector('.quiz').append(nx)}
    else{const d=document.createElement('p');d.className='note';d.textContent=end?'That is the end: without the PBS, the pharmacy sets the price.':'That is all four. Your pharmacy can always tell you the current figure.';box.querySelector('.quiz').append(d)}})}
GX.till=till;
/* a medicine box from the shelves: a small card from the medicine's own page, then the page */
function medCard(u){const m=ST(u),g=pgOf(u);if(!m||!g){openUrl(u);return}if(cur!==1)show(1,false);
  const sh=SHORT(u),pb=document.getElementById('pbody'),hit=m.st&&m.st!=='Available'&&m.st!=='Supply not confirmed';
  pb.innerHTML=`<div class="medc" style="--pc:${P[1].ink}"><p class="mk">${esc(m.c||'Medicine')}</p><h3 class="qh" tabindex="-1">${esc(m.n)}</h3><dl>${m.f?`<dt>Form</dt><dd>${esc(m.f)}</dd>`:''}${(m.b||[]).length?`<dt>Sold as</dt><dd>${esc(m.b.join(', '))}</dd>`:''}<dt>Supply</dt><dd>${m.st?chip(m.st):'Not in the daily check: ask your pharmacist'}${hit&&sh&&sh.some?' <small>not every brand or strength</small>':''} <span class="small">TGA records checked ${esc(LIVE.checked)}</span></dd>${m.p?`<dt>PBS</dt><dd>${esc(m.p)}</dd>`:''}</dl><p><a class="btn go" href="${g.u}" data-pg="${g.k}">Open the page</a></p></div><p><button type="button" class="pg" data-room="1">Back to the Pharmacy counter</button></p>`;
  pb.querySelector('h3').focus({preventScroll:true});say(`${m.n}.${m.st?' '+m.st+'.':''} The page has doses, costs and how to use it.`)}
GX.medCard=medCard;
/* the leaflet rack: every guide to print */
function openX(i,k,msg){if(cur!==i)show(i,false);const d=k&&document.querySelector(`#pbody details[data-x="${k}"]`);if(d){d.open=true;d.querySelector('summary').focus({preventScroll:true})}
  if(msg)say(msg)}
GX.openX=openX;
function leaflets(){openX(6,'pdfs',`${(LIVE.pdfs||[]).length} guides to print. Pick one to open it.`)}
GX.leaflets=leaflets;
document.addEventListener('click',e=>{const b=e.target.closest('[data-room]');if(b)show(+b.dataset.room,true)});
function drawPanel(i,note){const p=P[i];
  document.getElementById('pbody').innerHTML=`<p>${esc(p.blurb)}</p><div class="spots">${p.spots.map((s,k)=>`<details data-s="${k}"${k===0?' open':''}><summary>${esc(s.name)}<small>${s.pages.length} page${s.pages.length>1?'s':''}</small></summary><ul>${s.pages.map(g=>`<li>${pgb(g)} ${pgSt(g)}</li>`).join('')}</ul></details>`).join('')}${extras(i)}</div>${note?`<p class="note">${note}</p>`:''}`}
function openSpot(i,k,focus){if(cur!==i)show(i,false);const d=document.querySelectorAll('#pbody details[data-s]');d.forEach((x,j)=>x.open=j===k);
  const s=P[i].spots[k];say(`${s.name}. ${s.sub}: ${s.pages.length} page${s.pages.length>1?'s':''} here.`);if(GX.view)GX.view.spot(i,k);
  if(focus&&d[k])d[k].querySelector('summary').focus()}
GX.spot=openSpot;
const sayRoom=i=>{const p=P[i];return `This is the ${p.room}. ${p.pages.length} pages live here. Tap a spot to see them.`};
function say(t,kind){GX.lastSay=t;GX.lastKind=kind||'';if(GX.view)GX.view.say(t,kind)}
document.getElementById('next').addEventListener('click',()=>show(cur<0?0:(cur+1)%P.length,false));
document.getElementById('pbody').addEventListener('click',e=>{if(e.target.closest('[data-tour]'))document.getElementById('next').click()});/* the welcome box's own Show me around button */
document.getElementById('prev').addEventListener('click',()=>show(cur<=0?P.length-1:cur-1,false));

/* search */
const IDX=PG.map(g=>[g.t,g.u,g.r,(g.t+' '+g.d+' '+P[g.r].name+' '+P[g.r].room+' '+(KW[g.u]||'')).toLowerCase(),g.k]);
const qi=document.getElementById('q'),qr=document.getElementById('qr'),qn=document.getElementById('qn');
qi.addEventListener('input',()=>{const w=qi.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if(!w.length||qi.value.trim().length<2){qr.innerHTML='';qn.textContent='';return}
  /* best match first: the whole search in a page title counts most, then each word in the title (more at the start of a word);
     pages that match only in their description or keywords keep the site's own order after those */
  const q=w.join(' '),r=IDX.filter(x=>w.every(v=>x[3].includes(v))).map((x,n)=>{const t=x[0].toLowerCase();let s=t===q?300:t.startsWith(q)?200:t.includes(q)?120:0;
    for(const v of w){const i=t.indexOf(v);if(i===0||(i>0&&!/[a-z0-9]/.test(t[i-1])))s+=20;else if(i>0)s+=8}return[s,n,x]}).sort((a,b)=>b[0]-a[0]||a[1]-b[1]).map(a=>a[2]);
  qn.textContent=r.length?`${r.length} page${r.length>1?'s':''} found`+(r.length>8?', showing the first 8':''):'No pages match. Try a medicine name, “cost” or “shortage”.';
  qr.innerHTML=r.slice(0,8).map(([t,u,i,,k])=>`<li><a class="pg" href="${u}" data-pg="${k}">${esc(t)}</a><button type="button" class="where" data-go="${i}" aria-label="Show the ${esc(P[i].room)} on the map" style="color:${P[i].ink}">${ic(P[i].id)}${esc(P[i].room)}</button></li>`).join('')});
qr.addEventListener('click',e=>{const b=e.target.closest('[data-go]');if(b){show(+b.dataset.go,true);qr.innerHTML='';qn.textContent=''}});
qi.addEventListener('keydown',e=>{if(e.key==='Escape'){qr.innerHTML='';qn.textContent=''}});
{const h=decodeURIComponent(location.hash.slice(1)),hi=P.findIndex(p=>p.id==h);if(hi>=0)show(hi,false)}

/* start the 3D model only when WebGL works; otherwise show the rooms as buttons */
{const cv=world.querySelector('canvas');let gl=null;
  const opt={antialias:true,alpha:true,powerPreference:'high-performance'};
  try{gl=cv.getContext('webgl2',opt)||cv.getContext('webgl',opt)}catch(e){gl=null}
  if(!gl)fallback();
  else{cv.addEventListener('webglcontextlost',e=>{e.preventDefault();fallback()});
    import('/explore/clinic3d.js').then(async m=>{if(GX.dead)return;const v=await m.init(GX,world,cv,gl);if(!GX.dead)GX.view=v}).catch(err=>{console.warn('3D clinic unavailable:',err&&err.message);fallback()})}}

/* Quick exit, as on every gamsa.au page: clear this site's saved settings and this tab's session data, replace the
   current address with the home page, then leave for the Bureau of Meteorology. Esc twice within a second does the same. */
{const ex=document.getElementById('exitBtn');
  ex.addEventListener('click',e=>{e.preventDefault();
    try{Object.keys(localStorage).forEach(k=>{if(/^gamsa\./.test(k))localStorage.removeItem(k)})}catch(_){}
    try{sessionStorage.clear()}catch(_){}
    try{history.replaceState(null,'','/')}catch(_){}
    location.replace('https://www.bom.gov.au/')});
  let lastEsc=0;window.addEventListener('keydown',e=>{if(e.key!=='Escape')return;if(e.defaultPrevented){lastEsc=0;return}
    const now=Date.now();if(now-lastEsc<1000)ex.click();lastEsc=now})}
