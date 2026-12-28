"""Self-contained interactive views for the home page (HTML + canvas, no external libraries).

living_sky(): a cinematic, data-driven sky for a chosen city — real solar position, clouds, rain,
lightning, dust, fog and a place-specific landscape — with a 24-hour time-travel strip.
skyline3d(): an isometric 3D "data city" over the UAE — one column per forecast point —
draggable rotation, layers, time playback, and edge-aware tooltips.
"""

from __future__ import annotations

import json
from typing import Dict, List

_FONT = "@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;900&display=swap');"


def _fill(tpl: str, rep: Dict[str, str]) -> str:
    for k, v in rep.items():
        tpl = tpl.replace(k, v)
    return tpl


LIVING_SKY = r"""<!doctype html><html><head><meta charset='utf-8'><style>
__FONT__
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:transparent;font-family:'Tajawal',system-ui,sans-serif;overflow:hidden}
.wrap{position:relative;min-height:__H__px;border-radius:30px;overflow:hidden;direction:__DIR__;color:#fff;
 box-shadow:0 30px 70px rgba(2,6,23,.45);isolation:isolate;user-select:none}
canvas{position:absolute;inset:0;width:100%;height:100%;display:block;z-index:0}
.ui{position:relative;min-height:__H__px;z-index:2;display:flex;flex-direction:column;padding:22px 26px 18px;
 background:linear-gradient(180deg,rgba(2,6,23,.35) 0%,rgba(2,6,23,0) 30%,rgba(2,6,23,0) 55%,rgba(2,6,23,.55) 100%)}
.top{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.brand{font-weight:900;letter-spacing:3px;font-size:13px;padding:5px 12px;border-radius:99px;background:rgba(255,255,255,.14);
 border:1px solid rgba(255,255,255,.3);backdrop-filter:blur(10px);direction:ltr}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin-inline-start:6px}
.chip{font-family:inherit;font-size:13.5px;font-weight:700;color:#fff;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.25);
 border-radius:99px;padding:5px 12px;cursor:pointer;backdrop-filter:blur(10px);transition:.25s}
.chip:hover{background:rgba(255,255,255,.25)}
.chip.on{background:#fff;color:#0f172a;box-shadow:0 8px 22px rgba(0,0,0,.25)}
.clock{margin-inline-start:auto;font-weight:900;font-size:22px;letter-spacing:1px;direction:ltr;font-variant-numeric:tabular-nums;
 text-shadow:0 2px 12px rgba(0,0,0,.4)}
.clock small{font-size:11px;opacity:.75;margin-inline-start:5px}
.hero{margin-top:26px;display:flex;align-items:flex-start;gap:26px;flex-wrap:wrap}
.tmp{font-size:132px;font-weight:200;line-height:.9;letter-spacing:-4px;direction:ltr;text-shadow:0 10px 40px rgba(0,0,0,.35)}
.tmp sup{font-size:56px;font-weight:300;vertical-align:top;margin-left:4px}
.meta .city{font-size:34px;font-weight:900;text-shadow:0 4px 18px rgba(0,0,0,.4)}
.meta .st{font-size:13px;opacity:.8}
.meta .cond{font-size:21px;font-weight:700;margin-top:8px;text-shadow:0 2px 10px rgba(0,0,0,.4)}
.meta .row{display:flex;gap:16px;margin-top:10px;font-size:15px;font-weight:700;flex-wrap:wrap}
.meta .row span{display:inline-flex;align-items:center;gap:6px;background:rgba(2,6,23,.28);padding:4px 10px;border-radius:12px;backdrop-filter:blur(6px)}
.comp{width:20px;height:20px;display:inline-block;transition:transform 1s cubic-bezier(.2,.8,.2,1)}
.side{margin-inline-start:auto;display:flex;flex-direction:column;align-items:center;gap:6px}
.ring{position:relative;width:118px;height:118px}
.ring svg{width:100%;height:100%;transform:rotate(-90deg)}
.ring .v{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;font-weight:900;font-size:34px;line-height:1}
.ring .v small{font-size:10.5px;font-weight:700;opacity:.85;margin-top:3px;text-align:center;max-width:80px;line-height:1.2}
.arc{transition:stroke-dasharray 1.6s cubic-bezier(.2,.8,.2,1)}
.ai{margin-top:auto;max-width:780px;background:rgba(2,6,23,.38);border:1px solid rgba(255,255,255,.16);backdrop-filter:blur(14px);
 border-radius:18px;padding:9px 14px;font-size:14.5px;line-height:1.65;min-height:48px;flex-shrink:0}
.ai b{color:#67e8f9}
.cur{display:inline-block;width:2px;height:18px;background:#67e8f9;vertical-align:middle;margin-inline-start:3px;animation:bl .8s infinite}
@keyframes bl{50%{opacity:0}}
.strip{display:block;margin-top:8px;overflow-x:auto;padding-bottom:4px;direction:ltr;scrollbar-width:thin}
.hr{flex:0 0 58px;text-align:center;border-radius:16px;padding:7px 2px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.16);
 cursor:pointer;transition:.25s;backdrop-filter:blur(8px)}
.hr:hover{background:rgba(255,255,255,.22);transform:translateY(-3px)}
.hr.on{background:#fff;color:#0f172a;transform:translateY(-5px);box-shadow:0 10px 24px rgba(0,0,0,.3)}
.hr .h{font-size:12px;font-weight:700;opacity:.85}.hr .i{font-size:20px;margin:2px 0}.hr .t{font-size:15px;font-weight:900}
.hr .d{font-size:9.5px;font-weight:800;color:#fde68a}.hr.on .d{color:#b45309}
.play{flex:0 0 46px;height:auto;border:none;border-radius:16px;font-size:18px;cursor:pointer;background:linear-gradient(135deg,#22d3ee,#6366f1);color:#fff;font-weight:900}
.skyclock{width:150px;background:rgba(2,6,23,.32);border:1px solid rgba(255,255,255,.2);border-radius:16px;padding:6px 8px 8px;backdrop-filter:blur(10px);text-align:center}
.skyclock svg{width:100%;height:62px;display:block}.skyclock .tt{display:flex;justify-content:space-between;font-size:11.5px;font-weight:800;direction:ltr;opacity:.9}
.skyclock .mn{font-size:12px;font-weight:700;margin-top:2px}
.ins{display:flex;align-items:center;gap:10px;margin-top:8px;padding-top:8px;border-top:1px solid rgba(255,255,255,.14);min-height:30px}
.ins .ic{font-size:20px}.ins .tx{flex:1;font-size:15px;font-weight:700;transition:opacity .45s,transform .45s}
.ins .tx.out{opacity:0;transform:translateY(6px)}
.ins .dots{display:flex;gap:5px;direction:ltr}.ins .dots i{width:7px;height:7px;border-radius:50%;background:rgba(255,255,255,.3);transition:.3s}
.ins .dots i.on{background:#67e8f9;width:18px;border-radius:9px}
.lane{display:inline-flex;flex-direction:column;min-width:100%}
.curve{height:38px;display:block;margin-bottom:-6px;pointer-events:none}
.rowh{display:flex;gap:6px}
.fade{animation:fd .7s ease both}@keyframes fd{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@media(max-width:760px){.tmp{font-size:92px}.meta .city{font-size:26px}.side{display:none}.ui{padding:18px 16px 14px}.hero{margin-top:16px}
 .ai{margin-top:14px}.ins .tx{min-height:2.8em;line-height:1.4}}
</style></head><body>
<div class='wrap' id='wrap'><canvas id='cv'></canvas>
<div class='ui'>
 <div class='top'><span class='brand'>71WM · LIVE SKY</span><div class='chips' id='chips'></div>
  <div class='clock' id='clk'>--:--:--<small>UAE</small></div></div>
 <div class='hero'>
  <div class='tmp fade' id='tmp'>--<sup>°</sup></div>
  <div class='meta fade' id='meta'></div>
  <div class='side'><div class='ring'><svg viewBox='0 0 120 120'><circle cx='60' cy='60' r='50' fill='none' stroke='rgba(255,255,255,.2)' stroke-width='10'/>
   <circle class='arc' id='arc' cx='60' cy='60' r='50' fill='none' stroke='#fff' stroke-width='10' stroke-linecap='round' pathLength='100' stroke-dasharray='0 100'/></svg>
   <div class='v'><span id='scv'>0</span><small>__SCL__</small></div></div><div class='skyclock' id='skc'></div></div>
 </div>
 <div class='ai'><div id='ai'></div><div class='ins'><span class='ic' id='insi'>💡</span><span class='tx' id='inst'></span><span class='dots' id='insd'></span></div></div>
 <div class='strip' id='strip'></div>
</div></div>
<script>
const P=__DATA__, AR=__AR__, SCORE=__SCORE__, HEAD=__HEAD__;
const T=AR?{feels:'الإحساس',wind:'كم/س',hum:'رطوبة',now:'الآن',today:'اليوم',tom:'غداً',day3:'بعد غد',
  clear:'سماء صافية',clearN:'ليلة صافية',pc:'غائم جزئياً',cloudy:'غائم',rain:'أمطار متفرقة',storm:'عواصف رعدية',fog:'ضباب',mist:'شبورة',dust:'غبار ورياح نشطة',haze:'غبار عالق',kous:'سحب منخفضة رطبة',
  dirs:['شمالية','شمالية شرقية','شرقية','جنوبية شرقية','جنوبية','جنوبية غربية','غربية','شمالية غربية'],
  hot:'أجواء حارة',warm:'أجواء دافئة',mild:'أجواء معتدلة لطيفة',cool:'أجواء باردة نسبياً',cold:'أجواء باردة'}
 :{feels:'Feels',wind:'km/h',hum:'humidity',now:'Now',today:'Today',tom:'Tomorrow',day3:'Day 3',
  clear:'Clear sky',clearN:'Clear night',pc:'Partly cloudy',cloudy:'Cloudy',rain:'Scattered rain',storm:'Thunderstorms',fog:'Fog',mist:'Mist',dust:'Dust & fresh winds',haze:'Suspended dust',kous:'Low moist cloud',
  dirs:['northerly','northeasterly','easterly','southeasterly','southerly','southwesterly','westerly','northwesterly'],
  hot:'hot',warm:'warm',mild:'pleasant and mild',cool:'rather cool',cold:'cold'};
let ci=0,k=0,playT=null;
const cv=document.getElementById('cv'),cx=cv.getContext('2d');let W=0,H=0,DPR=Math.min(2,window.devicePixelRatio||1);
function size(){W=cv.clientWidth;H=cv.clientHeight;cv.width=W*DPR;cv.height=H*DPR;cx.setTransform(DPR,0,0,DPR,0,0);if(typeof lmSize==='function')lmSize();buildScene();}
// ---------- solar position ----------
function sun(lat,lon,iso){const d=new Date(iso+'+04:00');const doy=Math.floor((d-new Date(d.getFullYear(),0,0))/864e5);
 const dec=23.44*Math.sin(2*Math.PI*(284+doy)/365)*Math.PI/180;const utcH=d.getUTCHours()+d.getUTCMinutes()/60;
 const solar=utcH+lon/15;const ha=(solar-12)*15*Math.PI/180;const la=lat*Math.PI/180;
 const el=Math.asin(Math.sin(la)*Math.sin(dec)+Math.cos(la)*Math.cos(dec)*Math.cos(ha));
 return {el:el*180/Math.PI,frac:(solar-6)/12};}
// ---------- state derived from data ----------
function S(){const c=P.cities[ci];const g=(a)=>a[k]==null?0:a[k];
 return {c,t:g(c.t),f:g(c.f),w:g(c.w),gs:g(c.g),d:g(c.d),h:g(c.h),storm:g(c.storm),rain:g(c.rain),fog:g(c.fog),dust:g(c.dust),kous:g(c.kous),
  sun:sun(c.lat,c.lon,P.iso[k])};}
// "dust and fresh winds" only when the wind is fresh: high dust in a light wind is dust carried in, shown as suspended dust
function windy(s){return (s.w||0)>=25||(s.gs||0)>=40;}
function cond(s){const night=s.sun.el<-4;
 if(s.storm>=55)return ['⛈️',T.storm];if(s.rain>=50)return ['🌧️',T.rain];if(s.fog>=55)return ['🌫️',T.fog];
 if(s.dust>=60&&windy(s))return ['🌪️',T.dust];if(s.fog>=35)return ['🌫️',T.mist];if(s.dust>=40)return ['🌫️',T.haze];
 if(s.kous>=50)return ['☁️',T.kous];if(s.h>=85||s.rain>=30||s.storm>=30)return [night?'☁️':'⛅',T.pc];
 return night?['🌙',T.clearN]:['☀️',T.clear];}
function mix(a,b,t){return a.map((v,i)=>Math.round(v+(b[i]-v)*t));}
function rgb(a){return `rgb(${a[0]},${a[1]},${a[2]})`;}
function skyCols(s){const e=s.sun.el;let top,bot;
 if(e<-8){top=[6,10,30];bot=[22,32,64];}
 else if(e<0){const t=(e+8)/8;top=mix([6,10,30],[49,46,129],t);bot=mix([22,32,64],[251,146,60],t);}
 else if(e<10){const t=e/10;top=mix([49,46,129],[37,99,235],t);bot=mix([251,146,60],[147,197,253],t);}
 else{const t=Math.min(1,(e-10)/40);top=mix([37,99,235],[14,116,214],t);bot=mix([147,197,253],[186,230,253],t);}
 const cl=Math.min(1,Math.max(s.storm,s.rain)/90);top=mix(top,[51,65,85],cl*.75);bot=mix(bot,[100,116,139],cl*.7);
 const du=Math.max(0,(s.dust-25)/75);top=mix(top,[180,140,90],du*.55);bot=mix(bot,[214,170,110],du*.75);
 const fg=Math.max(0,(s.fog-30)/70);bot=mix(bot,[226,232,240],fg*.6);return [top,bot];}
// ---------- procedural scenery ----------
let stars=[],clouds=[],drops=[],dusts=[],towers=[],ridges=[],flash=0,cur={top:[37,99,235],bot:[186,230,253]};
function rnd(seed){let x=Math.sin(seed)*1e4;return x-Math.floor(x);}
function buildScene(){if(!P.cities.length)return;const c=P.cities[ci];stars=[];for(let i=0;i<160;i++)stars.push({x:Math.random()*W,y:Math.random()*H*.62,r:Math.random()*1.4+.2,p:Math.random()*6});
 towers=[];ridges=[];const sc=c.scene;let seed=c.key.length*7.3;
 if(sc==='city'){let x=-10;while(x<W+20){const w=18+rnd(seed++)*34,h=40+Math.pow(rnd(seed++),2)*(H*.36);towers.push({x,w,h,spire:rnd(seed++)>.82});x+=w+2+rnd(seed++)*8;}}
 if(sc==='coastmtn'||sc==='mountain'||sc==='oasis'){for(let l=0;l<3;l++){const pts=[];const n=9;for(let i=0;i<=n;i++)pts.push([i/n*W,H*((sc==='mountain'?0.44:0.5)+l*.07)-rnd(seed++)*H*(sc==='mountain'?.26:.14)/(l+1)]);ridges.push(pts);}}
 if(c.key==='auh'||c.key==='shj'){const lmX=W*(AR?.36:.64),sc0=Math.min(W/1150,H/640);towers=towers.filter(t=>Math.abs(t.x+t.w/2-lmX)>270*sc0).map(t=>Object.assign(t,{h:t.h*.8}));}
 if(sc==='coastmtn'){let x=W*.55;while(x<W){const w=12+rnd(seed++)*18,h=20+rnd(seed++)*60;towers.push({x,w,h,spire:false});x+=w+4;}}}
function ensureParticles(s){const wantC=Math.round(Math.min(14,(s.h>70?3:0)+s.rain/9+s.storm/8+s.kous/12+(s.fog>40?2:0)));
 while(clouds.length<wantC)clouds.push({x:Math.random()*W,y:20+Math.random()*H*.32,s:.6+Math.random()*1.1,o:0});
 clouds.forEach((c,i)=>c.t=i<wantC?1:0);clouds=clouds.filter(c=>c.t||c.o>.02);
 const wantR=s.storm>=40||s.rain>=40?Math.round(Math.min(380,Math.max(s.rain,s.storm)*4)):0;
 while(drops.length<wantR)drops.push({x:Math.random()*W,y:Math.random()*H,l:10+Math.random()*12,v:9+Math.random()*7});drops.length=Math.min(drops.length,wantR);
 const wantD=s.dust>=35?Math.round(Math.min(320,(s.dust-30)*5)):0;
 while(dusts.length<wantD)dusts.push({x:Math.random()*W,y:H*.3+Math.random()*H*.7,r:.6+Math.random()*2.2,v:1+Math.random()*3});dusts.length=Math.min(dusts.length,wantD);}
function cloud(x,y,s,o,dark,night){if(o<.02)return;const base=dark?[120,130,145]:night?[70,80,105]:[255,255,255];const shade=dark?[70,78,92]:night?[35,42,62]:[196,206,222];
 const lobes=[[0,0,1],[-52,12,.78],[54,10,.82],[-24,-24,.72],[26,-20,.8],[-80,22,.5],[86,20,.55]];
 // soft shadow belly
 cx.fillStyle=`rgba(${shade.join(',')},${.35*o})`;cx.beginPath();cx.ellipse(x,y+26*s,120*s,22*s,0,0,6.29);cx.fill();
 lobes.forEach(p=>{const lx=x+p[0]*s,ly=y+p[1]*s,r=46*s*p[2];const g=cx.createRadialGradient(lx-r*.35,ly-r*.45,r*.1,lx,ly,r*1.25);
  g.addColorStop(0,`rgba(${base.map(v=>Math.min(255,v+20)).join(',')},${.95*o})`);g.addColorStop(.55,`rgba(${base.join(',')},${.85*o})`);
  g.addColorStop(1,`rgba(${shade.join(',')},0)`);cx.fillStyle=g;cx.beginPath();cx.arc(lx,ly,r*1.25,0,6.29);cx.fill();});}
function rays(bx,sy,el,now){if(el<4)return;const n=14;cx.save();cx.translate(bx,sy);cx.rotate(now/40000);
 for(let i=0;i<n;i++){cx.rotate(Math.PI*2/n);const g=cx.createLinearGradient(0,0,0,-H*.9);g.addColorStop(0,'rgba(255,250,220,.10)');g.addColorStop(1,'rgba(255,250,220,0)');
  cx.fillStyle=g;cx.beginPath();cx.moveTo(-6,0);cx.lineTo(6,0);cx.lineTo(40,-H*.9);cx.lineTo(-40,-H*.9);cx.fill();}cx.restore();
 const dx=W/2-bx,dy=H/2-sy;[[.35,26,.07],[.6,14,.1],[.85,40,.05],[1.15,18,.08]].forEach(f=>{cx.fillStyle=`rgba(255,240,200,${f[2]})`;cx.beginPath();cx.arc(bx+dx*f[0],sy+dy*f[0],f[1],0,6.29);cx.fill();});}
let meteor=null;function shoot(now){if(!meteor&&Math.random()<.002)meteor={x:Math.random()*W*.8+W*.1,y:Math.random()*H*.25,t:now};
 if(meteor){const p=(now-meteor.t)/900;if(p>1){meteor=null;return;}const x=meteor.x+p*260,y=meteor.y+p*120;const g=cx.createLinearGradient(x,y,x-120,y-55);
  g.addColorStop(0,`rgba(255,255,255,${1-p})`);g.addColorStop(1,'rgba(255,255,255,0)');cx.strokeStyle=g;cx.lineWidth=2;cx.beginPath();cx.moveTo(x,y);cx.lineTo(x-120,y-55);cx.stroke();}}
let PX=0,PY=0,TPX=0,TPY=0;
document.addEventListener('pointermove',e=>{TPX=(e.clientX/window.innerWidth-.5)*2;TPY=(e.clientY/window.innerHeight-.5)*2;});
const cx_=cx;
__LANDMARKS__
function frame(now){if(!P.cities.length)return;PX+=(TPX-PX)*.05;PY+=(TPY-PY)*.05;const s=S();const [top,bot]=skyCols(s);
 cur.top=mix(cur.top,top,.04);cur.bot=mix(cur.bot,bot,.04);
 const g=cx.createLinearGradient(0,0,0,H);g.addColorStop(0,rgb(cur.top));g.addColorStop(1,rgb(cur.bot));cx.fillStyle=g;cx.fillRect(0,0,W,H);
 const el=s.sun.el,night=el<-4;
 if(el<2){const a=Math.min(1,(2-el)/10);stars.forEach(st=>{cx.globalAlpha=a*(.35+.65*Math.abs(Math.sin(now/900+st.p)))*(1-Math.min(1,clouds.length/10));
  cx.fillStyle='#fff';cx.beginPath();cx.arc(st.x,st.y,st.r,0,6.29);cx.fill();});cx.globalAlpha=1;if(el<-8&&clouds.length<4)shoot(now);}
 // sun or moon
 const fr=Math.max(-.1,Math.min(1.1,s.sun.frac));const bx=W*(.08+fr*.84);
 if(el>-6){const sy=H*.46-Math.max(-.15,Math.min(1,el/45))*H*.38;const rad=el<10?44:32;const sg=cx.createRadialGradient(bx,sy,0,bx,sy,rad*5);
  sg.addColorStop(0,el<10?'rgba(255,200,120,.95)':'rgba(255,250,220,1)');sg.addColorStop(.18,el<10?'rgba(255,170,90,.55)':'rgba(255,240,180,.55)');sg.addColorStop(1,'rgba(255,220,150,0)');
  cx.fillStyle=sg;cx.beginPath();cx.arc(bx,sy,rad*5,0,6.29);cx.fill();cx.fillStyle=el<10?'#ffd9a0':'#fffbe8';cx.beginPath();cx.arc(bx,sy,rad*.55,0,6.29);cx.fill();if(clouds.length<6&&s.dust<50)rays(bx,sy,el,now);}
 else{const mx=W*.5,my=H*.16;const mg=cx.createRadialGradient(mx,my,0,mx,my,90);mg.addColorStop(0,'rgba(226,232,240,.5)');mg.addColorStop(1,'rgba(226,232,240,0)');
  cx.fillStyle=mg;cx.beginPath();cx.arc(mx,my,90,0,6.29);cx.fill();cx.fillStyle='#f1f5f9';cx.beginPath();cx.arc(mx,my,22,0,6.29);cx.fill();
  const ph=moonPhase(P.iso[k]);const off=(1-2*ph.f)*22*(ph.waxing?1:-1);cx.fillStyle=rgb(cur.top);if(ph.f<.97){cx.beginPath();cx.arc(mx-off,my,21.5,0,6.29);cx.fill();}}
 // clouds
 const wx=Math.sin((s.d+180)*Math.PI/180)*(.15+s.w/60);const dark=s.storm>=40||s.rain>=50;
 clouds.forEach(c=>{c.o+=((c.t?1:0)-c.o)*.02;c.x+=wx*c.s;if(c.x>W+200)c.x=-200;if(c.x<-200)c.x=W+200;cloud(c.x+PX*10*c.s,c.y+PY*4,c.s,c.o,dark,night);});
 // lightning
 if(s.storm>=55&&Math.random()<.006*(s.storm/60))flash=1;
 if(flash>0){cx.fillStyle=`rgba(255,255,255,${flash*.55})`;cx.fillRect(0,0,W,H);
  if(flash>.85){cx.strokeStyle='rgba(255,255,230,.95)';cx.lineWidth=3;cx.beginPath();let lx=W*(.2+Math.random()*.6),ly=40;cx.moveTo(lx,ly);
   while(ly<H*.6){lx+=(Math.random()-.5)*60;ly+=30+Math.random()*30;cx.lineTo(lx,ly);}cx.stroke();}flash*=.86;if(flash<.02)flash=0;}
 // landscape
 cx.save();cx.translate(W/2+PX*-18,H/2+PY*-6);cx.scale(1.04,1.04);cx.translate(-W/2,-H/2);
 const scn0=s.c.scene;const ground=scn0==='city'||scn0==='coastmtn'?H*.74:H*.6;
 const _phk=photoCache[s.c.key];const _photoFull=_phk&&_phk.ready&&(now-_phk.t0)>=1400;
 if(!_photoFull){
 ridges.forEach((pts,l)=>{cx.fillStyle=night?`rgba(${15+l*8},${23+l*8},${42+l*10},1)`:`rgba(${70+l*30},${80+l*28},${95+l*20},${.85})`;
  if(s.dust>40)cx.fillStyle=`rgba(${150+l*20},${115+l*15},${80+l*10},.9)`;cx.beginPath();cx.moveTo(0,H);pts.forEach((p,i)=>{if(i===0)cx.lineTo(p[0],p[1]);else{const q=pts[i-1];cx.quadraticCurveTo(q[0],q[1],(q[0]+p[0])/2,(q[1]+p[1])/2);}});cx.lineTo(W,H);cx.fill();});
 const scn=s.c.scene;
 if(scn==='desert'||scn==='oasis'){for(let l=0;l<3;l++){cx.fillStyle=night?`rgb(${40+l*12},${30+l*10},${30+l*8})`:`rgb(${214-l*22},${160-l*22},${90-l*14})`;
  cx.beginPath();cx.moveTo(0,H);for(let x=0;x<=W;x+=20)cx.lineTo(x,ground-25+l*30+Math.sin(x/(140-l*25)+l*2)*(26-l*5));cx.lineTo(W,H);cx.fill();}
  if(scn==='oasis'){for(let i=0;i<7;i++){const px=W*(.12+i*.12),py=ground+30;cx.strokeStyle=night?'#0b1220':'#3f3a24';cx.lineWidth=4;cx.beginPath();cx.moveTo(px,py);cx.quadraticCurveTo(px+6,py-30,px+2,py-55);cx.stroke();
   cx.fillStyle=night?'#0b1220':'#166534';for(let f=0;f<6;f++){cx.beginPath();cx.ellipse(px+2+Math.cos(f)*14,py-55+Math.sin(f)*5,16,5,f,0,6.29);cx.fill();}}}}
 if(scn==='city'||scn==='coastmtn'){const sea=ground+8;const sg2=cx.createLinearGradient(0,sea,0,H);
  sg2.addColorStop(0,night?'#0b1a33':'#1d6fa5');sg2.addColorStop(1,night?'#050b18':'#0c3c66');
  towers.forEach(t=>{cx.fillStyle=night?'#0b1222':`rgba(30,41,59,${scn==='city'?.92:.8})`;const y=ground-t.h;cx.fillRect(t.x,y,t.w,t.h+10);
   if(t.spire){cx.beginPath();cx.moveTo(t.x+t.w/2-2,y);cx.lineTo(t.x+t.w/2,y-t.h*.3);cx.lineTo(t.x+t.w/2+2,y);cx.fill();}
   if(night){for(let wy=y+6;wy<ground;wy+=9)for(let wx2=t.x+4;wx2<t.x+t.w-3;wx2+=7){if(rnd(wy*3.1+wx2)>.55){cx.fillStyle='rgba(253,224,71,.75)';cx.fillRect(wx2,wy,3,4);}}}});
  cx.fillStyle=sg2;cx.fillRect(0,sea,W,H-sea);
  cx.strokeStyle=night?'rgba(148,163,184,.18)':'rgba(255,255,255,.28)';cx.lineWidth=1.2;for(let i=0;i<9;i++){const yy=sea+8+i*9;cx.beginPath();
   for(let x=0;x<=W;x+=12)cx.lineTo(x,yy+Math.sin(x/30+now/(500+i*90)+i)*(1+s.w/25));cx.stroke();}
  if(el>-4){cx.fillStyle=`rgba(255,230,170,${el<12?.35:.18})`;for(let i=0;i<8;i++)cx.fillRect(bx-30+Math.sin(now/300+i)*20,sea+6+i*8,60-i*5,2);}}
 if(scn==='mountain'){cx.fillStyle=night?'#0f172a':'#475569';cx.beginPath();cx.moveTo(0,H);cx.lineTo(0,ground);cx.lineTo(W*.3,ground-H*.08);cx.lineTo(W*.55,ground+10);cx.lineTo(W,ground-20);cx.lineTo(W,H);cx.fill();}
 }
 drawLandmark(s,el,night,ground,now,bx);
 cx.restore();
 // fog bank
 if(s.fog>=30){const fa=Math.min(.85,(s.fog-25)/70);for(let i=0;i<4;i++){const fy=ground-30+i*20;const fg=cx.createLinearGradient(0,fy-60,0,fy+60);
  fg.addColorStop(0,'rgba(241,245,249,0)');fg.addColorStop(.5,`rgba(241,245,249,${fa*.55})`);fg.addColorStop(1,'rgba(241,245,249,0)');cx.fillStyle=fg;
  cx.fillRect(Math.sin(now/4000+i)*60-80,fy-60,W+160,120);}}
 // dust
 if(dusts.length){cx.fillStyle=`rgba(214,160,90,${Math.min(.35,(s.dust-30)/180)})`;cx.fillRect(0,0,W,H);
  dusts.forEach(p=>{p.x+=(wx>=0?1:-1)*p.v*(1+s.w/20);p.y+=Math.sin((p.x+now/10)/50)*.4;if(p.x>W+5)p.x=-5;if(p.x<-5)p.x=W+5;
   cx.fillStyle='rgba(180,120,60,.55)';cx.beginPath();cx.arc(p.x,p.y,p.r,0,6.29);cx.fill();});}
 // rain
 if(drops.length){cx.strokeStyle=night?'rgba(186,230,253,.35)':'rgba(224,242,254,.6)';cx.lineWidth=1.2;cx.beginPath();
  drops.forEach(p=>{p.y+=p.v;p.x+=wx*6;if(p.y>H){p.y=-20;p.x=Math.random()*W;}cx.moveTo(p.x,p.y);cx.lineTo(p.x+wx*10,p.y+p.l);});cx.stroke();}
 requestAnimationFrame(frame);}
// ---------- UI ----------
const dirName=d=>T.dirs[Math.round(((d%360)+360)%360/45)%8];
function tempWord(t){return t>=38?T.hot:t>=30?T.warm:t>=21?T.mild:t>=15?T.cool:T.cold;}
function dayWord(i){return [T.today,T.tom,T.day3][P.days[i]]||'';}
let typer=null;
function typeAI(txt){const el=document.getElementById('ai');clearInterval(typer);let i=0;
 // reserve the full text's height first, so the card grows once and the typing never spills out
 el.style.minHeight='';el.innerHTML='🧠 '+txt;el.style.minHeight=el.offsetHeight+'px';el.innerHTML='';
 typer=setInterval(()=>{i+=2;el.innerHTML='🧠 '+txt.slice(0,i)+(i<txt.length?"<span class='cur'></span>":'');if(i>=txt.length){clearInterval(typer);el.style.minHeight='';}},14);}
function narrative(s){const c=cond(s);const parts=[];const when=k===0?(AR?'الآن':'Right now'):(AR?`${dayWord(k)} الساعة ${P.times[k]}`:`${dayWord(k)} at ${P.times[k]}`);
 if(AR){parts.push(`${when} في ${s.c.name}: ${c[1]} و${tempWord(s.f)}، والحرارة ${Math.round(s.t)}° والإحساس ${Math.round(s.f)}°.`);
  parts.push(`الرياح ${dirName(s.d)} ${Math.round(s.w)} كم/س`+(s.gs>=35&&s.gs>=s.w+5?` مع هبات حتى ${Math.round(s.gs)} كم/س`:'')+`، والرطوبة ${Math.round(s.h)}٪.`);
  const ob=k===0&&s.c.obs&&s.c.obs.vis!=null?s.c.obs:null;
  const hz=[['احتمال عواصف رعدية',s.storm],['احتمال أمطار',s.rain],['احتمال ضباب',s.fog],['مؤشر الغبار',ob?0:s.dust]].filter(x=>x[1]>=30).sort((a,b)=>b[1]-a[1]);
  if(ob&&ob.dust)parts.push(`يرصد ${ob.name} غباراً والرؤية ${ob.vis>=10?'10 كم أو أكثر':ob.vis+' كم'}.`);
  else if(hz.length)parts.push(`انتبه: ${hz[0][0]} ${Math.round(hz[0][1])}٪.`);}
 else{parts.push(`${when} in ${s.c.name}: ${c[1].toLowerCase()} and ${tempWord(s.f)}, ${Math.round(s.t)}° feeling like ${Math.round(s.f)}°.`);
  const dn=dirName(s.d);parts.push(`${dn[0].toUpperCase()+dn.slice(1)} wind ${Math.round(s.w)} km/h`+(s.gs>=35&&s.gs>=s.w+5?`, gusting ${Math.round(s.gs)} km/h`:'')+`; humidity ${Math.round(s.h)}%.`);
  const ob=k===0&&s.c.obs&&s.c.obs.vis!=null?s.c.obs:null;
  const hz=[['thunderstorm chance',s.storm],['rain chance',s.rain],['fog chance',s.fog],['dust index',ob?0:s.dust]].filter(x=>x[1]>=30).sort((a,b)=>b[1]-a[1]);
  if(ob&&ob.dust)parts.push(`${ob.name} reports dust, visibility ${ob.vis>=10?'10 km or more':ob.vis+' km'}.`);
  else if(hz.length)parts.push(`Watch: ${hz[0][0]} ${Math.round(hz[0][1])}%.`);}
 return parts.join(' ')+(k===0&&HEAD?' <b>'+(AR?'وعلى مستوى الدولة: ':'Nationwide: ')+'</b>'+HEAD:'');}
function moonPhase(iso){const d=new Date(iso+'+04:00');const syn=29.530588853;const ref=Date.UTC(2000,0,6,18,14);const age=(((d-ref)/864e5)%syn+syn)%syn;
 return {age,f:(1-Math.cos(2*Math.PI*age/syn))/2,waxing:age<syn/2};}
function sunTimes(lat,lon,iso){const d=new Date(iso+'+04:00');const N=Math.floor((d-new Date(d.getFullYear(),0,0))/864e5);const B=2*Math.PI*(N-81)/365;
 const eot=9.87*Math.sin(2*B)-7.53*Math.cos(B)-1.5*Math.sin(B);const dec=23.44*Math.sin(2*Math.PI*(284+N)/365)*Math.PI/180;const la=lat*Math.PI/180;
 const cosH=(Math.sin(-0.833*Math.PI/180)-Math.sin(la)*Math.sin(dec))/(Math.cos(la)*Math.cos(dec));const H0=Math.acos(Math.max(-1,Math.min(1,cosH)))*180/Math.PI/15;
 const noon=12+4-lon/15-eot/60;return {rise:noon-H0,set:noon+H0,noon};}
const hm=h=>{const m=Math.round(h*60);return String(Math.floor(m/60)%24).padStart(2,'0')+':'+String(m%60).padStart(2,'0');};
function skyClock(s){const st=sunTimes(s.c.lat,s.c.lon,P.iso[k]);const hr=+P.times[k].slice(0,2);const f=(hr-st.rise)/(st.set-st.rise);const day=f>=0&&f<=1;
 const x=10+Math.max(0,Math.min(1,f))*110,y=52-Math.sin(Math.max(0,Math.min(1,f))*Math.PI)*42;const mp=moonPhase(P.iso[k]);
 const mIcon=['🌑','🌒','🌓','🌔','🌕','🌖','🌗','🌘'][Math.round(mp.age/29.53*8)%8];
 document.getElementById('skc').innerHTML=`<svg viewBox='0 0 130 62'><path d='M10 52 Q65 -32 120 52' fill='none' stroke='rgba(255,255,255,.35)' stroke-width='2' stroke-dasharray='3 4'/>
  <line x1='4' y1='52' x2='126' y2='52' stroke='rgba(255,255,255,.35)'/>${day?`<circle cx='${x}' cy='${y}' r='7' fill='#fde047'><animate attributeName='r' values='6;8;6' dur='2.4s' repeatCount='indefinite'/></circle>`
  :`<text x='65' y='40' text-anchor='middle' font-size='22'>${mIcon}</text>`}</svg>
  <div class='tt'><span>🌅 ${hm(st.rise)}</span><span>🌇 ${hm(st.set)}</span></div>
  ${day?'':`<div class='mn'>${AR?'القمر مضاء':'Moon lit'} ${Math.round(mp.f*100)}%</div>`}`;}
function insights(s){const c=s.c,n=P.times.length,out=[];const at=i=>(AR?`${dayWord(i)} ${P.times[i]}`:`${dayWord(i)} ${P.times[i]}`);
 const k6=Math.min(n-1,k+6);const dt=(c.t[k6]??s.t)-s.t;
 if(Math.abs(dt)>=1.5)out.push([dt<0?'📉':'📈',AR?`${dt<0?'تنخفض':'ترتفع'} الحرارة ${Math.abs(dt).toFixed(0)}° خلال 6 ساعات لتبلغ ${Math.round(c.t[k6])}° نحو ${P.times[k6]}.`
  :`Temperature ${dt<0?'drops':'rises'} ${Math.abs(dt).toFixed(0)}° over 6 h, reaching ${Math.round(c.t[k6])}° by ${P.times[k6]}.`]);
 let bi=-1;for(let i=k;i<n;i++){const h=+P.times[i].slice(0,2);if(h<6||h>22||c.f[i]==null)continue;if(bi<0||c.f[i]<c.f[bi])bi=i;}
 if(bi>=0)out.push(['🏃',AR?`أفضل وقت للنشاط في الخارج ${at(bi)} بإحساس ${Math.round(c.f[bi])}°.`:`Best time to be outdoors: ${at(bi)}, feels ${Math.round(c.f[bi])}°.`]);
 let gi=k;for(let i=k;i<n;i++)if((c.g[i]||0)>(c.g[gi]||0))gi=i;
 out.push(['💨',AR?`أقوى هبة متوقعة ${Math.round(c.g[gi]||0)} كم/س ${at(gi)}.`:`Strongest gust ${Math.round(c.g[gi]||0)} km/h ${at(gi)}.`]);
 const hz=[['storm',AR?'عواصف رعدية':'thunderstorms','⛈️'],['rain',AR?'أمطار':'rain','🌧️'],['fog',AR?'ضباب':'fog','🌫️'],['dust',AR?'غبار':'dust','🌪️']]
  .map(h=>{let mi=k;for(let i=k;i<n;i++)if((c[h[0]][i]||0)>(c[h[0]][mi]||0))mi=i;return [h,c[h[0]][mi]||0,mi];}).sort((a,b)=>b[1]-a[1])[0];
 out.push(hz[1]>=30?[hz[0][2],AR?`ذروة احتمال ${hz[0][1]} ${Math.round(hz[1])}٪ ${at(hz[2])}.`:`Peak ${hz[0][1]} chance ${Math.round(hz[1])}% ${at(hz[2])}.`]
  :['✅',AR?'لا تُظهر النماذج مخاطر جوية تُذكر خلال الساعات القادمة.':'No notable weather hazards in the coming hours.']);
 const now=P.cities.map(x=>[x.name,x.t[k]]).filter(x=>x[1]!=null).sort((a,b)=>a[1]-b[1]);
 if(now.length>2)out.push(['🗺️',AR?`${now[0][0]} الأبرد ${Math.round(now[0][1])}°، و${now[now.length-1][0]} الأدفأ ${Math.round(now[now.length-1][1])}° في هذه الساعة.`
  :`${now[0][0]} is coolest at ${Math.round(now[0][1])}°, ${now[now.length-1][0]} warmest at ${Math.round(now[now.length-1][1])}° this hour.`]);
 const stt=sunTimes(c.lat,c.lon,P.iso[k]);out.push(['🌅',AR?`الشروق ${hm(stt.rise)} والغروب ${hm(stt.set)} في ${c.name}.`:`Sunrise ${hm(stt.rise)}, sunset ${hm(stt.set)} in ${c.name}.`]);
 return out;}
let insL=[],insI=0,insT=null;
function showIns(){if(!insL.length)return;const t=document.getElementById('inst'),ic=document.getElementById('insi');t.classList.add('out');
 setTimeout(()=>{ic.textContent=insL[insI][0];t.textContent=insL[insI][1];t.classList.remove('out');
  document.getElementById('insd').innerHTML=insL.map((_,i)=>`<i class='${i===insI?'on':''}'></i>`).join('');insI=(insI+1)%insL.length;},300);}
let shownT=null;function animTemp(to){const el=document.getElementById('tmp');const from=shownT==null?to:shownT;shownT=to;const t0=performance.now();
 (function f(ts){const p=Math.min(1,(ts-t0)/650);const v=from+(to-from)*(1-Math.pow(1-p,3));el.innerHTML=`${Math.round(v)}<sup>°</sup>`;if(p<1)requestAnimationFrame(f);})(t0);}
function curve(){const c=P.cities[ci];const n=P.times.length;const vals=c.t.map(v=>v??0);const mn=Math.min(...vals),mx=Math.max(...vals)+.01;
 const x0=52,stepw=64;const pts=vals.map((v,i)=>[x0+i*stepw+29,32-(v-mn)/(mx-mn)*24]);
 const d=pts.map((p,i)=>i?` S${p[0]-stepw/2},${p[1]} ${p[0]},${p[1]}`:`M${p[0]},${p[1]}`).join('');const wdt=x0+n*stepw;
 return `<svg class='curve' width='${wdt}' height='38' viewBox='0 0 ${wdt} 38'><defs><linearGradient id='cg' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#fde047' stop-opacity='.45'/><stop offset='1' stop-color='#fde047' stop-opacity='0'/></linearGradient></defs>
  <path d='${d} L${pts[n-1][0]},38 L${pts[0][0]},38 Z' fill='url(#cg)'/><path d='${d}' fill='none' stroke='#fde047' stroke-width='2.2'/>
  <circle id='cdot' cx='${pts[k][0]}' cy='${pts[k][1]}' r='5' fill='#fff' stroke='#fde047' stroke-width='2'/></svg>`;}
function render(anim){const s=S();ensureParticles(s);const c=cond(s);
 animTemp(Math.round(s.t));skyClock(s);insL=insights(s);insI=0;clearInterval(insT);showIns();insT=setInterval(showIns,4800);
 const cd=document.getElementById('cdot');if(cd){const c0=P.cities[ci];const vals=c0.t.map(v=>v??0);const mn=Math.min(...vals),mx=Math.max(...vals)+.01;
  cd.setAttribute('cx',52+k*64+29);cd.setAttribute('cy',32-(vals[k]-mn)/(mx-mn)*24);}
 document.getElementById('meta').innerHTML=`<div class='city'>${s.c.name}</div><div class='st'>📍 ${s.c.station}${k===0&&s.c.obs?` · 🛰️ ${AR?'رصد':'observed at'} ${s.c.obs.name} ${s.c.obs.time}`:''}${LMK[s.c.key]?' · 🏛️ '+(AR?LMK[s.c.key].ar:LMK[s.c.key].en):''}${PH[s.c.key]&&PH[s.c.key].credit?` · <a href='${PH[s.c.key].page||'#'}' target='_blank' rel='noopener' style='color:inherit'>📷 ${PH[s.c.key].credit}</a>`:''}</div>
  <div class='cond'>${c[0]} ${c[1]}</div><div class='row'><span>🌡️ ${T.feels} ${Math.round(s.f)}°</span>
  <span><svg class='comp' viewBox='0 0 20 20' style='transform:rotate(${(s.d+180)%360}deg)'><path d='M10 1 L15 17 L10 13 L5 17 Z' fill='#fff'/></svg>${Math.round(s.w)} ${T.wind}</span>
  <span>💧 ${Math.round(s.h)}% ${T.hum}</span></div>`;
 if(anim){['tmp','meta'].forEach(id=>{const e=document.getElementById(id);e.classList.remove('fade');void e.offsetWidth;e.classList.add('fade');});}
 [...document.querySelectorAll('.hr')].forEach((h,i)=>h.classList.toggle('on',i===k));
 const raw=narrative(s);typeAI(raw);}
function strip(){const st0=document.getElementById('strip');st0.innerHTML=`<div class='lane'>${curve()}<div class='rowh' id='rowh'></div></div>`;const st=document.getElementById('rowh');const b=document.createElement('button');b.className='play';b.textContent='▶';
 b.onclick=()=>{if(playT){clearInterval(playT);playT=null;b.textContent='▶';return;}b.textContent='⏸';playT=setInterval(()=>{k=(k+1)%P.times.length;render(false);
  const on=document.querySelector('.hr.on');if(on)on.scrollIntoView({block:'nearest',inline:'center',behavior:'smooth'});},1600);};st.appendChild(b);
 const c=P.cities[ci];P.times.forEach((t,i)=>{const s0={storm:c.storm[i]||0,rain:c.rain[i]||0,fog:c.fog[i]||0,dust:c.dust[i]||0,kous:c.kous[i]||0,h:c.h[i]||0,w:c.w[i]||0,gs:c.g[i]||0,sun:sun(c.lat,c.lon,P.iso[i])};
  const d=document.createElement('div');d.className='hr';d.innerHTML=`<div class='d'>${i===0||P.times[i]==='00:00'?dayWord(i):'&nbsp;'}</div><div class='h'>${i===0?T.now:t.slice(0,2)}</div><div class='i'>${cond(s0)[0]}</div><div class='t'>${Math.round(c.t[i]??0)}°</div>`;
  d.onclick=()=>{k=i;render(true);};st.appendChild(d);});}
function chips(){const ch=document.getElementById('chips');P.cities.forEach((c,i)=>{const b=document.createElement('button');b.className='chip'+(i===ci?' on':'');b.textContent=c.name;
 b.onclick=()=>{ci=i;document.querySelectorAll('.chip').forEach((x,j)=>x.classList.toggle('on',j===i));clouds=[];drops=[];dusts=[];buildScene();strip();render(true);};ch.appendChild(b);});}
function tick(){const d=new Date(Date.now()+new Date().getTimezoneOffset()*6e4+4*36e5);document.getElementById('clk').firstChild.textContent=d.toTimeString().slice(0,8);}
setInterval(tick,1000);tick();
setTimeout(()=>{document.getElementById('arc').setAttribute('stroke-dasharray',SCORE+' 100');let s0=null;(function f(ts){if(!s0)s0=ts;const p=Math.min(1,(ts-s0)/1600);
 document.getElementById('scv').textContent=Math.round(SCORE*(1-Math.pow(1-p,3)));if(p<1)requestAnimationFrame(f);})(performance.now());},300);
window.addEventListener('resize',size);
// the card's height follows its text (long summaries on phones): keep the canvas and the page frame in step
function fitFrame(){const w=document.getElementById('wrap');if(!w)return;
 if(Math.abs(cv.clientHeight-H)>1||Math.abs(cv.clientWidth-W)>1)size();
 try{const fe=window.frameElement;if(fe){const want=Math.ceil(w.offsetHeight)+20;if(Math.abs((parseFloat(fe.style.height)||fe.offsetHeight)-want)>1)fe.style.height=want+'px';
  // Streamlit holds the frame in a box of the original height: grow that box too, or the cards below overlap the card
  let a=fe.parentElement;for(let i=0;i<3&&a;i++,a=a.parentElement){const box=a.getAttribute('data-testid')==='stElementContainer';
   if(box||a.style.height||a.getBoundingClientRect().height<want-1){a.style.height=want+'px';a.style.minHeight=want+'px';}if(box)break;}}}catch(e){}}
if(window.ResizeObserver)new ResizeObserver(()=>requestAnimationFrame(fitFrame)).observe(document.getElementById('wrap'));
if(P.cities.length){size();chips();strip();render(true);requestAnimationFrame(frame);}
</script></body></html>"""


def living_sky(payload: Dict, lang: str, score: int, headline: str, height: int = 640,
               photos: Dict = None) -> str:
    """photos: optional {city_key: {"src": data-url, "mask": optional data-url, "credit": str}}."""
    ar = lang == "ar"
    tpl = LIVING_SKY.replace("__LANDMARKS__", LANDMARK_JS)
    return _fill(tpl, {"__PHOTOS__": json.dumps(photos or {}),
        "__FONT__": _FONT, "__H__": str(height), "__DIR__": "rtl" if ar else "ltr",
        "__SCL__": "مؤشر ملاءمة الطقس" if ar else "Weather friendliness",
        "__DATA__": json.dumps(payload, ensure_ascii=False), "__AR__": "true" if ar else "false",
        "__SCORE__": str(int(score)), "__HEAD__": json.dumps(headline or "", ensure_ascii=False),
    })


LANDMARK_JS = r"""// ================= landmarks (drawn) + real-photo compositing =================
const LM=document.createElement('canvas'),lx=LM.getContext('2d');
const PH=__PHOTOS__;const photoCache={};
function lmSize(){LM.width=W*DPR;LM.height=H*DPR;lx.setTransform(DPR,0,0,DPR,0,0);}
function crenel(g,x1,x2,y,sz){g.beginPath();for(let x=x1;x<x2-sz*.5;x+=sz*2){g.rect(x,y-sz,sz,sz+1);}g.fill();}
function stepped(g,x1,x2,y,sz){for(let x=x1;x<x2-sz;x+=sz*1.6){g.beginPath();g.moveTo(x,y);g.lineTo(x+sz*.3,y-sz);g.lineTo(x+sz*.7,y-sz);g.lineTo(x+sz,y);g.fill();}}
function palm(g,x,y,h,col){g.strokeStyle=col;g.lineWidth=Math.max(2,h*.06);g.beginPath();g.moveTo(x,y);g.quadraticCurveTo(x+h*.12,y-h*.55,x+h*.05,y-h);g.stroke();
 g.fillStyle=col;for(let f=0;f<7;f++){const a=-Math.PI/2+(f-3)*.45;g.beginPath();g.ellipse(x+h*.05+Math.cos(a)*h*.22,y-h+Math.sin(a)*h*.1+h*.06,h*.25,h*.05,a*.6,0,6.29);g.fill();}}
function camel(g,x,y,s,col){g.fillStyle=col;g.strokeStyle=col;g.lineWidth=2.2*s;g.beginPath();g.ellipse(x,y-18*s,15*s,7*s,0,0,6.29);g.fill();
 g.beginPath();g.ellipse(x-2*s,y-25*s,7*s,6*s,0,0,6.29);g.fill();g.beginPath();g.moveTo(x+12*s,y-20*s);g.quadraticCurveTo(x+22*s,y-22*s,x+22*s,y-34*s);g.stroke();
 g.beginPath();g.ellipse(x+25*s,y-34*s,5*s,2.6*s,.2,0,6.29);g.fill();[-10,-5,7,12].forEach(d=>{g.beginPath();g.moveTo(x+d*s,y-14*s);g.lineTo(x+d*s+(d%2?1:-1)*s,y);g.stroke();});}
// each landmark draws in a flat "material" colour; light is applied afterwards
const LMK={
 auh:{ar:'جامع الشيخ زايد الكبير',en:'Sheikh Zayed Grand Mosque',mat:[242,240,232],night:[170,200,255],
  draw(g,cx,b,s){g.fillStyle='#fff';g.fillRect(cx-230*s,b-38*s,460*s,38*s);
   g.fillStyle='rgba(0,0,0,.18)';for(let i=-10;i<=10;i++){g.beginPath();g.ellipse(cx+i*21*s,b-20*s,6*s,13*s,0,Math.PI,0);g.rect(cx+i*21*s-6*s,b-20*s,12*s,18*s);g.fill();}
   g.fillStyle='#fff';const dome=(x,y,r,h)=>{g.fillRect(x-r*.85,y-h*.25,r*1.7,h*.25);g.beginPath();g.moveTo(x-r,y-h*.25);g.bezierCurveTo(x-r,y-h*1.05,x-r*.15,y-h*1.05,x,y-h*1.25);
    g.bezierCurveTo(x+r*.15,y-h*1.05,x+r,y-h*1.05,x+r,y-h*.25);g.fill();g.fillRect(x-1.2*s,y-h*1.45,2.4*s,h*.22);g.beginPath();g.arc(x,y-h*1.5,4*s,0,6.29);g.fill();};
   [[-175,20,28],[175,20,28],[-120,26,36],[120,26,36],[-70,34,48]].forEach(d=>dome(cx+d[0]*s,b-38*s,d[1]*s,d[2]*s));dome(cx+70*s,b-38*s,34*s,48*s);
   dome(cx,b-38*s,64*s,96*s);
   [-225,225].forEach(dx=>{const x=cx+dx*s;g.fillRect(x-7*s,b-250*s,14*s,212*s);[-120,-175,-225].forEach(yy=>g.fillRect(x-11*s,b+yy*s,22*s,5*s));
    g.beginPath();g.ellipse(x,b-252*s,7*s,10*s,0,Math.PI,0);g.fill();g.fillRect(x-1*s,b-275*s,2*s,16*s);});}},
 dxb:{ar:'برج خليفة',en:'Burj Khalifa',mat:[175,190,205],night:[200,220,255],
  draw(g,cx,b,s){const T=[[78,52],[66,60],[56,56],[47,52],[38,48],[30,42],[23,36],[17,30],[12,24],[8,18]];let y=b;
   T.forEach((t,i)=>{const off=(i%3-1)*4*s;g.fillRect(cx-t[0]*s/2+off,y-t[1]*s,t[0]*s,t[1]*s+1);y-=t[1]*s;});
   g.beginPath();g.moveTo(cx-4*s,y);g.lineTo(cx,y-95*s);g.lineTo(cx+4*s,y);g.fill();
   [[-150,120,40],[-110,170,30],[140,150,46],[190,110,36],[-200,90,50],[230,75,40]].forEach(t=>{g.globalAlpha=.75;g.fillRect(cx+t[0]*s,b-t[1]*s,t[2]*s,t[1]*s);g.globalAlpha=1;});},
  lights(g,cx,b,s,now,night){if(!night)return;const top=b-(52+60+56+52+48+42+36+30+24+18)*s;
   g.fillStyle=`rgba(255,60,60,${.5+.5*Math.sin(now/400)})`;g.beginPath();g.arc(cx,top-95*s,3.5*s,0,6.29);g.fill();
   for(let i=0;i<70;i++){const yy=b-Math.random()*(b-top);const w=Math.max(4,78*(1-(b-yy)/(b-top)))*s;g.fillStyle=`rgba(255,255,255,${Math.random()*.9})`;g.fillRect(cx+(Math.random()-.5)*w,yy,1.6,1.6);}}},
 shj:{ar:'مسجد النور',en:'Al Noor Mosque',mat:[236,232,222],night:[255,230,190],reflect:true,
  draw(g,cx,b,s){g.fillRect(cx-120*s,b-55*s,240*s,55*s);g.fillStyle='rgba(0,0,0,.16)';for(let i=-4;i<=4;i++){g.beginPath();g.ellipse(cx+i*26*s,b-26*s,8*s,15*s,0,Math.PI,0);g.rect(cx+i*26*s-8*s,b-26*s,16*s,24*s);g.fill();}
   g.fillStyle='#fff';[[-70,30],[70,30]].forEach(d=>{g.beginPath();g.arc(cx+d[0]*s,b-55*s,d[1]*s,Math.PI,0);g.fill();});
   g.fillRect(cx-52*s,b-95*s,104*s,40*s);g.beginPath();g.arc(cx,b-95*s,52*s,Math.PI,0);g.fill();g.fillRect(cx-1.2*s,b-170*s,2.4*s,24*s);
   g.beginPath();g.moveTo(cx-4*s,b-160*s);g.arc(cx,b-162*s,4*s,0,6.29);g.fill();
   [-150,150].forEach(dx=>{const x=cx+dx*s;g.fillRect(x-6*s,b-230*s,12*s,230*s);g.fillRect(x-9*s,b-170*s,18*s,4*s);g.fillRect(x-9*s,b-205*s,18*s,4*s);
    g.beginPath();g.moveTo(x-6*s,b-230*s);g.lineTo(x,b-268*s);g.lineTo(x+6*s,b-230*s);g.fill();});}},
 rak:{ar:'قلعة ضاية',en:'Dhayah Fort',mat:[196,160,112],night:[255,190,120],
  draw(g,cx,b,s){g.fillStyle='rgb(150,120,90)';g.beginPath();g.moveTo(cx-190*s,b);g.bezierCurveTo(cx-120*s,b-30*s,cx-70*s,b-120*s,cx-20*s,b-128*s);
   g.lineTo(cx+45*s,b-126*s);g.bezierCurveTo(cx+90*s,b-110*s,cx+130*s,b-30*s,cx+200*s,b);g.fill();g.fillStyle='#fff';
   const y=b-126*s;g.fillRect(cx-45*s,y-38*s,95*s,38*s);crenel(g,cx-45*s,cx+50*s,y-38*s,6*s);
   g.fillRect(cx+20*s,y-70*s,30*s,70*s);crenel(g,cx+20*s,cx+50*s,y-70*s,5*s);g.fillRect(cx-60*s,y-58*s,26*s,58*s);crenel(g,cx-60*s,cx-34*s,y-58*s,5*s);
   g.fillStyle='rgba(0,0,0,.35)';g.fillRect(cx-5*s,y-20*s,8*s,12*s);g.fillRect(cx+30*s,y-50*s,5*s,9*s);
   g.strokeStyle='rgba(255,255,255,.8)';g.lineWidth=2*s;g.beginPath();g.moveTo(cx-140*s,b-5*s);g.lineTo(cx-90*s,b-50*s);g.lineTo(cx-60*s,b-80*s);g.lineTo(cx-40*s,b-110*s);g.stroke();},
  extra(g,cx,b,s,col){for(let i=0;i<9;i++)palm(g,cx-260*s+i*62*s,b+6*s,(52+(i%3)*14)*s,col);}},
 fuj:{ar:'قلعة الفجيرة',en:'Fujairah Fort',mat:[200,168,122],night:[255,190,120],
  draw(g,cx,b,s){g.fillStyle='rgb(120,100,82)';g.beginPath();g.moveTo(cx-200*s,b);g.quadraticCurveTo(cx-120*s,b-58*s,cx,b-62*s);g.quadraticCurveTo(cx+120*s,b-58*s,cx+210*s,b);g.fill();
   g.fillStyle='#fff';const y=b-60*s;g.fillRect(cx-110*s,y-42*s,220*s,42*s);crenel(g,cx-110*s,cx+110*s,y-42*s,6*s);
   const tower=(x,w,h)=>{g.fillRect(x-w/2,y-h,w,h);g.beginPath();g.ellipse(x,y-h,w/2,w*.12,0,0,6.29);g.fill();crenel(g,x-w/2,x+w/2,y-h,5*s);};
   tower(cx-100*s,40*s,88*s);tower(cx+20*s,48*s,120*s);tower(cx+100*s,36*s,80*s);g.fillRect(cx-55*s,y-96*s,42*s,96*s);crenel(g,cx-55*s,cx-13*s,y-96*s,5*s);
   g.fillStyle='rgba(0,0,0,.35)';[[-100,-60],[20,-90],[100,-55],[-34,-70]].forEach(p=>g.fillRect(cx+p[0]*s-2.5*s,y+p[1]*s,5*s,10*s));
   g.fillStyle='#fff';g.fillRect(cx+20*s,y-150*s,1.5*s,30*s);},
  flag(g,cx,b,s,now,wx){const y=b-60*s-150*s;const w=26*s,h=16*s,wav=Math.sin(now/220)*2*s;
   [['#00732f',0],['#ffffff',1],['#000000',2]].forEach(c=>{g.fillStyle=c[0];g.beginPath();g.moveTo(cx+22*s,y+c[1]*h/3);g.quadraticCurveTo(cx+22*s+w/2,y+c[1]*h/3+wav,cx+22*s+w,y+c[1]*h/3);
    g.lineTo(cx+22*s+w,y+(c[1]+1)*h/3);g.quadraticCurveTo(cx+22*s+w/2,y+(c[1]+1)*h/3+wav,cx+22*s,y+(c[1]+1)*h/3);g.fill();});g.fillStyle='#ef3340';g.fillRect(cx+21*s,y,6*s,h);}},
 ain:{ar:'قلعة الجاهلي',en:'Al Jahili Fort',mat:[206,170,124],night:[255,195,130],
  draw(g,cx,b,s){g.fillRect(cx-240*s,b-60*s,330*s,60*s);stepped(g,cx-240*s,cx+90*s,b-60*s,9*s);
   g.fillRect(cx-60*s,b-95*s,60*s,95*s);stepped(g,cx-60*s,cx,b-95*s,8*s);
   const x=cx+150*s;[[88,48],[72,40],[56,36],[42,30]].reduce((y,t)=>{g.fillRect(x-t[0]*s/2,y-t[1]*s,t[0]*s,t[1]*s);g.beginPath();g.ellipse(x,y-t[1]*s,t[0]*s/2,6*s,0,0,6.29);g.fill();
    stepped(g,x-t[0]*s/2,x+t[0]*s/2,y-t[1]*s,7*s);return y-t[1]*s-2*s;},b);
   g.fillStyle='rgba(0,0,0,.3)';g.fillRect(cx-120*s,b-34*s,26*s,34*s);for(let i=0;i<5;i++)g.fillRect(cx-210*s+i*55*s,b-44*s,5*s,9*s);
   [[0,-30],[0,-75],[0,-115],[0,-150]].forEach(p=>g.fillRect(x-3*s,b+p[1]*s,6*s,10*s));},
  extra(g,cx,b,s,col){[-320,-290,-262,60,250,285,320].forEach((d,i)=>palm(g,cx+d*s,b+4*s,(70+(i%3)*16)*s,col));}},
 liwa:{ar:'تل مرعب',en:'Moreeb Dune',mat:[226,164,92],night:[120,90,70],
  draw(g,cx,b,s){g.beginPath();g.moveTo(cx-420*s,b+10*s);g.bezierCurveTo(cx-260*s,b-40*s,cx-60*s,b-210*s,cx+30*s,b-215*s);g.bezierCurveTo(cx+60*s,b-150*s,cx+180*s,b-20*s,cx+420*s,b+10*s);g.fill();
   g.fillStyle='rgba(120,60,20,.35)';g.beginPath();g.moveTo(cx+30*s,b-215*s);g.bezierCurveTo(cx+60*s,b-150*s,cx+180*s,b-20*s,cx+420*s,b+10*s);g.lineTo(cx+30*s,b+10*s);g.fill();},
  extra(g,cx,b,s,col,now){for(let i=0;i<4;i++){const t=((now/60000)+i*.06)%1;const px=cx-250*s+t*240*s;const py=b+10*s-(Math.pow(t,1.3))*190*s;camel(g,px,py,.75*s,col);}}},
 jais:{ar:'طريق جبل جيس',en:'Jebel Jais road',mat:[110,100,95],night:[40,40,50],
  draw(g,cx,b,s){g.beginPath();g.moveTo(cx-460*s,b+10*s);g.lineTo(cx-200*s,b-170*s);g.lineTo(cx-120*s,b-140*s);g.lineTo(cx-40*s,b-250*s);g.lineTo(cx+60*s,b-190*s);g.lineTo(cx+180*s,b-230*s);g.lineTo(cx+460*s,b+10*s);g.fill();},
  road:[[-380,0],[-240,-40],[-320,-70],[-170,-100],[-260,-125],[-110,-150],[-60,-200],[10,-180],[60,-170]],
  extra(g,cx,b,s,col,now,night){const R=this.road.map(p=>[cx+p[0]*s,b+p[1]*s]);g.strokeStyle=night?'rgba(255,214,140,.55)':'rgba(60,55,50,.9)';g.lineWidth=3*s;
   g.beginPath();R.forEach((p,i)=>i?g.lineTo(p[0],p[1]):g.moveTo(p[0],p[1]));g.stroke();
   if(night){for(let c=0;c<5;c++){const t=((now/9000)+c/5)%1;const L=R.length-1,f=t*L,i=Math.floor(f),u=f-i;const p=[R[i][0]+(R[i+1][0]-R[i][0])*u,R[i][1]+(R[i+1][1]-R[i][1])*u];
    g.fillStyle=c%2?'rgba(255,80,80,.95)':'rgba(255,250,220,.95)';g.beginPath();g.arc(p[0],p[1],2.6*s,0,6.29);g.fill();}}}}
};
function skyMask(img){const w=480,h=Math.round(img.height*w/img.width);const c=document.createElement('canvas');c.width=w;c.height=h;const g=c.getContext('2d');g.drawImage(img,0,0,w,h);
 const d=g.getImageData(0,0,w,h).data;
 // sky = bluish/neutral and bright enough; clouds = very bright, low saturation and not warm (so white marble or plaster is kept)
 const isSky=i=>{const r=d[i],gg=d[i+1],b=d[i+2],br=(r+gg+b)/3,sat=Math.max(r,gg,b)-Math.min(r,gg,b);
  const blue=b>=r+6&&b>=gg-20&&br>60;const cloud=br>170&&sat<38&&b>=r-3;const haze=br>150&&sat<26&&b>=r-6;return blue||cloud||haze;};
 const sky=new Uint8Array(w*h),q=[];
 for(let x=0;x<w;x++){const i=x*4;if(isSky(i)){sky[x]=1;q.push(x);}}
 // flood fill from the top edge through connected sky-like pixels (fills gaps between towers, keeps buildings)
 while(q.length){const p=q.pop(),x=p%w,y=(p/w)|0;const nb=[p-1,p+1,p+w,p-w];
  for(let k=0;k<4;k++){const n=nb[k];if(n<0||n>=w*h)continue;if(k<2&&((n/w)|0)!==y)continue;if(sky[n])continue;
   if(isSky(n*4)&&((n/w)|0)<h*.9){sky[n]=1;q.push(n);}}}
 const mc=document.createElement('canvas');mc.width=w;mc.height=h;const mg=mc.getContext('2d');const id=mg.createImageData(w,h);
 for(let i=0;i<w*h;i++)id.data[i*4+3]=sky[i]?0:255;mg.putImageData(id,0,0);
 // feather the edge
 const fc=document.createElement('canvas');fc.width=w;fc.height=h;const fg=fc.getContext('2d');fg.filter='blur(1.2px)';fg.drawImage(mc,0,0);return fc;}
// ---- real photos: local folder first, otherwise Wikimedia Commons (free licences, credited automatically) ----
const COMMONS={
 auh:{files:['First_Tower,_Qasr_al-Hosn,_Abu_Dhabi.jpg'],q:['Qasr al-Hosn Abu Dhabi','Sheikh Zayed Grand Mosque exterior']},
 dxb:{files:['Burj_Dubai_001.jpg'],q:['Burj Khalifa skyline','Burj Khalifa Downtown Dubai']},
 shj:{files:[],q:['Al Noor Mosque Sharjah','Khalid Lagoon Sharjah mosque']},
 rak:{files:[],q:['Dhayah Fort','Dhayah fort Ras Al Khaimah']},
 fuj:{files:['Fujairah_Fort_Side_View,_Fujairah,_UAE.jpg'],q:['Fujairah Fort']},
 ain:{files:[],q:['Al Jahili Fort','Jahili Fort Al Ain']},
 liwa:{files:['Dune_ranges_(4184948167).jpg','Liwa_Desert.JPG'],q:['Moreeb dune Liwa','Liwa Oasis dunes']},
 jais:{files:['Jebel_Jais_Mountain_Ranges_as_viewed_from_Ras_Al_Khaimah,_United_Arab_Emirates.jpg','Foggy_morning_at_Jebal_Jais.jpg'],q:['Jebel Jais mountain road','Jebel Jais']}};
const API='https://commons.wikimedia.org/w/api.php?format=json&origin=*&action=query&prop=imageinfo&iiprop=url|size|extmetadata|mime&iiurlwidth=1600';
function stripHtml(h){const d=document.createElement('div');d.innerHTML=h||'';return (d.textContent||'').trim().replace(/\s+/g,' ').slice(0,60);}
function pickBest(pages){const c=Object.values(pages||{}).map(p=>({p,ii:(p.imageinfo||[])[0]})).filter(o=>o.ii&&/jpeg|png|webp/.test(o.ii.mime||'')&&o.ii.thumburl
  &&/\/wikipedia\/commons\//.test(o.ii.url||'')&&o.ii.width>=900&&o.ii.width/o.ii.height>=1.15&&o.ii.width/o.ii.height<=3.2);
 c.sort((a,b)=>(b.ii.width*Math.min(1,1.8/(b.ii.width/b.ii.height)))-(a.ii.width*Math.min(1,1.8/(a.ii.width/a.ii.height))));return c[0];}
async function resolveCommons(key){const cfg=COMMONS[key];if(!cfg)return null;
 try{const c=JSON.parse(localStorage.getItem('71wm_ph_'+key)||'null');if(c&&Date.now()-c.t<7*864e5)return c;}catch(e){}
 let best=null;
 if(cfg.files.length){try{const r=await fetch(API+'&titles='+encodeURIComponent(cfg.files.map(f=>'File:'+f).join('|')));const j=await r.json();best=pickBest(j.query&&j.query.pages);}catch(e){}}
 for(const q of cfg.q){if(best)break;try{const r=await fetch(API+'&generator=search&gsrnamespace=6&gsrlimit=20&gsrsearch='+encodeURIComponent(q+' filetype:bitmap'));
  const j=await r.json();best=pickBest(j.query&&j.query.pages);}catch(e){}}
 if(!best)return null;const m=best.ii.extmetadata||{};
 const out={src:best.ii.thumburl,credit:[stripHtml(m.Artist&&m.Artist.value),stripHtml(m.LicenseShortName&&m.LicenseShortName.value),'Wikimedia Commons'].filter(Boolean).join(' · '),
  page:best.ii.descriptionurl,t:Date.now()};try{localStorage.setItem('71wm_ph_'+key,JSON.stringify(out));}catch(e){}return out;}
function loadPhoto(key){if(photoCache[key]!==undefined)return photoCache[key];photoCache[key]=null;
 const start=src=>{const img=new Image();img.crossOrigin='anonymous';
  img.onload=()=>{let mask=null;try{mask=skyMask(img);}catch(e){mask=null;}
   if(!mask){photoCache[key]={failed:true};return;}photoCache[key]={img,mask,ready:true,t0:performance.now()};
   if(P.cities[ci]&&P.cities[ci].key===key)render(false);};
  img.onerror=()=>{photoCache[key]={failed:true};};img.src=src;};
 const local=PH[key];
 if(local&&local.mask){const img=new Image(),mk=new Image();let n=0;const done=()=>{if(++n===2){photoCache[key]={img,mask:mk,ready:true,t0:performance.now()};}};
  img.onload=done;mk.onload=done;img.src=local.src;mk.src=local.mask;return null;}
 if(local){start(local.src);return null;}
 resolveCommons(key).then(r=>{if(r){PH[key]={src:r.src,credit:r.credit,page:r.page,remote:true};start(r.src);}else photoCache[key]={failed:true};});
 return null;}
function photoReady(key){const p=photoCache[key];return !!(p&&p.ready);}
function lightOverlay(g,s,el,night,bx,x0,x1,y0,y1){const dl=Math.max(0,Math.min(1,(el+4)/22)),warm=el>-6&&el<14?1-Math.abs(el-4)/10:0;g.globalCompositeOperation='source-atop';
 // ambient darkness/tint
 const amb=night?'rgba(10,16,40,.72)':`rgba(30,40,70,${(1-dl)*.6})`;g.fillStyle=amb;g.fillRect(x0,y0,x1-x0,y1-y0);
 if(warm>0){g.fillStyle=`rgba(255,140,60,${warm*.28})`;g.fillRect(x0,y0,x1-x0,y1-y0);}
 if(!night){const side=g.createLinearGradient(x0,0,x1,0);const lit=bx>(x0+x1)/2;side.addColorStop(lit?0:1,`rgba(0,10,30,${.28*dl})`);side.addColorStop(lit?1:0,'rgba(255,245,220,0)');g.fillStyle=side;g.fillRect(x0,y0,x1-x0,y1-y0);}
 const cl=Math.min(1,Math.max(s.storm,s.rain)/90);if(cl>0){g.fillStyle=`rgba(40,50,65,${cl*.35})`;g.fillRect(x0,y0,x1-x0,y1-y0);}
 const du=Math.max(0,(s.dust-30)/70);if(du>0){g.fillStyle=`rgba(200,150,90,${du*.45})`;g.fillRect(x0,y0,x1-x0,y1-y0);}
 if(flash>0){g.fillStyle=`rgba(255,255,255,${flash*.5})`;g.fillRect(x0,y0,x1-x0,y1-y0);}
 g.globalCompositeOperation='source-over';}
function drawLandmark(s,el,night,ground,now,bx){const key=s.c.key,L=LMK[key];if(!L)return;
 lx.clearRect(0,0,W,H);const sc=Math.min(W/1150,H/640)*1.0;const cx=W*(AR?.36:.64),b=ground+2;
 const ph=loadPhoto(key);let usedPhoto=false;
 if(ph&&ph.ready){lx.globalAlpha=Math.min(1,(now-ph.t0)/1400);const iw=ph.img.width,ih=ph.img.height;const k=Math.max(W/iw,H/ih),tw=iw*k,th=ih*k,x0=(W-tw)/2,y0=(H-th)/2;
  lx.drawImage(ph.img,x0,y0,tw,th);lx.globalCompositeOperation='destination-in';lx.drawImage(ph.mask,x0,y0,tw,th);lx.globalCompositeOperation='source-over';
  lightOverlay(lx,s,el,night,bx,0,W,0,H);
  if(night){lx.globalCompositeOperation='source-atop';const fl=lx.createRadialGradient(W/2,H*.85,20,W/2,H*.85,H*.8);
   fl.addColorStop(0,`rgba(${L.night.join(',')},.45)`);fl.addColorStop(1,`rgba(${L.night.join(',')},0)`);lx.fillStyle=fl;lx.fillRect(0,0,W,H);lx.globalCompositeOperation='source-over';}
  lx.globalAlpha=1;usedPhoto=Math.min(1,(now-ph.t0)/1400)>=1;}
 else{lx.fillStyle=`rgb(${L.mat.join(',')})`;L.draw(lx,cx,b,sc);
  const veg=night?'#0b1220':'#2f4a1e';if(L.extra)L.extra.call(L,lx,cx,b,sc,key==='liwa'?(night?'#120d0a':'#3b2a1a'):veg,now,night);
  lightOverlay(lx,s,el,night,bx,0,W,0,H);
  if(night&&key!=='liwa'&&key!=='jais'){lx.globalCompositeOperation='source-atop';const k0=key==='dxb'?.45:.85;
   const fl=lx.createLinearGradient(0,b,0,b-320*sc);fl.addColorStop(0,`rgba(${L.night.join(',')},${k0})`);fl.addColorStop(.6,`rgba(${L.night.join(',')},${k0*.6})`);
   fl.addColorStop(1,`rgba(${L.night.join(',')},${k0*.3})`);lx.fillStyle=fl;lx.fillRect(0,0,W,H);
   const sh=lx.createLinearGradient(cx-260*sc,0,cx+260*sc,0);sh.addColorStop(0,'rgba(0,0,20,.35)');sh.addColorStop(.5,'rgba(0,0,20,0)');sh.addColorStop(1,'rgba(0,0,20,.35)');
   lx.fillStyle=sh;lx.fillRect(0,0,W,H);lx.globalCompositeOperation='source-over';}
  if(L.lights)L.lights(lx,cx,b,sc,now,night);if(L.flag)L.flag(lx,cx,b,sc,now);}
 const wet=(s.rain>=40||s.storm>=50);const water=L.reflect||(s.c.scene==='city'||s.c.scene==='coastmtn');
 if(!usedPhoto&&(water||wet)){cx_.save();cx_.globalAlpha=water?(wet?.42:.3):.25;cx_.translate(0,2*b);cx_.scale(1,-1);
  cx_.beginPath();cx_.rect(0,b-(H-b),W,H-b);cx_.clip();cx_.drawImage(LM,0,0,W,H);cx_.restore();
  const fade=cx_.createLinearGradient(0,b,0,H);fade.addColorStop(0,'rgba(0,0,0,0)');fade.addColorStop(1,night?'rgba(3,8,20,.85)':'rgba(8,40,70,.6)');cx_.fillStyle=fade;cx_.fillRect(0,b,W,H-b);}
 if(night&&!usedPhoto&&key!=='liwa'&&key!=='jais'){const hg=cx_.createRadialGradient(cx,b-90*sc,10,cx,b-90*sc,260*sc);hg.addColorStop(0,`rgba(${L.night.join(',')},.28)`);hg.addColorStop(1,'rgba(0,0,0,0)');
  cx_.fillStyle=hg;cx_.fillRect(0,0,W,H);}
 cx_.drawImage(LM,0,0,W,H);
 return usedPhoto;}
"""


SKYLINE3D = r"""<!doctype html><html><head><meta charset='utf-8'><style>
__FONT__
*{box-sizing:border-box;margin:0;padding:0}html,body{background:transparent;font-family:'Tajawal',system-ui,sans-serif;overflow:hidden}
.w{position:relative;height:__H__px;border-radius:28px;overflow:hidden;background:radial-gradient(ellipse at 50% 30%,#0c2a4d 0%,#020617 70%);
 border:1px solid rgba(148,163,184,.2);box-shadow:0 26px 60px rgba(2,6,23,.45);direction:__DIR__}
canvas{position:absolute;inset:0;width:100%;height:100%;cursor:grab}canvas:active{cursor:grabbing}
.bar{position:absolute;z-index:3;top:14px;left:14px;right:14px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.bt{font-family:inherit;font-weight:800;font-size:13.5px;color:#cbd5e1;background:rgba(15,23,42,.75);border:1px solid rgba(148,163,184,.3);
 border-radius:99px;padding:6px 14px;cursor:pointer;backdrop-filter:blur(8px);transition:.2s}
.bt.on{background:linear-gradient(135deg,#0ea5e9,#8b5cf6);color:#fff;border-color:transparent;box-shadow:0 8px 20px rgba(139,92,246,.4)}
.tm{margin-inline-start:auto;display:flex;align-items:center;gap:10px;color:#e2e8f0;font-weight:800;direction:ltr;background:rgba(15,23,42,.75);
 padding:5px 10px;border-radius:99px;border:1px solid rgba(148,163,184,.3)}
.tm input{width:180px;accent-color:#22d3ee}
.pl{width:32px;height:32px;border-radius:50%;border:none;background:#22d3ee;color:#020617;font-weight:900;cursor:pointer}
.ai{position:absolute;z-index:3;bottom:14px;left:14px;max-width:340px;background:rgba(2,6,23,.75);border:1px solid rgba(34,211,238,.35);
 border-radius:16px;padding:10px 13px;color:#e2e8f0;font-size:13.5px;line-height:1.7;backdrop-filter:blur(8px);direction:__DIR__}
.ai b{color:#67e8f9}
.leg{position:absolute;z-index:3;bottom:14px;right:14px;background:rgba(2,6,23,.75);border:1px solid rgba(148,163,184,.3);border-radius:14px;
 padding:8px 12px;color:#e2e8f0;font-size:12px;backdrop-filter:blur(8px)}
.leg .g{width:170px;height:9px;border-radius:9px;margin:6px 0 3px}.leg .r{display:flex;justify-content:space-between;direction:ltr}
.hint{position:absolute;z-index:3;top:62px;left:50%;transform:translateX(-50%);color:#94a3b8;font-size:12.5px;background:rgba(2,6,23,.55);
 padding:3px 12px;border-radius:99px;transition:opacity 1s}
.tip{position:absolute;z-index:5;pointer-events:none;background:rgba(255,255,255,.97);color:#0f172a;border-radius:14px;padding:9px 12px;
 font-size:13px;line-height:1.65;box-shadow:0 14px 30px rgba(0,0,0,.4);display:none;min-width:170px;max-width:240px;direction:__DIR__}
.tip b{font-size:14px}.tip .bar2{height:5px;border-radius:9px;background:#e2e8f0;margin-top:5px;overflow:hidden}.tip .bar2 i{display:block;height:100%}
</style></head><body><div class='w' id='w'><canvas id='cv'></canvas>
<div class='bar'><button class='bt on' data-l='t'>🌡️ __LT__</button><button class='bt' data-l='z'>⚠️ __LZ__</button>
 <button class='bt' data-l='w'>💨 __LW__</button><button class='bt' data-l='h'>💧 __LH__</button>
 <div class='tm'><button class='pl' id='pl'>▶</button><input type='range' id='sl' min='0' max='0' value='0'><span id='tl'></span></div></div>
<div class='hint' id='hint'>__HINT__</div><div class='ai' id='ai'></div><div class='leg' id='leg'></div><div class='tip' id='tip'></div></div>
<script>
const D=__DATA__,OUT=__OUT__,AR=__AR__,PL=__PLACES__,NM=__NAMES__;
const cv=document.getElementById('cv'),c=cv.getContext('2d'),wrap=document.getElementById('w'),tip=document.getElementById('tip');
let W=0,H=0,DPR=Math.min(2,window.devicePixelRatio||1),yaw=-0.35,auto=true,layer='t',k=0,timer=null,hover=-1,drag=null,grow=0;
const LON0=54.2,LAT0=24.35,CL=Math.cos(LAT0*Math.PI/180);
const SC={t:[[5,[59,130,246]],[15,[34,211,238]],[22,[74,222,128]],[30,[250,204,21]],[38,[249,115,22]],[46,[220,38,38]]],
 w:[[0,[148,163,184]],[10,[34,211,238]],[20,[74,222,128]],[30,[250,204,21]],[45,[249,115,22]],[60,[220,38,38]]],
 z:[[0,[34,197,94]],[30,[163,230,53]],[50,[250,204,21]],[70,[249,115,22]],[90,[220,38,38]]],
 h:[[10,[217,119,6]],[35,[250,204,21]],[60,[56,189,248]],[85,[37,99,235]],[100,[30,64,175]]]};
const _tv=D.stations.flatMap(s=>s.t).filter(v=>v!=null);const RANGE={t:[Math.floor(Math.min(..._tv))-1,Math.ceil(Math.max(..._tv))+1],w:[0,60],z:[0,100],h:[0,100]},UN={t:'°',w:' km/h',z:'%',h:'%'};
function ramp(st,v){if(v==null)return [71,85,105];for(let i=1;i<st.length;i++){if(v<=st[i][0]){const a=st[i-1],b=st[i],t=Math.max(0,(v-a[0])/(b[0]-a[0]||1));
 return a[1].map((x,j)=>Math.round(x+(b[1][j]-x)*t));}}return st[st.length-1][1];}
function shade(col,f){return `rgb(${col.map(v=>Math.max(0,Math.min(255,Math.round(v*f)))).join(',')})`;}
function size(){W=wrap.clientWidth;H=wrap.clientHeight;cv.width=W*DPR;cv.height=H*DPR;c.setTransform(DPR,0,0,DPR,0,0);}
function proj(lon,lat,z){const x=(lon-LON0)*CL,y=(lat-LAT0);const cs=Math.cos(yaw),sn=Math.sin(yaw);
 const xr=x*cs-y*sn,yr=x*sn+y*cs;const S=Math.min(W/5.4,H/3.3);return {x:W/2+xr*S,y:H*.56-yr*S*.52-(z||0),d:yr};}
function val(s){return s[layer][k];}
let inside=false;function draw(ts){c.clearRect(0,0,W,H);if(auto&&!inside)yaw+=.0016;grow=Math.min(1,grow+.02);
 // glow floor
 const fl=c.createRadialGradient(W/2,H*.58,20,W/2,H*.58,W*.6);fl.addColorStop(0,'rgba(14,165,233,.18)');fl.addColorStop(1,'rgba(14,165,233,0)');c.fillStyle=fl;c.fillRect(0,0,W,H);
 // grid
 c.strokeStyle='rgba(56,189,248,.10)';c.lineWidth=1;
 for(let lo=51;lo<=57;lo+=.5){c.beginPath();for(let la=22;la<=26.8;la+=.4){const p=proj(lo,la);la===22?c.moveTo(p.x,p.y):c.lineTo(p.x,p.y);}c.stroke();}
 for(let la=22;la<=26.8;la+=.5){c.beginPath();for(let lo=51;lo<=57;lo+=.4){const p=proj(lo,la);lo===51?c.moveTo(p.x,p.y):c.lineTo(p.x,p.y);}c.stroke();}
 // land slab (extruded)
 const top=OUT.map(p=>proj(p[0],p[1],0)),bot=OUT.map(p=>proj(p[0],p[1],-14));
 c.fillStyle='rgba(8,47,73,.9)';for(let i=0;i<top.length-1;i++){c.beginPath();c.moveTo(top[i].x,top[i].y);c.lineTo(top[i+1].x,top[i+1].y);c.lineTo(bot[i+1].x,bot[i+1].y);c.lineTo(bot[i].x,bot[i].y);c.fill();}
 const lg=c.createLinearGradient(0,H*.3,0,H*.8);lg.addColorStop(0,'#0f3a5c');lg.addColorStop(1,'#0a2740');c.fillStyle=lg;
 c.beginPath();top.forEach((p,i)=>i?c.lineTo(p.x,p.y):c.moveTo(p.x,p.y));c.closePath();c.fill();
 c.shadowColor='rgba(56,189,248,.8)';c.shadowBlur=14;c.strokeStyle='#38bdf8';c.lineWidth=1.8;c.stroke();c.shadowBlur=0;
 // columns sorted far -> near
 const [lo,hi]=RANGE[layer];const order=D.stations.map((s,i)=>({s,i,p:proj(s.lon,s.lat,0)})).sort((a,b)=>b.p.d-a.p.d);
 const S=Math.min(W/5.4,H/3.3);const hmax=H*.34;const bw=Math.max(3.5,S*.028);
 window._hit=[];
 order.forEach(({s,i,p})=>{const v=val(s);if(v==null)return;const t=Math.max(0,Math.min(1,(v-lo)/(hi-lo)));const h=(6+t*hmax)*grow*(layer==='z'&&v<5?.3:1);
  const col=ramp(SC[layer],v);const cs=Math.cos(yaw),sn=Math.sin(yaw);
  // base square corners in world offsets
  const o=[[-1,-1],[1,-1],[1,1],[-1,1]].map(q=>{const dx=q[0]*bw/S,dy=q[1]*bw/S;const xr=dx*cs-dy*sn,yr=dx*sn+dy*cs;return {x:p.x+xr*S,y:p.y-yr*S*.52};});
  const tp=o.map(q=>({x:q.x,y:q.y-h}));
  // two visible side faces: pick by screen y of corners
  for(let e=0;e<4;e++){const a=o[e],b=o[(e+1)%4];const midy=(a.y+b.y)/2;if(midy<p.y)continue;
   c.fillStyle=shade(col,e%2?.62:.8);c.beginPath();c.moveTo(a.x,a.y);c.lineTo(b.x,b.y);c.lineTo(tp[(e+1)%4].x,tp[(e+1)%4].y);c.lineTo(tp[e].x,tp[e].y);c.fill();}
  c.fillStyle=shade(col,i===hover?1.25:1.05);c.beginPath();tp.forEach((q,j)=>j?c.lineTo(q.x,q.y):c.moveTo(q.x,q.y));c.closePath();c.fill();
  if((s.z[k]||0)>=50){const r=6+((ts/30)%22);c.strokeStyle=`rgba(${ramp(SC.z,s.z[k]).join(',')},${1-r/28})`;c.lineWidth=2;c.beginPath();c.ellipse(p.x,p.y,r,r*.52,0,0,6.29);c.stroke();}
  window._hit.push({i,x:p.x,y1:p.y-h,y2:p.y,w:bw+3});});
 // city labels
 PL.forEach(q=>{const p=proj(q[2],q[1],0);c.font='800 14px Tajawal, system-ui';c.textAlign='center';c.lineWidth=4;c.strokeStyle='rgba(2,6,23,.9)';
  c.strokeText(q[0],p.x,p.y+22);c.fillStyle='#e2e8f0';c.fillText(q[0],p.x,p.y+22);});
 requestAnimationFrame(draw);}
function legend(){const st=SC[layer];document.getElementById('leg').innerHTML=`<b>${NM[layer]}</b><div class='g' style='background:linear-gradient(90deg,${st.map(x=>`rgb(${x[1]})`).join(',')})'></div><div class='r'><span>${RANGE[layer][0]}${UN[layer]}</span><span>${RANGE[layer][1]}${UN[layer]}</span></div>`;}
function aiText(){let b=null,z=null,w=null;D.stations.forEach(s=>{if(s.t[k]!=null&&(!b||s.t[k]>b.t[k]))b=s;if(s.z[k]!=null&&(!z||s.z[k]>z.z[k]))z=s;if(s.w[k]!=null&&(!w||s.w[k]>w.w[k]))w=s;});
 const day=AR?['اليوم','غداً','بعد غد'][D.days[k]]:['Today','Tomorrow','Day 3'][D.days[k]];document.getElementById('tl').textContent=`${day} ${D.times[k]}`;
 document.getElementById('ai').innerHTML=AR?`🧠 <b>قراءة آلية · ${D.times[k]}</b><br>الأعلى حرارة <b>${b.t[k]}°</b> ${b.n}<br>الأقوى رياحاً <b>${w.w[k]} كم/س</b> ${w.n}<br>الأعلى خطراً <b>${z.z[k]}%</b> ${z.n}`
  :`🧠 <b>Auto read · ${D.times[k]}</b><br>Hottest <b>${b.t[k]}°</b> ${b.n}<br>Windiest <b>${w.w[k]} km/h</b> ${w.n}<br>Highest risk <b>${z.z[k]}%</b> ${z.n}`;}
function showTip(i,mx,my){const s=D.stations[i];const zc=ramp(SC.z,s.z[k]||0);
 tip.innerHTML=`<b>${s.n}</b><br>🌡️ ${s.t[k]??'—'}° &nbsp; 💨 ${s.w[k]??'—'} km/h<br>💧 ${s.h[k]??'—'}% &nbsp; ⚠️ ${s.z[k]??'—'}%<div class='bar2'><i style='width:${s.z[k]||0}%;background:rgb(${zc})'></i></div>`;
 tip.style.display='block';const tw=tip.offsetWidth,th=tip.offsetHeight,pad=12;
 let x=mx+16,y=my+16;if(x+tw>W-pad)x=mx-tw-16;if(x<pad)x=pad;if(y+th>H-pad)y=my-th-16;if(y<pad)y=pad;tip.style.left=x+'px';tip.style.top=y+'px';}
function pick(mx,my){let best=-1,bd=1e9;(window._hit||[]).forEach(h=>{if(mx>=h.x-h.w&&mx<=h.x+h.w&&my>=h.y1-4&&my<=h.y2+4){const d=Math.abs(mx-h.x);if(d<=bd){bd=d;best=h.i;}}});return best;}
cv.addEventListener('pointerdown',e=>{drag={x:e.clientX,yaw};auto=false;document.getElementById('hint').style.opacity=0;cv.setPointerCapture(e.pointerId);});
cv.addEventListener('pointerup',()=>drag=null);
cv.addEventListener('pointermove',e=>{const r=cv.getBoundingClientRect(),mx=e.clientX-r.left,my=e.clientY-r.top;
 if(drag){yaw=drag.yaw+(e.clientX-drag.x)/220;tip.style.display='none';return;}
 hover=pick(mx,my);if(hover>=0)showTip(hover,mx,my);else tip.style.display='none';});
cv.addEventListener('pointerenter',()=>inside=true);
cv.addEventListener('pointerleave',()=>{inside=false;hover=-1;tip.style.display='none';});
const sl=document.getElementById('sl');sl.max=D.times.length-1;sl.oninput=e=>{k=+e.target.value;aiText();};
document.querySelectorAll('.bt').forEach(b=>b.onclick=()=>{document.querySelectorAll('.bt').forEach(x=>x.classList.remove('on'));b.classList.add('on');layer=b.dataset.l;grow=0;legend();});
document.getElementById('pl').onclick=function(){if(timer){clearInterval(timer);timer=null;this.textContent='▶';return;}this.textContent='⏸';
 timer=setInterval(()=>{k=(k+1)%D.times.length;sl.value=k;aiText();},800);};
window.addEventListener('resize',size);size();legend();aiText();requestAnimationFrame(draw);
setTimeout(()=>document.getElementById('hint').style.opacity=0,6000);
</script></body></html>"""


def skyline3d(twin: Dict, outline: List, places: List, lang: str, height: int = 680) -> str:
    ar = lang == "ar"
    names = {"t": "الحرارة" if ar else "Temperature", "w": "سرعة الرياح" if ar else "Wind speed",
             "z": "أعلى خطر (عواصف/أمطار/ضباب/غبار)" if ar else "Highest hazard (storm/rain/fog/dust)",
             "h": "الرطوبة النسبية" if ar else "Relative humidity"}
    return _fill(SKYLINE3D, {
        "__FONT__": _FONT, "__H__": str(height), "__DIR__": "rtl" if ar else "ltr",
        "__LT__": names["t"], "__LW__": "الرياح" if ar else "Wind", "__LZ__": "المخاطر" if ar else "Hazards",
        "__LH__": "الرطوبة" if ar else "Humidity",
        "__HINT__": "اسحب لتدوير المجسّم · مرّر المؤشر على أي عمود" if ar else "Drag to rotate · hover any column",
        "__DATA__": json.dumps(twin, ensure_ascii=False), "__OUT__": json.dumps(outline),
        "__AR__": "true" if ar else "false", "__PLACES__": json.dumps(places, ensure_ascii=False),
        "__NAMES__": json.dumps(names, ensure_ascii=False),
    })


TERRAIN3D = r"""<!doctype html><html><head><meta charset='utf-8'><style>
__FONT__
*{box-sizing:border-box;margin:0;padding:0}html,body{background:transparent;font-family:'Tajawal',system-ui,sans-serif;overflow:hidden;user-select:none}
.w{position:relative;height:__H__px;border-radius:28px;overflow:hidden;direction:__DIR__;
 background:radial-gradient(ellipse at 50% 18%,#123a63 0%,#071a33 45%,#020617 100%);border:1px solid rgba(148,163,184,.22);box-shadow:0 28px 70px rgba(2,6,23,.5)}
canvas{position:absolute;inset:0;width:100%;height:100%;touch-action:none}
#cv{cursor:grab}#cv.drag{cursor:grabbing}
.top{position:absolute;z-index:4;top:14px;left:14px;right:14px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.seg{display:flex;background:rgba(15,23,42,.72);border:1px solid rgba(148,163,184,.25);border-radius:16px;padding:4px;gap:4px;backdrop-filter:blur(10px)}
.seg button{font-family:inherit;font-weight:800;font-size:13.5px;color:#cbd5e1;background:transparent;border:none;border-radius:12px;padding:7px 13px;cursor:pointer;transition:.25s;display:flex;gap:6px;align-items:center}
.seg button:hover{color:#fff;background:rgba(148,163,184,.12)}
.seg button.on{color:#fff;background:linear-gradient(135deg,var(--a),var(--b));box-shadow:0 8px 22px rgba(0,0,0,.35)}
.cam{margin-inline-start:auto}
.cam button{font-size:15px;padding:7px 10px}
.title{position:absolute;z-index:3;top:68px;__S0__:18px;color:#e2e8f0;pointer-events:none}
.title .k{font-size:12px;letter-spacing:2px;color:#7dd3fc;font-weight:800}
.title .v{font-size:26px;font-weight:900;color:#fff;margin-top:2px;text-shadow:0 4px 18px rgba(0,0,0,.5)}
.title .s{font-size:13px;color:#94a3b8;margin-top:2px}
.time{position:absolute;z-index:4;bottom:14px;left:14px;right:14px;display:flex;align-items:center;gap:12px;background:rgba(15,23,42,.72);
 border:1px solid rgba(148,163,184,.25);border-radius:18px;padding:10px 14px;backdrop-filter:blur(10px);direction:ltr}
.play{width:38px;height:38px;flex:0 0 38px;border-radius:50%;border:none;cursor:pointer;color:#020617;font-weight:900;font-size:15px;background:linear-gradient(135deg,#67e8f9,#a78bfa)}
.track{position:relative;flex:1;height:44px}
.track svg{position:absolute;inset:0;width:100%;height:100%}
.track input{position:absolute;inset:0;width:100%;opacity:0;cursor:pointer}
.knob{position:absolute;top:0;bottom:0;width:2px;background:#fff;box-shadow:0 0 12px #67e8f9;pointer-events:none}
.knob span{position:absolute;bottom:100%;left:50%;transform:translateX(-50%);margin-bottom:2px;background:#fff;color:#0f172a;font-weight:900;font-size:12px;padding:2px 8px;border-radius:8px;white-space:nowrap}
.tl{color:#e2e8f0;font-weight:800;font-size:13px;min-width:92px;text-align:right}
.ai{position:absolute;z-index:3;top:136px;__S0__:14px;width:290px;background:rgba(2,6,23,.62);border:1px solid rgba(103,232,249,.3);border-radius:18px;
 padding:12px 14px;color:#e2e8f0;font-size:13.5px;line-height:1.75;backdrop-filter:blur(10px);direction:__DIR__}
.ai .h{font-weight:900;color:#67e8f9;font-size:13px;margin-bottom:4px}
.ai .row{display:flex;justify-content:space-between;gap:8px;border-top:1px dashed rgba(148,163,184,.2);padding-top:4px;margin-top:4px;cursor:pointer}
.ai .row:hover{color:#fff}.ai b{color:#fff}
.leg{position:absolute;z-index:3;top:136px;__S1__:14px;background:rgba(2,6,23,.62);border:1px solid rgba(148,163,184,.25);border-radius:16px;padding:10px 12px;
 color:#e2e8f0;font-size:12px;backdrop-filter:blur(10px)}
.leg .g{width:14px;height:150px;border-radius:9px;margin:6px auto}
.leg .r{display:flex;flex-direction:column;justify-content:space-between;height:150px;position:absolute;top:30px;__S1x__:36px;text-align:__AL__}
.tip{position:absolute;z-index:6;pointer-events:none;background:rgba(255,255,255,.97);color:#0f172a;border-radius:16px;padding:11px 13px;
 font-size:13px;line-height:1.6;box-shadow:0 18px 40px rgba(0,0,0,.45);display:none;width:250px;direction:__DIR__}
.tip .hd{display:flex;align-items:center;gap:8px;font-weight:900;font-size:14px}
.tip .big{font-size:30px;font-weight:900;line-height:1.1;margin:4px 0;direction:ltr;text-align:__AL__}
.tip .big small{font-size:13px;color:#64748b;font-weight:700}
.tip .ln{display:flex;justify-content:space-between;gap:8px;color:#334155}.tip .ln b{color:#0f172a}
.tip .bar{height:6px;border-radius:9px;background:#e2e8f0;overflow:hidden;margin-top:2px}.tip .bar i{display:block;height:100%;border-radius:9px}
.tip .sub{font-size:11.5px;color:#64748b;margin-top:4px}
.pin{position:absolute;z-index:5;bottom:80px;__S1__:14px;width:300px;background:rgba(255,255,255,.97);border-radius:18px;padding:12px 14px;color:#0f172a;
 box-shadow:0 18px 40px rgba(0,0,0,.45);display:none;direction:__DIR__}
.pin .x{position:absolute;top:8px;__S1__:10px;border:none;background:#f1f5f9;border-radius:50%;width:26px;height:26px;cursor:pointer;font-weight:900}
.pin svg{width:100%;height:80px;display:block;margin-top:6px}
.hint{position:absolute;z-index:3;left:50%;bottom:82px;transform:translateX(-50%);background:rgba(2,6,23,.6);color:#cbd5e1;font-size:12.5px;
 padding:5px 14px;border-radius:99px;transition:opacity 1.2s;pointer-events:none}
@media(max-width:820px){.ai,.leg{display:none}.title{top:112px}}
</style></head><body><div class='w' id='w'>
<canvas id='cv'></canvas>
<div class='top'>
 <div class='seg' id='layers'>
  <button data-l='t' style='--a:#f97316;--b:#dc2626'>🌡️ __LT__</button><button data-l='w' style='--a:#06b6d4;--b:#6366f1'>💨 __LW__</button>
  <button data-l='h' style='--a:#0ea5e9;--b:#1d4ed8'>💧 __LH__</button><button data-l='z' style='--a:#f59e0b;--b:#be123c'>⚠️ __LZ__</button></div>
 <div class='seg cam'><button id='orbit' title='orbit'>🎥</button><button id='top' title='top'>🗺️</button><button id='tilt' title='3D'>🏔️</button><button id='reset' title='reset'>⟲</button></div>
</div>
<div class='title'><div class='k'>__KICK__</div><div class='v' id='tv'></div><div class='s' id='ts'></div></div>
<div class='ai' id='ai'></div><div class='leg' id='leg'></div>
<div class='hint' id='hint'>__HINT__</div>
<div class='tip' id='tip'></div>
<div class='pin' id='pin'><button class='x' id='px'>×</button><div id='pc'></div></div>
<div class='time'><button class='play' id='pl'>▶</button><div class='track' id='trk'><svg id='spark' preserveAspectRatio='none'></svg>
 <input type='range' id='sl' min='0' max='100' step='0.1' value='0'><div class='knob' id='knob'><span id='kl'></span></div></div><div class='tl' id='tl'></div></div>
</div>
<script>
const D=__DATA__,OUT=__OUT__,AR=__AR__,PL=__PLACES__;
const TX=__TX__;
const cv=document.getElementById('cv'),c=cv.getContext('2d'),wrap=document.getElementById('w');
let W=0,H=0,DPR=Math.min(2,window.devicePixelRatio||1);
const NT=D.times.length;
// ---------------- camera ----------------
const CAM0={yaw:-0.42,pitch:0.62,zoom:1,panX:0,panY:0};let cam={...CAM0},target={...CAM0},orbit=true,inside=false;
// ---------------- geography / grid ----------------
const LON0=51.45,LON1=56.45,LAT0=22.55,LAT1=26.15,NX=84,NY=62,CL=Math.cos(24.3*Math.PI/180);
const cellLon=i=>LON0+(LON1-LON0)*i/(NX-1),cellLat=j=>LAT0+(LAT1-LAT0)*j/(NY-1);
function inPoly(x,y,P){let ins=false;for(let i=0,j=P.length-1;i<P.length;j=i++){const xi=P[i][0],yi=P[i][1],xj=P[j][0],yj=P[j][1];
 if(((yi>y)!==(yj>y))&&(x<(xj-xi)*(y-yi)/(yj-yi)+xi))ins=!ins;}return ins;}
const LAND=new Uint8Array(NX*NY);for(let j=0;j<NY;j++)for(let i=0;i<NX;i++)LAND[j*NX+i]=inPoly(cellLon(i),cellLat(j),OUT)?1:0;
// IDW weights precomputed (8 nearest stations per cell)
const ST=D.stations;const NB=[];
for(let j=0;j<NY;j++)for(let i=0;i<NX;i++){const lo=cellLon(i),la=cellLat(j);const ds=ST.map((s,k)=>[k,Math.hypot((s.lon-lo)*CL,s.lat-la)]).sort((a,b)=>a[1]-b[1]).slice(0,8);
 NB.push(ds.map(d=>[d[0],1/Math.pow(Math.max(d[1],0.03),2)]));}
// ---------------- layers ----------------
const LAY={
 t:{get:(s,k)=>s.t[k],stops:[[8,[59,130,246]],[16,[34,211,238]],[22,[74,222,128]],[28,[250,204,21]],[34,[249,115,22]],[42,[220,38,38]],[48,[127,29,29]]],unit:'°'},
 w:{get:(s,k)=>s.w[k],stops:[[0,[30,58,138]],[8,[14,165,233]],[16,[45,212,191]],[24,[163,230,53]],[34,[250,204,21]],[45,[249,115,22]],[60,[220,38,38]]],unit:TX.kmh},
 h:{get:(s,k)=>s.h[k],stops:[[5,[180,83,9]],[25,[234,179,8]],[45,[132,204,22]],[65,[14,165,233]],[85,[37,99,235]],[100,[30,27,75]]],unit:'%'},
 z:{get:(s,k)=>s.z[k],stops:[[0,[22,101,52]],[20,[74,222,128]],[40,[250,204,21]],[60,[249,115,22]],[80,[220,38,38]],[100,[136,19,55]]],unit:'%'}};
let layer='t';const FIELD={};const RANGE={};
function buildField(L){if(FIELD[L])return;const arr=[];let mn=1e9,mx=-1e9;
 for(let k=0;k<NT;k++){const f=new Float32Array(NX*NY);for(let q=0;q<NX*NY;q++){let sw=0,sv=0;for(const [si,wt] of NB[q]){const v=LAY[L].get(ST[si],k);if(v==null)continue;sw+=wt;sv+=wt*v;}
  const v=sw?sv/sw:0;f[q]=v;if(LAND[q]){mn=Math.min(mn,v);mx=Math.max(mx,v);}}arr.push(f);}
 FIELD[L]=arr;if(L==='z'){mn=0;mx=Math.max(mx,60);}if(mx-mn<4){mx+=2;mn-=2;}RANGE[L]=[mn,mx];}
// wind vector field (u: east, v: north) — direction is "from"
let UV=null;function buildUV(){if(UV)return;UV=[];for(let k=0;k<NT;k++){const u=new Float32Array(NX*NY),v=new Float32Array(NX*NY);
 for(let q=0;q<NX*NY;q++){let sw=0,su=0,sv=0;for(const [si,wt] of NB[q]){const s=ST[si];if(s.w[k]==null||s.d[k]==null)continue;const r=(s.d[k]+180)*Math.PI/180;
  su+=wt*s.w[k]*Math.sin(r);sv+=wt*s.w[k]*Math.cos(r);sw+=wt;}u[q]=sw?su/sw:0;v[q]=sw?sv/sw:0;}UV.push([u,v]);}}
// ---------------- time ----------------
let T=0,playing=false;const kA=()=>Math.min(NT-1,Math.floor(T)),kB=()=>Math.min(NT-1,Math.floor(T)+1),fr=()=>T-Math.floor(T);
function fieldAt(q){const F=FIELD[layer];return F[kA()][q]*(1-fr())+F[kB()][q]*fr();}
function stVal(s,L){const a=LAY[L].get(s,kA()),b=LAY[L].get(s,kB());if(a==null)return b;if(b==null)return a;return a*(1-fr())+b*fr();}
// ---------------- colour ----------------
function rampL(v){const st=LAY[layer].stops;if(layer!=='z'){const [mn,mx]=RANGE[layer];const a=st[0][0],b=st[st.length-1][0];v=a+(v-mn)/(mx-mn||1)*(b-a);}return ramp(st,v);}
function ramp(st,v){for(let i=1;i<st.length;i++){if(v<=st[i][0]){const a=st[i-1],b=st[i],t=Math.max(0,(v-a[0])/(b[0]-a[0]||1));return a[1].map((x,j)=>x+(b[1][j]-x)*t);}}return st[st.length-1][1];}
// ---------------- projection ----------------
let S=1,CX=0,CY=0;
function proj(lon,lat,z){const x=(lon-54.0)*CL,y=lat-24.3;const cs=Math.cos(cam.yaw),sn=Math.sin(cam.yaw);const xr=x*cs-y*sn,yr=x*sn+y*cs;
 const sp=Math.sin(cam.pitch),cp=Math.cos(cam.pitch);return {x:CX+xr*S*cam.zoom+cam.panX,y:CY-yr*S*cam.zoom*sp-z*cp*cam.zoom+cam.panY,d:yr};}
function size(){W=wrap.clientWidth;H=wrap.clientHeight;cv.width=W*DPR;cv.height=H*DPR;c.setTransform(DPR,0,0,DPR,0,0);S=Math.min(W/5.6,H/3.2);CX=W*.5;CY=H*.56;dirty=true;}
const HMAX=()=>H*.17;
function hOf(v){const [mn,mx]=RANGE[layer];return Math.max(0,(v-mn)/(mx-mn))*HMAX();}
// ---------------- render ----------------
let dirty=true,hoverQ=-1,hoverSt=-1,pinned=-1,P2=new Array(NX*NY);
const particles=[];for(let i=0;i<650;i++)particles.push({lon:LON0+Math.random()*(LON1-LON0),lat:LAT0+Math.random()*(LAT1-LAT0),age:Math.random()*80});
function draw(now){
 if(orbit&&!inside&&!dragging){target.yaw+=.0012;}
 for(const k in cam)cam[k]+=(target[k]-cam[k])*.12;
 c.clearRect(0,0,W,H);
 // floor glow + sea grid
 const fl=c.createRadialGradient(CX,CY,30,CX,CY,W*.7);fl.addColorStop(0,'rgba(14,165,233,.16)');fl.addColorStop(1,'rgba(14,165,233,0)');c.fillStyle=fl;c.fillRect(0,0,W,H);
 c.strokeStyle='rgba(56,189,248,.08)';c.lineWidth=1;
 for(let lo=50.5;lo<=57.5;lo+=.5){c.beginPath();for(let la=21.8;la<=27;la+=.26){const p=proj(lo,la,0);la===21.8?c.moveTo(p.x,p.y):c.lineTo(p.x,p.y);}c.stroke();}
 for(let la=21.8;la<=27;la+=.5){c.beginPath();for(let lo=50.5;lo<=57.5;lo+=.26){const p=proj(lo,la,0);lo===50.5?c.moveTo(p.x,p.y):c.lineTo(p.x,p.y);}c.stroke();}
 // coastline outline at ground
 c.shadowColor='rgba(56,189,248,.9)';c.shadowBlur=14;c.strokeStyle='rgba(125,211,252,.6)';c.lineWidth=1.4;c.beginPath();
 OUT.forEach((p,i)=>{const q=proj(p[0],p[1],-8*cam.zoom);i?c.lineTo(q.x,q.y):c.moveTo(q.x,q.y);});c.closePath();c.stroke();c.shadowBlur=0;
 // project every grid vertex
 const st=LAY[layer].stops;const vals=new Float32Array(NX*NY);
 for(let j=0;j<NY;j++)for(let i=0;i<NX;i++){const q=j*NX+i;const v=fieldAt(q);vals[q]=v;P2[q]=proj(cellLon(i),cellLat(j),LAND[q]?hOf(v):0);}
 // light direction (screen space, from upper-left) via height gradient
 const quads=[];
 const tris=[];
 for(let j=0;j<NY-1;j++)for(let i=0;i<NX-1;i++){const q=j*NX+i;const cs=[q,q+1,q+NX+1,q+NX];const n=cs.filter(x=>LAND[x]).length;
  if(n===4)quads.push([q,(P2[q].d+P2[q+1].d+P2[q+NX].d+P2[q+NX+1].d)]);
  else if(n===3){const tri=cs.filter(x=>LAND[x]);tris.push([tri,(P2[tri[0]].d+P2[tri[1]].d+P2[tri[2]].d)*4/3]);}}
 const drawn=new Uint8Array(NX*NY);quads.forEach(([q])=>drawn[q]=1);
 const all=quads.map(x=>[0,x[0],x[1]]).concat(tris.map(x=>[1,x[0],x[1]]));all.sort((a,b)=>b[2]-a[2]);
 const base=q=>{const i=q%NX,j=(q/NX)|0;return proj(cellLon(i),cellLat(j),-8*cam.zoom);};
 for(const [kind,qq] of all){
  if(kind===1){const tri=qq;const v=(vals[tri[0]]+vals[tri[1]]+vals[tri[2]])/3;const col=rampL(v);
   for(let e2=0;e2<3;e2++){const u=tri[e2],w2=tri[(e2+1)%3];const pu=P2[u],pw=P2[w2],bu=base(u),bw=base(w2);c.fillStyle=`rgb(${col.map(x=>x*.42|0).join(',')})`;
    c.beginPath();c.moveTo(pu.x,pu.y);c.lineTo(pw.x,pw.y);c.lineTo(bw.x,bw.y);c.lineTo(bu.x,bu.y);c.closePath();c.fill();}
   c.fillStyle=`rgb(${col[0]|0},${col[1]|0},${col[2]|0})`;c.beginPath();tri.forEach((x,n)=>n?c.lineTo(P2[x].x,P2[x].y):c.moveTo(P2[x].x,P2[x].y));c.closePath();c.fill();
   c.strokeStyle=c.fillStyle;c.lineWidth=.7;c.stroke();continue;}
  const q=qq;const a=P2[q],b=P2[q+1],d2=P2[q+NX+1],e=P2[q+NX];
  const v=(vals[q]+vals[q+1]+vals[q+NX]+vals[q+NX+1])/4;let col=rampL(v);
  // solid skirt walls on outer edges (south/east/west/north neighbours missing)
  const walls=[];if(!(q>=NX&&drawn[q-NX]))walls.push([q,q+1]);if(!drawn[q+NX])walls.push([q+NX+1,q+NX]);if(!(q%NX>0&&drawn[q-1]))walls.push([q+NX,q]);if(!drawn[q+1])walls.push([q+1,q+NX+1]);
  for(const [u,w2] of walls){const pu=P2[u],pw=P2[w2],bu=base(u),bw=base(w2);c.fillStyle=`rgb(${col.map(x=>x*.42|0).join(',')})`;
   c.beginPath();c.moveTo(pu.x,pu.y);c.lineTo(pw.x,pw.y);c.lineTo(bw.x,bw.y);c.lineTo(bu.x,bu.y);c.closePath();c.fill();}
  const gx=(vals[q+1]-vals[q])+(vals[q+NX+1]-vals[q+NX]),gy=(vals[q+NX]-vals[q])+(vals[q+NX+1]-vals[q+1]);const [mn,mx]=RANGE[layer];
  const k=HMAX()/(mx-mn)/14;const lam=Math.max(.6,Math.min(1.3,1+(-gx*Math.cos(cam.yaw)+gy*Math.sin(cam.yaw))*k*.7));
  const isHover=hoverQ===q;col=col.map(x=>Math.min(255,x*lam+(isHover?50:0)));
  c.fillStyle=`rgb(${col[0]|0},${col[1]|0},${col[2]|0})`;c.beginPath();c.moveTo(a.x,a.y);c.lineTo(b.x,b.y);c.lineTo(d2.x,d2.y);c.lineTo(e.x,e.y);c.closePath();c.fill();
  c.strokeStyle=`rgb(${col[0]|0},${col[1]|0},${col[2]|0})`;c.lineWidth=.7;c.stroke();}
 // contour isolines (marching squares, 6 levels)
 const [mn,mx]=RANGE[layer];c.lineWidth=1;c.strokeStyle='rgba(255,255,255,.22)';
 for(let l=1;l<=6;l++){const lv=mn+(mx-mn)*l/7;c.beginPath();
  for(let j=0;j<NY-1;j++)for(let i=0;i<NX-1;i++){const q=j*NX+i;if(!(LAND[q]&&LAND[q+1]&&LAND[q+NX]&&LAND[q+NX+1]))continue;
   const corners=[[q,P2[q]],[q+1,P2[q+1]],[q+NX+1,P2[q+NX+1]],[q+NX,P2[q+NX]]];const pts=[];
   for(let e=0;e<4;e++){const [qa,pa]=corners[e],[qb,pb]=corners[(e+1)%4];const va=vals[qa],vb=vals[qb];
    if((va-lv)*(vb-lv)<0){const t=(lv-va)/(vb-va);pts.push([pa.x+(pb.x-pa.x)*t,pa.y+(pb.y-pa.y)*t]);}}
   if(pts.length>=2){c.moveTo(pts[0][0],pts[0][1]);c.lineTo(pts[1][0],pts[1][1]);}}c.stroke();}
 // wind particles flowing over the surface
 if(layer==='w'){buildUV();const [U0,V0]=UV[kA()],[U1,V1]=UV[kB()];c.lineCap='round';
  for(const p of particles){const i=Math.round((p.lon-LON0)/(LON1-LON0)*(NX-1)),j=Math.round((p.lat-LAT0)/(LAT1-LAT0)*(NY-1));
   if(i<0||j<0||i>=NX||j>=NY||p.age>90){p.lon=LON0+Math.random()*(LON1-LON0);p.lat=LAT0+Math.random()*(LAT1-LAT0);p.age=0;continue;}
   const q=j*NX+i;const u=U0[q]*(1-fr())+U1[q]*fr(),v=V0[q]*(1-fr())+V1[q]*fr();const spd=Math.hypot(u,v);
   const a=proj(p.lon,p.lat,LAND[q]?hOf(vals[q])+2:2);p.lon+=u*.00055;p.lat+=v*.00055;p.age++;
   const b=proj(p.lon,p.lat,LAND[q]?hOf(vals[q])+2:2);const al=Math.min(1,p.age/10)*Math.min(1,(90-p.age)/15);
   c.strokeStyle=`rgba(255,255,255,${.75*al})`;c.lineWidth=1+spd/25;c.beginPath();c.moveTo(a.x,a.y);c.lineTo(a.x+(b.x-a.x)*6,a.y+(b.y-a.y)*6);c.stroke();}}
 // stations as needles + glowing heads
 const pins=ST.map((s,i)=>{const v=stVal(s,layer);const qi=Math.round((s.lon-LON0)/(LON1-LON0)*(NX-1)),qj=Math.round((s.lat-LAT0)/(LAT1-LAT0)*(NY-1));
  const q=Math.max(0,Math.min(NX*NY-1,qj*NX+qi));const base=LAND[q]?hOf(vals[q]):0;return {i,s,v,p0:proj(s.lon,s.lat,base),p1:proj(s.lon,s.lat,base+14*cam.zoom)};}).sort((a,b)=>b.p0.d-a.p0.d);
 window._pins=pins;
 pins.forEach(o=>{const hot=o.i===hoverSt||o.i===pinned;const col=rampL(o.v??0);
  c.strokeStyle=hot?'#fff':'rgba(226,232,240,.55)';c.lineWidth=hot?2:1;c.beginPath();c.moveTo(o.p0.x,o.p0.y);c.lineTo(o.p1.x,o.p1.y);c.stroke();
  c.fillStyle=`rgb(${col.map(x=>x|0).join(',')})`;c.strokeStyle='#fff';c.lineWidth=hot?2.5:1.2;c.beginPath();c.arc(o.p1.x,o.p1.y,hot?6.5:3.6,0,6.29);c.fill();c.stroke();
  if(layer==='z'&&(o.v||0)>=50){const r=6+((now/28)%24);c.strokeStyle=`rgba(${ramp(st,o.v).map(x=>x|0).join(',')},${1-r/30})`;c.lineWidth=2;c.beginPath();
   c.ellipse(o.p0.x,o.p0.y,r,r*Math.sin(cam.pitch),0,0,6.29);c.stroke();}});
 // city labels
 c.textAlign='center';c.font='800 13.5px Tajawal, system-ui';
 PL.forEach(q=>{const p=proj(q[2],q[1],30*cam.zoom);c.lineWidth=4;c.strokeStyle='rgba(2,6,23,.85)';c.strokeText(q[0],p.x,p.y);c.fillStyle='#f1f5f9';c.fillText(q[0],p.x,p.y);});
 if(playing){T+=.012;if(T>=NT-1)T=0;syncTime();}
 requestAnimationFrame(draw);}
// ---------------- UI: titles, legend, AI, tooltips ----------------
const fmt=(v,L)=>v==null?'—':(L==='t'?v.toFixed(1):Math.round(v))+(L==='w'?' '+TX.kmh:LAY[L].unit);
function dewpoint(t,h){if(t==null||h==null)return null;const a=17.27,b=237.7,g=a*t/(b+t)+Math.log(Math.max(h,1)/100);return b*g/(a-g);}
function bft(w){const B=[[1,0],[6,1],[12,2],[20,3],[29,4],[39,5],[50,6],[62,7],[75,8]];for(const [lim,n] of B)if(w<lim)return n;return 9;}
function dirName(d){return TX.dirs[Math.round(((d%360)+360)%360/45)%8];}
function rankOf(i,L){const arr=ST.map((s,k)=>[k,stVal(s,L)??-1e9]).sort((a,b)=>b[1]-a[1]);return arr.findIndex(a=>a[0]===i)+1;}
function series(s,L){return s[L==='z'?'z':L].map(v=>v??null);}
function tipHTML(i){const s=ST[i],L=layer,k=kA();const v=stVal(s,L);const col=rampL(v??0).map(x=>x|0).join(',');const ser=series(s,L).filter(x=>x!=null);
 const mn=Math.min(...ser),mx=Math.max(...ser);const k3=Math.min(NT-1,k+3);const tr=(LAY[L].get(s,k3)??v)-(v??0);const arrow=Math.abs(tr)<.5?'→':tr>0?'↗':'↘';
 let h=`<div class='hd'><span style='width:12px;height:12px;border-radius:4px;background:rgb(${col})'></span>${s.n}</div>`;
 if(L==='t'){h+=`<div class='big'>${fmt(v,'t')} <small>${TX.feels} ${s.f[k]!=null?Math.round(s.f[k])+'°':'—'}</small></div>
  <div class='ln'><span>${TX.range24}</span><b dir='ltr'>${mn.toFixed(0)}° – ${mx.toFixed(0)}°</b></div>
  <div class='ln'><span>${TX.next3}</span><b dir='ltr'>${arrow} ${tr>0?'+':''}${tr.toFixed(1)}°</b></div>
  <div class='ln'><span>${TX.rank}</span><b>${rankOf(i,'t')} / ${ST.length}</b></div>`;}
 else if(L==='w'){const d=s.d[k]??0,g=s.g[k];h+=`<div class='big'>${fmt(v,'w')}</div>
  <div class='ln'><span>${TX.dir}</span><b><span style='display:inline-block;transform:rotate(${(d+180)%360}deg)'>⬆</span> ${dirName(d)}</b></div>
  <div class='ln'><span>${TX.gust}</span><b dir='ltr'>${g!=null?Math.round(g)+' '+TX.kmh:'—'}</b></div>
  <div class='ln'><span>${TX.bft}</span><b>${bft(v||0)} · ${TX.bftn[bft(v||0)]}</b></div>
  <div class='ln'><span>${TX.peak24}</span><b dir='ltr'>${Math.round(mx)} ${TX.kmh}</b></div>`;}
 else if(L==='h'){const dp=dewpoint(s.t[k],v);const comfort=dp==null?'—':dp<10?TX.dry:dp<16?TX.comfy:dp<21?TX.humid:TX.muggy;
  h+=`<div class='big'>${fmt(v,'h')}</div><div class='bar'><i style='width:${v||0}%;background:rgb(${col})'></i></div>
  <div class='ln'><span>${TX.dew}</span><b dir='ltr'>${dp==null?'—':dp.toFixed(1)+'°'}</b></div>
  <div class='ln'><span>${TX.feel}</span><b>${comfort}</b></div>
  <div class='ln'><span>${TX.fog}</span><b dir='ltr'>${s.fo[k]!=null?Math.round(s.fo[k])+'%':'—'}</b></div>`;}
 else{const parts=[[TX.storm,s.s[k],'#7c3aed'],[TX.rain,s.r[k],'#0284c7'],[TX.fog,s.fo[k],'#64748b'],[TX.dust,s.du[k],'#d97706']];
  h+=`<div class='big'>${fmt(v,'z')} <small>${TX.composite}</small></div>`+parts.map(p=>`<div class='ln'><span>${p[0]}</span><b dir='ltr'>${p[1]!=null?Math.round(p[1])+'%':'—'}</b></div>
   <div class='bar'><i style='width:${p[1]||0}%;background:${p[2]}'></i></div>`).join('');}
 h+=`<div class='sub'>${TX.clickpin}</div>`;return h;}
function placeTip(el,mx,my){el.style.display='block';const tw=el.offsetWidth,th=el.offsetHeight,pad=10;let x=mx+18,y=my+18;
 if(x+tw>W-pad)x=mx-tw-18;if(x<pad)x=pad;if(y+th>H-pad)y=my-th-18;if(y<pad)y=pad;el.style.left=x+'px';el.style.top=y+'px';}
function pinPanel(){const el=document.getElementById('pin');if(pinned<0){el.style.display='none';return;}const s=ST[pinned],L=layer;const ser=series(s,L);
 const vv=ser.filter(x=>x!=null);const mn=Math.min(...vv),mx=Math.max(...vv)+.001;const pts=ser.map((v,i)=>v==null?null:[i/(NT-1)*280,70-(v-mn)/(mx-mn)*60]).filter(Boolean);
 const col=rampL((mn+mx)/2).map(x=>x|0).join(',');const kx=T/(NT-1)*280;
 document.getElementById('pc').innerHTML=`<div style='font-weight:900'>📌 ${s.n}</div><div style='font-size:12px;color:#64748b'>${TX.lname[L]} · ${TX.next24}</div>
 <svg viewBox='0 0 280 80'><defs><linearGradient id='pg' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='rgb(${col})' stop-opacity='.45'/><stop offset='1' stop-color='rgb(${col})' stop-opacity='0'/></linearGradient></defs>
 <polygon points='0,80 ${pts.map(p=>p.join(',')).join(' ')} 280,80' fill='url(#pg)'/><polyline points='${pts.map(p=>p.join(',')).join(' ')}' fill='none' stroke='rgb(${col})' stroke-width='2.5'/>
 <line x1='${kx}' x2='${kx}' y1='0' y2='80' stroke='#0f172a' stroke-dasharray='3 3'/></svg>
 <div style='display:flex;justify-content:space-between;font-size:12px;color:#334155;direction:ltr'><span>${D.times[0]}</span><b>${fmt(mn,L)} – ${fmt(mx,L)}</b><span>${D.times[NT-1]}</span></div>`;el.style.display='block';}
function aiPanel(){const L=layer;const vals=ST.map((s,i)=>[i,stVal(s,L)]).filter(x=>x[1]!=null).sort((a,b)=>b[1]-a[1]);const top=vals.slice(0,3),low=vals.slice(-2).reverse();
 const avg=vals.reduce((a,b)=>a+b[1],0)/Math.max(1,vals.length);
 let txt=`<div class='h'>🧠 ${TX.aihead}</div>`;
 txt+=`<div>${TX.avg}: <b>${fmt(avg,L)}</b></div>`;
 txt+=top.map((x,n)=>`<div class='row' data-i='${x[0]}'><span>${n===0?'🥇':n===1?'🥈':'🥉'} ${ST[x[0]].n}</span><b dir='ltr'>${fmt(x[1],L)}</b></div>`).join('');
 txt+=low.map(x=>`<div class='row' data-i='${x[0]}'><span>🔻 ${ST[x[0]].n}</span><b dir='ltr'>${fmt(x[1],L)}</b></div>`).join('');
 const el=document.getElementById('ai');el.innerHTML=txt;el.querySelectorAll('.row').forEach(r=>r.onclick=()=>{pinned=+r.dataset.i;focusOn(pinned);pinPanel();});
 const [mn,mx]=RANGE[L];const st=LAY[L].stops;
 document.getElementById('leg').innerHTML=`<b>${TX.lname[L]}</b><div class='g' style='background:linear-gradient(0deg,${st.map(x=>`rgb(${x[1].join(',')})`).join(',')})'></div>
  <div class='r'><span>${L!=='z'?(L==='t'?mx.toFixed(0):Math.round(mx)):st[st.length-1][0]}${LAY[L].unit}</span><span>${L!=='z'?(L==='t'?mn.toFixed(0):Math.round(mn)):st[0][0]}${LAY[L].unit}</span></div>`;
 document.getElementById('tv').textContent=TX.lname[L];
 document.getElementById('ts').textContent=TX.lsub[L];}
function focusOn(i){const s=ST[i];const x=(s.lon-54)*CL,y=s.lat-24.3;target.zoom=1.6;const cs=Math.cos(target.yaw),sn=Math.sin(target.yaw);
 const xr=x*cs-y*sn,yr=x*sn+y*cs;target.panX=-xr*S*target.zoom;target.panY=yr*S*target.zoom*Math.sin(target.pitch);orbit=false;}
// sparkline of national mean for the active layer on the time track
function trackSpark(){const L=layer;const means=[];for(let k=0;k<NT;k++){let a=0,n=0;ST.forEach(s=>{const v=LAY[L].get(s,k);if(v!=null){a+=v;n++;}});means.push(n?a/n:0);}
 const mn=Math.min(...means),mx=Math.max(...means)+.001;const sv=document.getElementById('spark');sv.setAttribute('viewBox','0 0 1000 44');
 const pts=means.map((v,k)=>[k/(NT-1)*1000,40-(v-mn)/(mx-mn)*30]);const col=rampL((mn+mx)/2).map(x=>x|0).join(',');
 let ticks='';D.times.forEach((t,k)=>{if(k%3===0)ticks+=`<text x='${k/(NT-1)*1000}' y='12' fill='#94a3b8' font-size='11' text-anchor='middle'>${t.slice(0,2)}</text>`;});
 sv.innerHTML=`<polygon points='0,44 ${pts.map(p=>p.join(',')).join(' ')} 1000,44' fill='rgba(${col},.25)'/><polyline points='${pts.map(p=>p.join(',')).join(' ')}' fill='none' stroke='rgb(${col})' stroke-width='2.5' vector-effect='non-scaling-stroke'/>${ticks}`;}
function syncTime(){const sl=document.getElementById('sl');sl.value=T/(NT-1)*100;const kn=document.getElementById('knob');kn.style.left=(T/(NT-1)*100)+'%';
 const k=Math.round(T);const day=[TX.today,TX.tom,TX.day3][D.days[k]]||'';document.getElementById('kl').textContent=D.times[k];document.getElementById('tl').textContent=`${day} ${D.times[k]}`;
 if(Math.abs(T-(syncTime.last||-1))>.4){syncTime.last=T;aiPanel();if(pinned>=0)pinPanel();}}
// ---------------- interaction ----------------
let dragging=false,ds=null,pinch=null;
cv.addEventListener('pointerdown',e=>{dragging=true;cv.classList.add('drag');ds={x:e.clientX,y:e.clientY,yaw:target.yaw,pitch:target.pitch,panX:target.panX,panY:target.panY,b:e.button,sh:e.shiftKey,moved:false};
 orbit=false;document.getElementById('hint').style.opacity=0;cv.setPointerCapture(e.pointerId);});
cv.addEventListener('pointerup',e=>{dragging=false;cv.classList.remove('drag');if(ds&&!ds.moved){if(hoverSt>=0){pinned=hoverSt;pinPanel();}}ds=null;});
cv.addEventListener('pointermove',e=>{const r=cv.getBoundingClientRect(),mx=e.clientX-r.left,my=e.clientY-r.top;
 if(dragging&&ds){const dx=e.clientX-ds.x,dy=e.clientY-ds.y;if(Math.hypot(dx,dy)>3)ds.moved=true;
  if(ds.b===2||ds.sh){target.panX=ds.panX+dx;target.panY=ds.panY+dy;}else{target.yaw=ds.yaw+dx/240;target.pitch=Math.max(.22,Math.min(1.45,ds.pitch+dy/300));}
  document.getElementById('tip').style.display='none';return;}
 // nearest pin first, then surface
 let best=-1,bd=16;(window._pins||[]).forEach(o=>{const d=Math.hypot(o.p1.x-mx,o.p1.y-my);if(d<bd){bd=d;best=o.i;}});
 hoverSt=best;hoverQ=-1;
 if(best<0){let bq=-1,bqd=14;for(let q=0;q<NX*NY;q++){if(!LAND[q]||!P2[q])continue;const d=Math.hypot(P2[q].x-mx,P2[q].y-my);if(d<bqd){bqd=d;bq=q;}}
  if(bq>=0){hoverQ=bq;const lo=cellLon(bq%NX),la=cellLat((bq/NX)|0);let ni=0,nd=1e9;ST.forEach((s,i)=>{const d=Math.hypot((s.lon-lo)*CL,s.lat-la);if(d<nd){nd=d;ni=i;}});
   const tip=document.getElementById('tip');tip.innerHTML=`<div class='hd'>📍 ${TX.interp}</div><div class='big'>${fmt(fieldAt(bq),layer)}</div><div class='sub'>${TX.nearest}: <b>${ST[ni].n}</b> (${Math.round(nd*111)} ${TX.km})</div>`;
   placeTip(tip,mx,my);return;}}
 const tip=document.getElementById('tip');if(best>=0){tip.innerHTML=tipHTML(best);placeTip(tip,mx,my);}else tip.style.display='none';});
cv.addEventListener('pointerenter',()=>inside=true);cv.addEventListener('pointerleave',()=>{inside=false;hoverSt=-1;hoverQ=-1;document.getElementById('tip').style.display='none';});
cv.addEventListener('contextmenu',e=>e.preventDefault());
cv.addEventListener('wheel',e=>{e.preventDefault();target.zoom=Math.max(.7,Math.min(3.2,target.zoom*(e.deltaY<0?1.12:1/1.12)));},{passive:false});
cv.addEventListener('dblclick',()=>{target={...CAM0};orbit=false;});
document.querySelectorAll('#layers button').forEach(b=>b.onclick=()=>{document.querySelectorAll('#layers button').forEach(x=>x.classList.remove('on'));b.classList.add('on');
 layer=b.dataset.l;buildField(layer);trackSpark();aiPanel();if(pinned>=0)pinPanel();});
document.getElementById('orbit').onclick=()=>{orbit=!orbit;};
document.getElementById('top').onclick=()=>{target.pitch=1.45;target.yaw=0;orbit=false;};
document.getElementById('tilt').onclick=()=>{target.pitch=.45;orbit=false;};
document.getElementById('reset').onclick=()=>{target={...CAM0};pinned=-1;pinPanel();};
document.getElementById('px').onclick=()=>{pinned=-1;pinPanel();};
document.getElementById('sl').oninput=e=>{T=e.target.value/100*(NT-1);playing=false;document.getElementById('pl').textContent='▶';syncTime();};
document.getElementById('pl').onclick=function(){playing=!playing;this.textContent=playing?'⏸':'▶';};
window.addEventListener('resize',size);
size();buildField('t');document.querySelector("#layers button[data-l='t']").classList.add('on');trackSpark();aiPanel();syncTime();requestAnimationFrame(draw);
setTimeout(()=>document.getElementById('hint').style.opacity=0,7000);
</script></body></html>
"""


def terrain3d(twin: Dict, outline: List, places: List, lang: str, height: int = 720) -> str:
    """Continuous, lit 3D weather surface of the UAE (IDW-interpolated), wind particles, contours,
    station needles, layer-specific tooltips, pinning with 24 h charts, camera orbit/tilt/zoom/pan."""
    ar = lang == "ar"
    tx = _tx3d(ar)
    return _fill(TERRAIN3D, {
        "__FONT__": _FONT, "__H__": str(height), "__DIR__": "rtl" if ar else "ltr", "__AL__": "right" if ar else "left",
        "__S0__": "right" if ar else "left", "__S1__": "left" if ar else "right", "__S1x__": "right" if ar else "left",
        "__LT__": "الحرارة" if ar else "Temperature", "__LW__": "الرياح" if ar else "Wind",
        "__LH__": "الرطوبة" if ar else "Humidity", "__LZ__": "المخاطر" if ar else "Hazards",
        "__KICK__": "التوأم الرقمي ثلاثي الأبعاد" if ar else "3D DIGITAL TWIN",
        "__HINT__": ("اسحب للتدوير والإمالة · العجلة للتقريب · Shift+سحب للتحريك · انقر محطة لتثبيتها" if ar
                     else "Drag to rotate & tilt · wheel to zoom · Shift+drag to pan · click a station to pin"),
        "__TX__": json.dumps(tx, ensure_ascii=False),
        "__DATA__": json.dumps(twin, ensure_ascii=False), "__OUT__": json.dumps(outline),
        "__AR__": "true" if ar else "false", "__PLACES__": json.dumps(places, ensure_ascii=False),
    })


def _tx3d(ar: bool) -> Dict:
    return {
        "kmh": "كم/س" if ar else "km/h", "feels": "الإحساس" if ar else "feels",
        "range24": "المدى خلال 24 ساعة" if ar else "24 h range", "next3": "بعد 3 ساعات" if ar else "next 3 h",
        "rank": "الترتيب وطنياً" if ar else "National rank", "dir": "الاتجاه" if ar else "Direction",
        "gust": "الهبات" if ar else "Gusts", "bft": "مقياس بوفورت" if ar else "Beaufort",
        "bftn": (["سكون", "هواء خفيف", "نسيم خفيف", "نسيم لطيف", "نسيم معتدل", "نسيم نشط", "رياح قوية", "رياح شديدة", "عاصفة", "عاصفة قوية"] if ar
                 else ["Calm", "Light air", "Light breeze", "Gentle breeze", "Moderate", "Fresh", "Strong", "Near gale", "Gale", "Strong gale"]),
        "peak24": "الذروة خلال 24 ساعة" if ar else "24 h peak", "dew": "نقطة الندى" if ar else "Dew point",
        "feel": "الإحساس بالرطوبة" if ar else "Comfort", "dry": "جاف" if ar else "Dry", "comfy": "مريح" if ar else "Comfortable",
        "humid": "رطب" if ar else "Humid", "muggy": "خانق" if ar else "Muggy", "fog": "ضباب" if ar else "Fog",
        "storm": "عواصف رعدية" if ar else "Thunderstorms", "rain": "أمطار" if ar else "Rain", "dust": "غبار" if ar else "Dust",
        "composite": "المؤشر المركب" if ar else "composite", "clickpin": "انقر لتثبيت المحطة وعرض منحناها" if ar else "Click to pin and chart this station",
        "interp": "قيمة مستنتجة بين المحطات" if ar else "Interpolated value", "nearest": "أقرب محطة" if ar else "Nearest station",
        "km": "كم" if ar else "km", "today": "اليوم" if ar else "Today", "tom": "غداً" if ar else "Tomorrow", "day3": "بعد غد" if ar else "Day 3",
        "next24": "الساعات الأربع والعشرون القادمة" if ar else "next 24 hours", "aihead": "قراءة الذكاء الاصطناعي" if ar else "AI read",
        "avg": "المتوسط الوطني" if ar else "National mean",
        "dirs": (["شمالية", "شمالية شرقية", "شرقية", "جنوبية شرقية", "جنوبية", "جنوبية غربية", "غربية", "شمالية غربية"] if ar
                 else ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]),
        "lname": {"t": "سطح الحرارة" if ar else "Temperature surface", "w": "حقل الرياح" if ar else "Wind field",
                  "h": "سطح الرطوبة" if ar else "Humidity surface", "z": "خريطة المخاطر" if ar else "Hazard map"},
        "lsub": {"t": "الارتفاع واللون بدرجة الحرارة" if ar else "Height and colour by temperature",
                 "w": "الجسيمات المتحركة تتبع اتجاه الرياح وسرعتها" if ar else "Particles follow wind direction and speed",
                 "h": "الارتفاع واللون بالرطوبة النسبية" if ar else "Height and colour by relative humidity",
                 "z": "أعلى خطر: عواصف وأمطار وضباب وغبار" if ar else "Highest of storm, rain, fog and dust"},
    }


TOPO3D = r"""<!doctype html><html><head><meta charset='utf-8'><style>
__FONT__
*{box-sizing:border-box;margin:0;padding:0}html,body{background:transparent;font-family:'Tajawal',system-ui,sans-serif;overflow:hidden;user-select:none}
.w{position:relative;height:min(__H__px,calc(100vh - 6px));border-radius:28px;overflow:hidden;direction:__DIR__;background:linear-gradient(180deg,#9cc3e4 0%,#cfe2f0 22%,#e9eef2 40%,#e9eef2 100%);
 border:1px solid rgba(148,163,184,.3);box-shadow:0 28px 70px rgba(2,6,23,.35)}
canvas{position:absolute;inset:0;width:100%;height:100%}
#fx,#lb,#ov{pointer-events:none}#ov{mix-blend-mode:multiply}
.top{position:absolute;z-index:4;top:14px;left:14px;right:14px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.seg{display:flex;background:rgba(15,23,42,.78);border:1px solid rgba(148,163,184,.25);border-radius:16px;padding:4px;gap:4px;backdrop-filter:blur(10px)}
.seg button{font-family:inherit;font-weight:800;font-size:13.5px;color:#cbd5e1;background:transparent;border:none;border-radius:12px;padding:7px 13px;cursor:pointer;transition:.25s}
.seg button:hover{color:#fff;background:rgba(148,163,184,.14)}
.seg button.on{color:#fff;background:linear-gradient(135deg,var(--a),var(--b));box-shadow:0 8px 22px rgba(0,0,0,.35)}
.op{display:flex;align-items:center;gap:8px;color:#e2e8f0;font-size:12.5px;font-weight:800;background:rgba(15,23,42,.78);border:1px solid rgba(148,163,184,.25);
 border-radius:16px;padding:8px 12px;backdrop-filter:blur(10px);margin-inline-start:auto}
.op input{width:110px;accent-color:#67e8f9}
.title{position:absolute;z-index:3;top:66px;__S0__:20px;pointer-events:none}
.title .k{font-size:12px;letter-spacing:2px;color:#0369a1;font-weight:900}
.title .v{font-size:26px;font-weight:900;color:#0f172a;margin-top:2px}
.title .s{font-size:13px;color:#334155;margin-top:2px}
.ai{position:absolute;z-index:3;top:66px;__S1__:14px;width:270px;background:rgba(15,23,42,.8);border:1px solid rgba(103,232,249,.3);border-radius:18px;
 padding:11px 13px;color:#e2e8f0;font-size:13px;line-height:1.7;backdrop-filter:blur(10px);direction:__DIR__}
.ai .h{font-weight:900;color:#67e8f9;font-size:13px;margin-bottom:2px}
.ai .row{display:flex;justify-content:space-between;gap:8px;border-top:1px dashed rgba(148,163,184,.2);padding-top:3px;margin-top:3px;cursor:pointer}
.ai .row:hover{color:#fff}.ai b{color:#fff}
.leg{position:absolute;z-index:3;bottom:84px;__S1__:14px;background:rgba(15,23,42,.8);border:1px solid rgba(148,163,184,.25);border-radius:14px;padding:8px 12px;
 color:#e2e8f0;font-size:12px;backdrop-filter:blur(10px);width:230px}
.leg .g{height:10px;border-radius:9px;margin:6px 0 3px}.leg .r{display:flex;justify-content:space-between;direction:ltr}
.leg .e{display:flex;gap:6px;align-items:center;margin-top:6px;font-size:11px;color:#94a3b8}.leg .e i{display:inline-block;width:60px;height:8px;border-radius:9px;
 background:linear-gradient(90deg,#cdb38a,#d9a35b,#8a6a50,#5b4a3f,#a89a8c)}
.tip{position:absolute;z-index:6;pointer-events:none;background:rgba(255,255,255,.97);color:#0f172a;border-radius:16px;padding:11px 13px;
 font-size:13px;line-height:1.6;box-shadow:0 18px 40px rgba(0,0,0,.35);display:none;width:250px;direction:__DIR__}
.tip .hd{display:flex;align-items:center;gap:8px;font-weight:900;font-size:14px}
.tip .big{font-size:30px;font-weight:900;line-height:1.1;margin:4px 0;direction:ltr;text-align:__AL__}
.tip .big small{font-size:13px;color:#64748b;font-weight:700}
.tip .ln{display:flex;justify-content:space-between;gap:8px;color:#334155}.tip .ln b{color:#0f172a}
.tip .bar{height:6px;border-radius:9px;background:#e2e8f0;overflow:hidden;margin-top:2px}.tip .bar i{display:block;height:100%;border-radius:9px}
.tip .sub{font-size:11.5px;color:#64748b;margin-top:4px}
.pin{position:absolute;z-index:5;bottom:84px;__S0__:14px;width:300px;background:rgba(255,255,255,.97);border-radius:18px;padding:12px 14px;color:#0f172a;
 box-shadow:0 18px 40px rgba(0,0,0,.35);display:none;direction:__DIR__}
.pin .x{position:absolute;top:8px;__S1__:10px;border:none;background:#f1f5f9;border-radius:50%;width:26px;height:26px;cursor:pointer;font-weight:900}
.pin svg{width:100%;height:80px;display:block;margin-top:6px}
.time{position:absolute;z-index:4;bottom:14px;left:14px;right:14px;display:flex;align-items:center;gap:12px;background:rgba(15,23,42,.8);
 border:1px solid rgba(148,163,184,.25);border-radius:18px;padding:10px 14px;backdrop-filter:blur(10px);direction:ltr}
.play{width:38px;height:38px;flex:0 0 38px;border-radius:50%;border:none;cursor:pointer;color:#020617;font-weight:900;font-size:15px;background:linear-gradient(135deg,#67e8f9,#a78bfa)}
.track{position:relative;flex:1;height:44px}.track svg{position:absolute;inset:0;width:100%;height:100%}
.track input{position:absolute;inset:0;width:100%;opacity:0;cursor:pointer}
.knob{position:absolute;top:0;bottom:0;width:2px;background:#fff;box-shadow:0 0 12px #67e8f9;pointer-events:none}
.knob span{position:absolute;bottom:100%;left:50%;transform:translateX(-50%);margin-bottom:2px;background:#fff;color:#0f172a;font-weight:900;font-size:12px;padding:2px 8px;border-radius:8px;white-space:nowrap}
.tl{color:#e2e8f0;font-weight:800;font-size:13px;min-width:92px;text-align:right}
.load{position:absolute;z-index:7;inset:0;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:10px;color:#0f172a;font-weight:800;
 background:rgba(233,238,242,.85);transition:opacity .8s}
.load i{width:44px;height:44px;border-radius:50%;border:4px solid #bae6fd;border-top-color:#0284c7;animation:sp 1s linear infinite}@keyframes sp{to{transform:rotate(360deg)}}
.credit{position:absolute;z-index:3;top:64px;left:50%;transform:translateX(-50%);font-size:10.5px;color:#475569;background:rgba(255,255,255,.7);padding:2px 10px;border-radius:99px;white-space:nowrap}
@media(max-width:820px){.ai,.leg,.title{display:none}} @media(max-width:600px){
 .top{top:8px;left:8px;right:8px;gap:6px}
 .seg{max-width:100%;overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch;border-radius:13px;padding:3px}
 .seg::-webkit-scrollbar{display:none}
 .seg button{font-size:11.5px;padding:6px 9px;white-space:nowrap;flex:0 0 auto}
 .op{display:none}
 .credit{top:46px;font-size:8.5px;white-space:normal;text-align:center;max-width:94%;line-height:1.3}
 .tl{min-width:0;font-size:11.5px}
 .pin{display:none}
}
</style></head><body><div class='w' id='w'>
<canvas id='base'></canvas><canvas id='ov'></canvas><canvas id='fx'></canvas><canvas id='lb'></canvas>
<div class='load' id='load'><i></i><span>__LOADING__</span></div>
<div class='top'>
 <div class='seg' id='layers'>
  <button data-l='t' style='--a:#f97316;--b:#dc2626'>🌡️ __LT__</button><button data-l='w' style='--a:#06b6d4;--b:#6366f1'>💨 __LW__</button>
  <button data-l='h' style='--a:#0ea5e9;--b:#1d4ed8'>💧 __LH__</button><button data-l='z' style='--a:#f59e0b;--b:#be123c'>⚠️ __LZ__</button>
  <button data-l='n' style='--a:#475569;--b:#1e293b'>⛰️ __LN__</button></div>
 <label class='op'>__OP__ <input type='range' id='opa' min='0' max='90' value='55'></label>
</div>
<div class='title' style='display:none'><div class='v' id='tv'></div><div class='s' id='ts'></div></div>
<div class='ai' id='ai'></div><div class='leg' id='leg'></div>
<div class='tip' id='tip'></div>
<div class='pin' id='pin'><button class='x' id='px'>×</button><div id='pc'></div></div>
<div class='credit' id='credit'>__CREDIT__</div>
<div class='time'><button class='play' id='pl'>▶</button><div class='track'><svg id='spark' preserveAspectRatio='none'></svg>
 <input type='range' id='sl' min='0' max='100' step='0.1' value='0'><div class='knob' id='knob'><span id='kl'></span></div></div><div class='tl' id='tl'></div></div>
</div>
<script>
const D=__DATA__,AR=__AR__,PLACES=__PLACES__,TX=__TX__,OUTLINE=__OUT__;
const wrap=document.getElementById('w'),cb=document.getElementById('base'),co=document.getElementById('ov'),cf=document.getElementById('fx'),cl=document.getElementById('lb');
const gb=cb.getContext('2d'),go=co.getContext('2d'),gf=cf.getContext('2d'),gl=cl.getContext('2d');let W=0,H=0,DPR=Math.min(2,window.devicePixelRatio||1);
const NT=D.times.length,ST=D.stations;
// ---------------- grid & fixed oblique camera ----------------
const LON0=51.3,LON1=56.6,LAT0=22.45,LAT1=26.35,NX=300,NY=224,CL=Math.cos(24.3*Math.PI/180);
const lonOf=i=>LON0+(LON1-LON0)*i/(NX-1),latOf=j=>LAT0+(LAT1-LAT0)*j/(NY-1);
const SINP=.6,COSP=.8,EXAG=.055;let S=1,CX=0,CY=0;
function P(lon,lat,e){return {x:CX+(lon-(LON0+LON1)/2)*CL*S,y:CY-(lat-(LAT0+LAT1)/2)*S*SINP-Math.max(0,e)*EXAG*COSP*(S/220)};}
function size(){W=wrap.clientWidth;H=wrap.clientHeight;[cb,co,cf,cl].forEach(c=>{c.width=W*DPR;c.height=H*DPR;c.getContext('2d').setTransform(DPR,0,0,DPR,0,0);});
 S=Math.min((W-30)/((LON1-LON0)*CL),(H-150)/((LAT1-LAT0)*SINP));CX=W/2;CY=H*.53;}
// ---------------- elevation: AWS Terrain Tiles (terrarium) ----------------
const ELEV=new Float32Array(NX*NY);let elevReal=false;
const Z=8,tx=lon=>(lon+180)/360*Math.pow(2,Z),ty=lat=>{const r=lat*Math.PI/180;return (1-Math.log(Math.tan(r)+1/Math.cos(r))/Math.PI)/2*Math.pow(2,Z);};
async function loadDEM(){const x0=Math.floor(tx(LON0)),x1=Math.floor(tx(LON1)),y0=Math.floor(ty(LAT1)),y1=Math.floor(ty(LAT0));
 const cw=(x1-x0+1)*256,ch=(y1-y0+1)*256;const c=document.createElement('canvas');c.width=cw;c.height=ch;const g=c.getContext('2d');
 const jobs=[];for(let x=x0;x<=x1;x++)for(let y=y0;y<=y1;y++)jobs.push(new Promise((res,rej)=>{const im=new Image();im.crossOrigin='anonymous';
  im.onload=()=>{g.drawImage(im,(x-x0)*256,(y-y0)*256);res();};im.onerror=rej;im.src=`https://s3.amazonaws.com/elevation-tiles-prod/terrarium/${Z}/${x}/${y}.png`;}));
 await Promise.all(jobs);const d=g.getImageData(0,0,cw,ch).data;
 for(let j=0;j<NY;j++)for(let i=0;i<NX;i++){const px=(tx(lonOf(i))-x0)*256,py=(ty(latOf(j))-y0)*256;const xi=Math.max(0,Math.min(cw-2,px|0)),yi=Math.max(0,Math.min(ch-2,py|0));
  const fx=px-xi,fy=py-yi;const e=(a,b)=>{const k=(b*cw+a)*4;return d[k]*256+d[k+1]+d[k+2]/256-32768;};
  ELEV[j*NX+i]=e(xi,yi)*(1-fx)*(1-fy)+e(xi+1,yi)*fx*(1-fy)+e(xi,yi+1)*(1-fx)*fy+e(xi+1,yi+1)*fx*fy;}
 elevReal=true;}
function inPoly(x,y,Pp){let ins=false;for(let i=0,j=Pp.length-1;i<Pp.length;j=i++){const xi=Pp[i][0],yi=Pp[i][1],xj=Pp[j][0],yj=Pp[j][1];
 if(((yi>y)!==(yj>y))&&(x<(xj-xi)*(y-yi)/(yj-yi)+xi))ins=!ins;}return ins;}
function fallbackDEM(){// approximate relief from the outline + known ranges (used only if the elevation tiles cannot load)
 const R=[[56.15,25.6,.35,.9,1400],[56.1,25.95,.18,.25,1900],[55.78,24.06,.05,.12,1200],[56.2,25.0,.25,.55,900]];
 for(let j=0;j<NY;j++)for(let i=0;i<NX;i++){const lo=lonOf(i),la=latOf(j);let e=inPoly(lo,la,OUTLINE)||lo>56.0&&la>24.6&&la<26.4?20+Math.max(0,(24.2-la))*60:-30;
  for(const r of R){const dx=(lo-r[0])/r[2],dy=(la-r[1])/r[3];e+=r[4]*Math.exp(-(dx*dx+dy*dy));}
  if(e>0&&la<23.6)e+=60*Math.abs(Math.sin(lo*40)*Math.cos(la*35));ELEV[j*NX+i]=e;}}
// ---------------- base terrain render (once) ----------------
function lerpc(a,b,t){return a.map((v,i)=>v+(b[i]-v)*t);}
function terrainColor(e,slope,shade,lo,la,noise){
 if(e<=0.5){const dpt=Math.min(1,-e/90);let c=lerpc([94,190,200],[22,78,128],dpt);c=lerpc(c,[12,52,92],Math.min(1,-e/1500));return c.map(v=>v*(.92+.08*shade));}
 let c;if(e<6)c=[226,218,198];else c=lerpc([224,196,140],[214,160,96],Math.min(1,Math.max(0,(noise+.2)*.9)));
 const rock=Math.min(1,Math.max(0,(e-180)/500))*Math.min(1,.35+slope*3);c=lerpc(c,[96,78,64],rock);
 if(e>1100)c=lerpc(c,[150,138,128],Math.min(1,(e-1100)/600));
 const k=.42+.78*shade;return c.map(v=>Math.min(255,v*k));}
let PS=null;let UAEM=null;function buildMask(){UAEM=new Uint8Array(NX*NY);for(let j=0;j<NY;j++)for(let i=0;i<NX;i++)UAEM[j*NX+i]=inPoly(lonOf(i),latOf(j),OUTLINE)?1:0;}
function renderBase(){if(!UAEM)buildMask();PS=new Array(NX*NY);for(let j=0;j<NY;j++)for(let i=0;i<NX;i++){const q=j*NX+i;PS[q]=P(lonOf(i),latOf(j),ELEV[q]);}
 gb.clearRect(0,0,W,H);
 // sky haze band behind the map
 const sk=gb.createLinearGradient(0,0,0,H*.4);sk.addColorStop(0,'#8fb9dd');sk.addColorStop(1,'rgba(233,238,242,0)');gb.fillStyle=sk;gb.fillRect(0,0,W,H*.4);
 const cell=(LON1-LON0)/(NX-1)*111000*CL,cellY=(LAT1-LAT0)/(NY-1)*111000;const L=[-.55,.55,.62];const ln=Math.hypot(...L);
 for(let j=NY-2;j>=0;j--){const haze=Math.max(0,(j/NY-.55))*.5;
  for(let i=0;i<NX-1;i++){const q=j*NX+i;const e=ELEV[q];
   const dzx=(ELEV[q+1]-ELEV[q])*4/cell,dzy=(ELEV[q+NX]-ELEV[q])*4/cellY;const n=[-dzx,-dzy,1],nl=Math.hypot(...n);
   const shade=Math.max(0,(n[0]*L[0]+n[1]*L[1]+n[2]*L[2])/(nl*ln));const slope=Math.hypot(dzx,dzy)/4;
   const noise=Math.sin(i*.9+j*.37)*.25+Math.sin(i*.21-j*.43)*.35+Math.sin((i+j)*.07)*.4;
   let c=terrainColor(e,slope,shade,lonOf(i),latOf(j),noise);if(e>0.5&&!UAEM[q])c=lerpc(c,[236,232,226],.45);c=lerpc(c,[200,220,236],haze);
   const a=PS[q],b=PS[q+1],cc=PS[q+NX+1],d=PS[q+NX];gb.fillStyle=`rgb(${c[0]|0},${c[1]|0},${c[2]|0})`;
   gb.beginPath();gb.moveTo(a.x,a.y);gb.lineTo(b.x,b.y);gb.lineTo(cc.x,cc.y);gb.lineTo(d.x,d.y);gb.closePath();gb.fill();gb.strokeStyle=gb.fillStyle;gb.lineWidth=.6;gb.stroke();}}
 // southern edge skirt for a solid 3D slab
 const sk2=gb.createLinearGradient(0,PS[0].y,0,PS[0].y+30);sk2.addColorStop(0,'#8a6a4c');sk2.addColorStop(1,'rgba(138,106,76,0)');
 gb.fillStyle=sk2;gb.beginPath();for(let i=0;i<NX;i++){const p=PS[i];i?gb.lineTo(p.x,p.y):gb.moveTo(p.x,p.y);}for(let i=NX-1;i>=0;i--){const p=PS[i];gb.lineTo(p.x,p.y+26);}gb.fill();
 // national border hint (dashed) and labels
 gb.setLineDash([5,5]);gb.strokeStyle='rgba(120,53,15,.45)';gb.lineWidth=1.2;gb.beginPath();
 OUTLINE.forEach((p,i)=>{const lo=p[0],la=p[1];const e=sampleE(lo,la);const s=P(lo,la,e);i?gb.lineTo(s.x,s.y):gb.moveTo(s.x,s.y);});gb.stroke();gb.setLineDash([]);
 drawLabels();}
function sampleE(lo,la){const i=Math.round((lo-LON0)/(LON1-LON0)*(NX-1)),j=Math.round((la-LAT0)/(LAT1-LAT0)*(NY-1));if(i<0||j<0||i>=NX||j>=NY)return 0;return ELEV[j*NX+i];}
// ---------------- labels with collision avoidance ----------------
let LBL=[];
function drawLabels(){const gb=gl;gl.clearRect(0,0,W,H);LBL=[];const boxes=[];const ui=[[0,0,W,60],[0,H-80,W,80]];
 const sorted=[...PLACES].sort((a,b)=>a[4]-b[4]);
 for(const p of sorted){const [name,la,lo,kind,prio]=p;const e=sampleE(lo,la);const a=P(lo,la,e);
  const fs=kind==='region'?15:kind==='sea'?16:kind==='peak'?12.5:prio<=2?15:13;
  gb.font=`${kind==='region'||kind==='sea'?'italic 800':'900'} ${fs}px Tajawal, system-ui`;const tw=gb.measureText(name).width+10,th=fs+8;
  const cands=kind==='region'||kind==='sea'?[[0,0]]:[[0,-22],[tw/2+8,-8],[-tw/2-8,-8],[0,18],[tw/2+8,10],[-tw/2-8,10],[0,-40]];let ok=null;
  for(const [dx,dy] of cands){const bx=a.x+dx-tw/2,by=a.y+dy-th/2;const r=[bx,by,tw,th];
   const hit=boxes.concat(ui).some(o=>!(r[0]+r[2]<o[0]||o[0]+o[2]<r[0]||r[1]+r[3]<o[1]||o[1]+o[3]<r[1]));if(!hit&&bx>4&&bx+tw<W-4){ok=[dx,dy,r];break;}}
  if(!ok)continue;boxes.push(ok[2]);LBL.push({name,kind,x:a.x,y:a.y,lx:a.x+ok[0],ly:a.y+ok[1],fs});}
 LBL.forEach(l=>{gb.textAlign='center';gb.textBaseline='middle';
  if(l.kind==='sea'){gb.font=`italic 800 ${l.fs}px Tajawal, system-ui`;gb.fillStyle='rgba(224,242,254,.9)';gb.fillText(l.name,l.lx,l.ly);return;}
  if(l.kind==='region'){gb.font=`italic 800 ${l.fs}px Tajawal, system-ui`;gb.fillStyle='rgba(120,53,15,.55)';gb.fillText(l.name,l.lx,l.ly);return;}
  if(Math.hypot(l.lx-l.x,l.ly-l.y)>14){gb.strokeStyle='rgba(15,23,42,.55)';gb.lineWidth=1;gb.beginPath();gb.moveTo(l.x,l.y);gb.lineTo(l.lx,l.ly+(l.ly>l.y?-6:6));gb.stroke();}
  gb.fillStyle=l.kind==='peak'?'#7c2d12':'#0f172a';gb.beginPath();l.kind==='peak'?(gb.moveTo(l.x,l.y-5),gb.lineTo(l.x+5,l.y+4),gb.lineTo(l.x-5,l.y+4)):gb.arc(l.x,l.y,3.6,0,6.29);gb.fill();
  gb.font=`900 ${l.fs}px Tajawal, system-ui`;gb.lineWidth=4;gb.strokeStyle='rgba(255,255,255,.92)';gb.strokeText(l.name,l.lx,l.ly);gb.fillStyle=l.kind==='peak'?'#7c2d12':'#0f172a';gb.fillText(l.name,l.lx,l.ly);});}
// ---------------- weather layers (draped) ----------------
const OX=100,OY=75;const NB=[];
for(let j=0;j<OY;j++)for(let i=0;i<OX;i++){const lo=LON0+(LON1-LON0)*i/(OX-1),la=LAT0+(LAT1-LAT0)*j/(OY-1);
 const ds=ST.map((s,k)=>[k,Math.hypot((s.lon-lo)*CL,s.lat-la)]).sort((a,b)=>a[1]-b[1]).slice(0,8);NB.push(ds.map(d=>[d[0],1/Math.pow(Math.max(d[1],.03),2)]));}
const LAY={
 t:{get:(s,k)=>s.t[k],stops:[[8,[59,130,246]],[16,[34,211,238]],[22,[74,222,128]],[28,[250,204,21]],[34,[249,115,22]],[42,[220,38,38]],[48,[127,29,29]]],unit:'°'},
 w:{get:(s,k)=>s.w[k],stops:[[0,[30,58,138]],[8,[14,165,233]],[16,[45,212,191]],[24,[163,230,53]],[34,[250,204,21]],[45,[249,115,22]],[60,[220,38,38]]],unit:''},
 h:{get:(s,k)=>s.h[k],stops:[[5,[180,83,9]],[25,[234,179,8]],[45,[132,204,22]],[65,[14,165,233]],[85,[37,99,235]],[100,[30,27,75]]],unit:'%'},
 z:{get:(s,k)=>s.z[k],stops:[[0,[22,163,74]],[20,[132,204,22]],[40,[250,204,21]],[60,[249,115,22]],[80,[220,38,38]],[100,[136,19,55]]],unit:'%'}};
let layer='t';const FIELD={},RANGE={};let T=0,playing=false;
const kA=()=>Math.min(NT-1,Math.floor(T)),kB=()=>Math.min(NT-1,Math.floor(T)+1),fr=()=>T-Math.floor(T);
function buildField(L){if(FIELD[L]||L==='n')return;const arr=[];let mn=1e9,mx=-1e9;
 for(let k=0;k<NT;k++){const f=new Float32Array(OX*OY);for(let q=0;q<OX*OY;q++){let sw=0,sv=0;for(const [si,wt] of NB[q]){const v=LAY[L].get(ST[si],k);if(v==null)continue;sw+=wt;sv+=wt*v;}
  f[q]=sw?sv/sw:0;}arr.push(f);}
 ST.forEach(s=>{for(let k=0;k<NT;k++){const v=LAY[L].get(s,k);if(v!=null){mn=Math.min(mn,v);mx=Math.max(mx,v);}}});
 FIELD[L]=arr;if(L==='z'){mn=0;mx=Math.max(mx,60);}if(mx-mn<4){mx+=2;mn-=2;}RANGE[L]=[mn,mx];}
function ramp(st,v){for(let i=1;i<st.length;i++){if(v<=st[i][0]){const a=st[i-1],b=st[i],t=Math.max(0,(v-a[0])/(b[0]-a[0]||1));return a[1].map((x,j)=>x+(b[1][j]-x)*t);}}return st[st.length-1][1];}
function rampL(v,L){L=L||layer;const st=LAY[L].stops;if(L!=='z'){const [mn,mx]=RANGE[L];const a=st[0][0],b=st[st.length-1][0];v=a+(v-mn)/(mx-mn||1)*(b-a);}return ramp(st,v);}
function stVal(s,L){const a=LAY[L].get(s,kA()),b=LAY[L].get(s,kB());if(a==null)return b;if(b==null)return a;return a*(1-fr())+b*fr();}
let OVM=null;function overlay(){if(!OVM){OVM=new Uint8Array(OX*OY);for(let j=0;j<OY;j++)for(let i=0;i<OX;i++)OVM[j*OX+i]=inPoly(LON0+(LON1-LON0)*(i+.5)/(OX-1),LAT0+(LAT1-LAT0)*(j+.5)/(OY-1),OUTLINE)?1:0;}go.clearRect(0,0,W,H);if(layer==='n'||!PS)return;const F=FIELD[layer];const A=F[kA()],B=F[kB()],f=fr();const op=document.getElementById('opa').value/100;
 const v=new Float32Array(OX*OY);for(let q=0;q<OX*OY;q++)v[q]=A[q]*(1-f)+B[q]*f;
 const gx=(NX-1)/(OX-1),gy=(NY-1)/(OY-1);const sp=(i,j)=>PS[Math.min(NY-1,Math.round(j*gy))*NX+Math.min(NX-1,Math.round(i*gx))];
 co.style.opacity=op;
 for(let j=OY-2;j>=0;j--)for(let i=0;i<OX-1;i++){const q=j*OX+i;const lo=LON0+(LON1-LON0)*(i+.5)/(OX-1),la=LAT0+(LAT1-LAT0)*(j+.5)/(OY-1);
  if(!OVM[q])continue;const c=rampL((v[q]+v[q+1]+v[q+OX]+v[q+OX+1])/4);
  const a=sp(i,j),b=sp(i+1,j),cc=sp(i+1,j+1),d=sp(i,j+1);go.fillStyle=`rgb(${c[0]|0},${c[1]|0},${c[2]|0})`;
  go.beginPath();go.moveTo(a.x,a.y);go.lineTo(b.x,b.y);go.lineTo(cc.x,cc.y);go.lineTo(d.x,d.y);go.closePath();go.fill();go.strokeStyle=go.fillStyle;go.lineWidth=.8;go.stroke();}
 // isolines
 const [mn,mx]=RANGE[layer];go.strokeStyle='rgba(30,41,59,.45)';go.lineWidth=1;
 for(let l=1;l<=6;l++){const lv=mn+(mx-mn)*l/7;go.beginPath();
  for(let j=0;j<OY-1;j++)for(let i=0;i<OX-1;i++){if(!OVM[j*OX+i])continue;
   const cs=[[j*OX+i,sp(i,j)],[j*OX+i+1,sp(i+1,j)],[(j+1)*OX+i+1,sp(i+1,j+1)],[(j+1)*OX+i,sp(i,j+1)]];const pts=[];
   for(let e=0;e<4;e++){const [qa,pa]=cs[e],[qb,pb]=cs[(e+1)%4];const va=v[qa],vb=v[qb];if((va-lv)*(vb-lv)<0){const t=(lv-va)/(vb-va);pts.push([pa.x+(pb.x-pa.x)*t,pa.y+(pb.y-pa.y)*t]);}}
   if(pts.length>=2){go.moveTo(pts[0][0],pts[0][1]);go.lineTo(pts[1][0],pts[1][1]);}}go.stroke();}}
// ---------------- animated layer: wind particles, hazard pulses, station pins ----------------
let UV=null;function buildUV(){if(UV)return;UV=[];for(let k=0;k<NT;k++){const u=new Float32Array(OX*OY),vv=new Float32Array(OX*OY);
 for(let q=0;q<OX*OY;q++){let sw=0,su=0,sv=0;for(const [si,wt] of NB[q]){const s=ST[si];if(s.w[k]==null||s.d[k]==null)continue;const r=(s.d[k]+180)*Math.PI/180;
  su+=wt*s.w[k]*Math.sin(r);sv+=wt*s.w[k]*Math.cos(r);sw+=wt;}u[q]=sw?su/sw:0;vv[q]=sw?sv/sw:0;}UV.push([u,vv]);}}
const parts=[];for(let i=0;i<700;i++)parts.push({lo:LON0+Math.random()*(LON1-LON0),la:LAT0+Math.random()*(LAT1-LAT0),age:Math.random()*90});
let hoverSt=-1,pinned=-1;
function fx(now){gf.clearRect(0,0,W,H);if(!PS){requestAnimationFrame(fx);return;}
 if(layer==='w'){buildUV();const [U0,V0]=UV[kA()],[U1,V1]=UV[kB()];gf.lineCap='round';
  for(const p of parts){const i=Math.round((p.lo-LON0)/(LON1-LON0)*(OX-1)),j=Math.round((p.la-LAT0)/(LAT1-LAT0)*(OY-1));
   if(i<0||j<0||i>=OX||j>=OY||p.age>90){p.lo=LON0+Math.random()*(LON1-LON0);p.la=LAT0+Math.random()*(LAT1-LAT0);p.age=0;continue;}
   const q=j*OX+i;const u=U0[q]*(1-fr())+U1[q]*fr(),v=V0[q]*(1-fr())+V1[q]*fr();const a=P(p.lo,p.la,sampleE(p.lo,p.la));p.lo+=u*.0005;p.la+=v*.0005;p.age++;
   const b=P(p.lo,p.la,sampleE(p.lo,p.la));const al=Math.min(1,p.age/10)*Math.min(1,(90-p.age)/15);
   gf.strokeStyle=`rgba(255,255,255,${.85*al})`;gf.lineWidth=1.1+Math.hypot(u,v)/22;gf.beginPath();gf.moveTo(a.x,a.y);gf.lineTo(a.x+(b.x-a.x)*6,a.y+(b.y-a.y)*6);gf.stroke();}}
 const L=layer==='n'?'t':layer;
 window._pins=ST.map((s,i)=>{const e=sampleE(s.lon,s.lat);return {i,s,p0:P(s.lon,s.lat,e),p1:P(s.lon,s.lat,e+260)};}).sort((a,b)=>a.p0.y-b.p0.y);
 window._pins.forEach(o=>{const v=stVal(o.s,L);if(v==null)return;const hot=o.i===hoverSt||o.i===pinned;const col=rampL(v,L).map(x=>x|0).join(',');
  gf.strokeStyle=hot?'#0f172a':'rgba(15,23,42,.35)';gf.lineWidth=hot?2:1;gf.beginPath();gf.moveTo(o.p0.x,o.p0.y);gf.lineTo(o.p1.x,o.p1.y);gf.stroke();
  gf.fillStyle=`rgb(${col})`;gf.strokeStyle='#fff';gf.lineWidth=hot?2.5:1.4;gf.beginPath();gf.arc(o.p1.x,o.p1.y,hot?7:4.2,0,6.29);gf.fill();gf.stroke();
  if(layer==='z'&&v>=50){const r=6+((now/28)%24);gf.strokeStyle=`rgba(${col},${1-r/30})`;gf.lineWidth=2;gf.beginPath();gf.ellipse(o.p0.x,o.p0.y,r,r*SINP,0,0,6.29);gf.stroke();}});
 if(playing){T+=.012;if(T>=NT-1)T=0;syncTime(true);}
 requestAnimationFrame(fx);}
// ---------------- panels (same intelligence as before) ----------------
const unitOf=L=>L==='w'?' '+TX.kmh:LAY[L].unit;const fmt=(v,L)=>v==null?'—':(L==='t'?v.toFixed(1):Math.round(v))+unitOf(L);
function dewpoint(t,h){if(t==null||h==null)return null;const a=17.27,b=237.7,g=a*t/(b+t)+Math.log(Math.max(h,1)/100);return b*g/(a-g);}
function bft(w){const B=[1,6,12,20,29,39,50,62,75];for(let n=0;n<B.length;n++)if(w<B[n])return n;return 9;}
function dirName(d){return TX.dirs[Math.round(((d%360)+360)%360/45)%8];}
function rankOf(i,L){const arr=ST.map((s,k)=>[k,stVal(s,L)??-1e9]).sort((a,b)=>b[1]-a[1]);return arr.findIndex(a=>a[0]===i)+1;}
function tipHTML(i){const s=ST[i],L=layer==='n'?'t':layer,k=kA();const v=stVal(s,L);const col=rampL(v??0,L).map(x=>x|0).join(',');const ser=s[L].filter(x=>x!=null);
 const mn=Math.min(...ser),mx=Math.max(...ser);const k3=Math.min(NT-1,k+3);const tr=(LAY[L].get(s,k3)??v)-(v??0);const arrow=Math.abs(tr)<.5?'→':tr>0?'↗':'↘';
 const el=Math.round(sampleE(s.lon,s.lat));let h=`<div class='hd'><span style='width:12px;height:12px;border-radius:4px;background:rgb(${col})'></span>${s.n}</div>`;
 if(L==='t'){h+=`<div class='big'>${fmt(v,'t')} <small>${TX.feels} ${s.f[k]!=null?Math.round(s.f[k])+'°':'—'}</small></div>
  <div class='ln'><span>${TX.range24}</span><b dir='ltr'>${mn.toFixed(0)}° – ${mx.toFixed(0)}°</b></div><div class='ln'><span>${TX.next3}</span><b dir='ltr'>${arrow} ${tr>0?'+':''}${tr.toFixed(1)}°</b></div>
  <div class='ln'><span>${TX.rank}</span><b>${rankOf(i,'t')} / ${ST.length}</b></div>`;}
 else if(L==='w'){const d=s.d[k]??0,g=s.g[k];h+=`<div class='big'>${fmt(v,'w')}</div>
  <div class='ln'><span>${TX.dir}</span><b><span style='display:inline-block;transform:rotate(${(d+180)%360}deg)'>⬆</span> ${dirName(d)}</b></div>
  <div class='ln'><span>${TX.gust}</span><b dir='ltr'>${g!=null?Math.round(g)+' '+TX.kmh:'—'}</b></div><div class='ln'><span>${TX.bft}</span><b>${bft(v||0)} · ${TX.bftn[bft(v||0)]}</b></div>
  <div class='ln'><span>${TX.peak24}</span><b dir='ltr'>${Math.round(mx)} ${TX.kmh}</b></div>`;}
 else if(L==='h'){const dp=dewpoint(s.t[k],v);const comfort=dp==null?'—':dp<10?TX.dry:dp<16?TX.comfy:dp<21?TX.humid:TX.muggy;
  h+=`<div class='big'>${fmt(v,'h')}</div><div class='bar'><i style='width:${v||0}%;background:rgb(${col})'></i></div><div class='ln'><span>${TX.dew}</span><b dir='ltr'>${dp==null?'—':dp.toFixed(1)+'°'}</b></div>
  <div class='ln'><span>${TX.feel}</span><b>${comfort}</b></div><div class='ln'><span>${TX.fog}</span><b dir='ltr'>${s.fo[k]!=null?Math.round(s.fo[k])+'%':'—'}</b></div>`;}
 else{const pp=[[TX.storm,s.s[k],'#7c3aed'],[TX.rain,s.r[k],'#0284c7'],[TX.fog,s.fo[k],'#64748b'],[TX.dust,s.du[k],'#d97706']];
  h+=`<div class='big'>${fmt(v,'z')} <small>${TX.composite}</small></div>`+pp.map(p=>`<div class='ln'><span>${p[0]}</span><b dir='ltr'>${p[1]!=null?Math.round(p[1])+'%':'—'}</b></div><div class='bar'><i style='width:${p[1]||0}%;background:${p[2]}'></i></div>`).join('');}
 h+=`<div class='ln' style='margin-top:4px'><span>⛰️ ${TX.elev}</span><b dir='ltr'>${elevReal?Math.max(0,el)+' m':'—'}</b></div><div class='sub'>${TX.clickpin}</div>`;return h;}
function placeTip(el,mx,my){el.style.display='block';const tw=el.offsetWidth,th=el.offsetHeight,pad=10;let x=mx+18,y=my+18;
 if(x+tw>W-pad)x=mx-tw-18;if(x<pad)x=pad;if(y+th>H-pad)y=my-th-18;if(y<pad)y=pad;el.style.left=x+'px';el.style.top=y+'px';}
function pinPanel(){const el=document.getElementById('pin');if(pinned<0){el.style.display='none';return;}const s=ST[pinned],L=layer==='n'?'t':layer;const ser=s[L];
 const vv=ser.filter(x=>x!=null);const mn=Math.min(...vv),mx=Math.max(...vv)+.001;const pts=ser.map((v,i)=>v==null?null:[i/(NT-1)*280,70-(v-mn)/(mx-mn)*60]).filter(Boolean);
 const col=rampL((mn+mx)/2,L).map(x=>x|0).join(',');const kx=T/(NT-1)*280;
 document.getElementById('pc').innerHTML=`<div style='font-weight:900'>📌 ${s.n}</div><div style='font-size:12px;color:#64748b'>${TX.lname[L]} · ${TX.next24}</div>
 <svg viewBox='0 0 280 80'><defs><linearGradient id='pg' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='rgb(${col})' stop-opacity='.45'/><stop offset='1' stop-color='rgb(${col})' stop-opacity='0'/></linearGradient></defs>
 <polygon points='0,80 ${pts.map(p=>p.join(',')).join(' ')} 280,80' fill='url(#pg)'/><polyline points='${pts.map(p=>p.join(',')).join(' ')}' fill='none' stroke='rgb(${col})' stroke-width='2.5'/>
 <line x1='${kx}' x2='${kx}' y1='0' y2='80' stroke='#0f172a' stroke-dasharray='3 3'/></svg>
 <div style='display:flex;justify-content:space-between;font-size:12px;color:#334155;direction:ltr'><span>${D.times[0]}</span><b>${fmt(mn,L)} – ${fmt(mx,L)}</b><span>${D.times[NT-1]}</span></div>`;el.style.display='block';}
function aiPanel(){const L=layer==='n'?'t':layer;const vals=ST.map((s,i)=>[i,stVal(s,L)]).filter(x=>x[1]!=null).sort((a,b)=>b[1]-a[1]);const top=vals.slice(0,3),low=vals.slice(-2).reverse();
 const avg=vals.reduce((a,b)=>a+b[1],0)/Math.max(1,vals.length);
 let txt=`<div class='h'>🧠 ${TX.aihead} · ${TX.lname[L]}</div><div>${TX.avg}: <b>${fmt(avg,L)}</b></div>`;
 txt+=top.map((x,n)=>`<div class='row' data-i='${x[0]}'><span>${['🥇','🥈','🥉'][n]} ${ST[x[0]].n}</span><b dir='ltr'>${fmt(x[1],L)}</b></div>`).join('');
 txt+=low.map(x=>`<div class='row' data-i='${x[0]}'><span>🔻 ${ST[x[0]].n}</span><b dir='ltr'>${fmt(x[1],L)}</b></div>`).join('');
 const el=document.getElementById('ai');el.innerHTML=txt;el.querySelectorAll('.row').forEach(r=>r.onclick=()=>{pinned=+r.dataset.i;pinPanel();});
 const st=LAY[L].stops;const [mn,mx]=RANGE[L];
 document.getElementById('leg').innerHTML=(layer==='n'?'':`<b>${TX.lname[L]}</b><div class='g' style='background:linear-gradient(90deg,${st.map(x=>`rgb(${x[1].join(',')})`).join(',')})'></div>
  <div class='r'><span>${L!=='z'?(L==='t'?mn.toFixed(0):Math.round(mn)):0}${unitOf(L)}</span><span>${L!=='z'?(L==='t'?mx.toFixed(0):Math.round(mx)):100}${unitOf(L)}</span></div>`)+
  `<div class='e'><i></i>${TX.relief}</div>`;
 document.getElementById('tv').textContent=layer==='n'?TX.lname.n:TX.lname[L];document.getElementById('ts').textContent=layer==='n'?TX.lsub.n:TX.lsub[L];}
function trackSpark(){const L=layer==='n'?'t':layer;const means=[];for(let k=0;k<NT;k++){let a=0,n=0;ST.forEach(s=>{const v=LAY[L].get(s,k);if(v!=null){a+=v;n++;}});means.push(n?a/n:0);}
 const mn=Math.min(...means),mx=Math.max(...means)+.001;const sv=document.getElementById('spark');sv.setAttribute('viewBox','0 0 1000 44');
 const pts=means.map((v,k)=>[k/(NT-1)*1000,40-(v-mn)/(mx-mn)*30]);const col=rampL((mn+mx)/2,L).map(x=>x|0).join(',');
 let ticks='';D.times.forEach((t,k)=>{if(k%3===0)ticks+=`<text x='${k/(NT-1)*1000}' y='12' fill='#94a3b8' font-size='11' text-anchor='middle'>${t.slice(0,2)}</text>`;});
 sv.innerHTML=`<polygon points='0,44 ${pts.map(p=>p.join(',')).join(' ')} 1000,44' fill='rgba(${col},.25)'/><polyline points='${pts.map(p=>p.join(',')).join(' ')}' fill='none' stroke='rgb(${col})' stroke-width='2.5' vector-effect='non-scaling-stroke'/>${ticks}`;}
let lastOv=-1;function syncTime(fromPlay){document.getElementById('sl').value=T/(NT-1)*100;document.getElementById('knob').style.left=(T/(NT-1)*100)+'%';
 const k=Math.round(T);const day=[TX.today,TX.tom,TX.day3][D.days[k]]||'';document.getElementById('kl').textContent=D.times[k];document.getElementById('tl').textContent=`${day} ${D.times[k]}`;
 if(Math.abs(T-lastOv)>(fromPlay?.08:0)){lastOv=T;overlay();}
 if(Math.abs(T-(syncTime.l||-9))>.4){syncTime.l=T;aiPanel();if(pinned>=0)pinPanel();}}
// ---------------- interaction (fixed map: hover / click only) ----------------
cf.style.pointerEvents='none';
wrap.addEventListener('pointermove',e=>{if(e.target.closest('.top,.time,.ai,.pin,.leg'))return;const r=wrap.getBoundingClientRect(),mx=e.clientX-r.left,my=e.clientY-r.top;
 let best=-1,bd=14;(window._pins||[]).forEach(o=>{const d=Math.hypot(o.p1.x-mx,o.p1.y-my);if(d<bd){bd=d;best=o.i;}});hoverSt=best;const tip=document.getElementById('tip');
 if(best>=0){tip.innerHTML=tipHTML(best);placeTip(tip,mx,my);wrap.style.cursor='pointer';}else{tip.style.display='none';wrap.style.cursor='default';}});
wrap.addEventListener('click',e=>{if(e.target.closest('.top,.time,.ai,.pin,.leg'))return;if(hoverSt>=0){pinned=hoverSt;pinPanel();}});
wrap.addEventListener('pointerleave',()=>{hoverSt=-1;document.getElementById('tip').style.display='none';});
document.querySelectorAll('#layers button').forEach(b=>b.onclick=()=>{document.querySelectorAll('#layers button').forEach(x=>x.classList.remove('on'));b.classList.add('on');
 layer=b.dataset.l;buildField(layer==='n'?'t':layer);trackSpark();aiPanel();overlay();if(pinned>=0)pinPanel();});
document.getElementById('opa').oninput=()=>overlay();
document.getElementById('px').onclick=()=>{pinned=-1;pinPanel();};
document.getElementById('sl').oninput=e=>{T=e.target.value/100*(NT-1);playing=false;document.getElementById('pl').textContent='▶';syncTime(false);};
document.getElementById('pl').onclick=function(){playing=!playing;this.textContent=playing?'⏸':'▶';};
let rT=null;window.addEventListener('resize',()=>{clearTimeout(rT);rT=setTimeout(()=>{size();renderBase();overlay();},200);});
// ---------------- boot ----------------
(async()=>{size();buildField('t');document.querySelector("#layers button[data-l='t']").classList.add('on');
 try{await Promise.race([loadDEM(),new Promise((_,rej)=>setTimeout(()=>rej('timeout'),15000))]);}
 catch(e){fallbackDEM();document.getElementById('credit').textContent=TX.approx;}
 requestAnimationFrame(()=>{renderBase();trackSpark();aiPanel();syncTime(false);overlay();const l=document.getElementById('load');l.style.opacity=0;setTimeout(()=>l.remove(),900);requestAnimationFrame(fx);});})();
</script></body></html>
"""

UAE_PLACES = [
    # name_ar, name_en, lat, lon, kind, priority (1 = always shown first)
    ("أبوظبي", "Abu Dhabi", 24.45, 54.38, "city", 1), ("دبي", "Dubai", 25.20, 55.27, "city", 1),
    ("الشارقة", "Sharjah", 25.35, 55.42, "city", 1), ("رأس الخيمة", "Ras Al Khaimah", 25.79, 55.94, "city", 1),
    ("الفجيرة", "Fujairah", 25.12, 56.33, "city", 1), ("العين", "Al Ain", 24.21, 55.74, "city", 1),
    ("جبل جيس", "Jebel Jais", 25.95, 56.16, "peak", 2), ("جبل حفيت", "Jebel Hafeet", 24.06, 55.78, "peak", 2),
    ("عجمان", "Ajman", 25.41, 55.45, "city", 2), ("أم القيوين", "Umm Al Quwain", 25.56, 55.55, "city", 2),
    ("خورفكان", "Khor Fakkan", 25.34, 56.35, "city", 2), ("دبا", "Dibba", 25.62, 56.27, "city", 2),
    ("ليوا", "Liwa", 23.14, 53.79, "city", 2), ("الرويس", "Ruwais", 24.11, 52.73, "city", 2),
    ("مدينة زايد", "Madinat Zayed", 23.69, 53.70, "city", 2), ("حتا", "Hatta", 24.80, 56.12, "city", 2),
    ("كلباء", "Kalba", 25.05, 56.35, "city", 3), ("غياثي", "Ghayathi", 23.84, 52.81, "city", 3),
    ("الذيد", "Al Dhaid", 25.29, 55.88, "city", 3), ("سويحان", "Sweihan", 24.47, 55.34, "city", 3),
    ("المرفأ", "Al Mirfa", 24.10, 53.45, "city", 3), ("السلع", "Al Sila", 24.03, 51.75, "city", 3),
    ("جزيرة دلما", "Delma Island", 24.50, 52.31, "city", 3), ("صير بني ياس", "Sir Bani Yas", 24.32, 52.60, "city", 3),
    ("جبال الحجر", "Hajar Mountains", 25.30, 56.12, "region", 4), ("الظفرة", "Al Dhafra", 23.55, 52.95, "region", 4),
    ("الربع الخالي", "Rub al Khali", 22.78, 54.40, "region", 4), ("الخليج العربي", "Arabian Gulf", 25.35, 53.30, "sea", 4),
    ("خليج عُمان", "Gulf of Oman", 25.55, 56.52, "sea", 4),
]


def topo3d(twin: Dict, outline: List, lang: str, height: int = 760) -> str:
    """Fixed oblique 3D relief map of the UAE from real elevation (AWS Terrain Tiles, SRTM),
    with hill-shading and terrain colours, non-overlapping place names, and the weather
    layers draped over the terrain (temperature, wind particles, humidity, hazards)."""
    ar = lang == "ar"
    tx = _tx3d(ar)
    tx.update({
        "elev": "الارتفاع" if ar else "Elevation",
        "relief": "التضاريس: رمال ← سهول ← جبال" if ar else "Relief: sand → plains → mountains",
        "approx": ("تعذر تحميل بيانات الارتفاع، فالتضاريس المعروضة تقريبية" if ar
                   else "Elevation data could not load; relief shown is approximate"),
    })
    tx["lname"]["n"] = "التضاريس فقط" if ar else "Terrain only"
    tx["lsub"] = dict(tx["lsub"], n=("جبال الحجر وجبل حفيت وكثبان الظفرة كما هي" if ar else "The Hajar, Jebel Hafeet and the Al Dhafra dunes as they are"))
    places = [(a if ar else e, la, lo, k, p) for a, e, la, lo, k, p in UAE_PLACES]
    return _fill(TOPO3D, {
        "__FONT__": _FONT, "__H__": str(height), "__DIR__": "rtl" if ar else "ltr", "__AL__": "right" if ar else "left",
        "__S0__": "right" if ar else "left", "__S1__": "left" if ar else "right",
        "__LT__": "الحرارة" if ar else "Temperature", "__LW__": "الرياح" if ar else "Wind",
        "__LH__": "الرطوبة" if ar else "Humidity", "__LZ__": "المخاطر" if ar else "Hazards", "__LN__": "التضاريس" if ar else "Terrain",
        "__OP__": "شفافية الطبقة" if ar else "Layer opacity",
        "__KICK__": "خريطة الإمارات التضاريسية" if ar else "UAE RELIEF MAP",
        "__LOADING__": "جارٍ تحميل تضاريس الإمارات…" if ar else "Loading UAE terrain…",
        "__CREDIT__": ("بيانات الارتفاع: Terrain Tiles on AWS (Mapzen) · SRTM/GMTED2010 بإذن هيئة المسح الجيولوجي الأمريكية" if ar
                       else "Elevation: Terrain Tiles on AWS (Mapzen) · SRTM/GMTED2010 courtesy of the U.S. Geological Survey"),
        "__TX__": json.dumps(tx, ensure_ascii=False), "__DATA__": json.dumps(twin, ensure_ascii=False),
        "__OUT__": json.dumps(outline), "__AR__": "true" if ar else "false", "__PLACES__": json.dumps(places, ensure_ascii=False),
    })


# ---------------------------------------------------------------------------------------------------------------
# Home page: «أجواء المناطق الآن» region cards (replaced the older «نبض المناطق» cards, Dec 2026).
# One colourful card per region: sky icon for this hour, temperature now and how it sits in its 24 h range, wind,
# humidity, and the main hazard of the next 24 hours with its peak time. Two cards per row on a phone.

_RG_BANDS = [  # (upper °C, day gradient, night gradient)
    (15, ("#1d4ed8", "#60a5fa"), ("#172554", "#1e40af")),
    (22, ("#0f766e", "#2dd4bf"), ("#042f2e", "#115e59")),
    (30, ("#b45309", "#fbbf24"), ("#3b1d06", "#92400e")),
    (38, ("#c2410c", "#fb923c"), ("#431407", "#9a3412")),
    (99, ("#991b1b", "#f87171"), ("#450a0a", "#991b1b")),
]
_RG_DIRS_AR = ["شمالية", "شمالية شرقية", "شرقية", "جنوبية شرقية", "جنوبية", "جنوبية غربية", "غربية", "شمالية غربية"]
_RG_DIRS_EN = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def _rg_sky(p: Dict) -> str:
    h = p.get("haz_now") or {}
    night = p.get("hour", 12) >= 18 or p.get("hour", 12) < 6
    if h.get("Storm Probability", 0) >= 50:
        return "⛈️"
    if h.get("Drizzle Prob", 0) >= 50:
        return "🌧️"
    if h.get("Fog Probability", 0) >= 50:
        return "🌫️"
    if h.get("Shamal Index", 0) >= 50:
        return "🌪️"
    if h.get("AlKous Prob", 0) >= 50:
        return "☁️" if night else "⛅"
    return "🌙" if night else "☀️"


def region_cards_html(pulse: List[Dict], lang: str) -> str:
    from html import escape as _e
    ar = lang == "ar"
    d, al = ("rtl", "right") if ar else ("ltr", "left")
    cards = []
    for i, p in enumerate(pulse):
        night = p.get("hour", 12) >= 18 or p.get("hour", 12) < 6
        grad = next(b for b in _RG_BANDS if p["now"] <= b[0])[2 if night else 1]
        lo, hi = p["min"], p["max"]
        pos = 50.0 if hi - lo < 0.5 else max(0.0, min(100.0, (p["now"] - lo) / (hi - lo) * 100))
        sp = p.get("spark") or []
        spark = ""
        if len(sp) > 1:
            s_lo, s_hi = min(sp), max(sp)
            pts = " ".join(f"{j / (len(sp) - 1) * 200:.1f},{40 - (v - s_lo) / max(s_hi - s_lo, 0.5) * 30:.1f}" for j, v in enumerate(sp))
            spark = (f"<svg class='rgx-sp' viewBox='0 0 200 44' preserveAspectRatio='none'>"
                     f"<polygon points='0,44 {pts} 200,44' fill='rgba(255,255,255,.13)'/>"
                     f"<polyline points='{pts}' fill='none' stroke='rgba(255,255,255,.55)' stroke-width='2'/></svg>")
        wind = f"{p['wind']:.0f} {'كم/س' if ar else 'km/h'}"
        arrow, dir_txt = "", ""
        if p.get("wind_dir") is not None:
            idx = int((p["wind_dir"] + 22.5) // 45) % 8
            dir_txt = _RG_DIRS_AR[idx] if ar else _RG_DIRS_EN[idx]
            # the arrow points where the wind blows to (from wind_dir + 180°)
            arrow = (f"<svg class='rgx-ar' viewBox='0 0 24 24' style='transform:rotate({(p['wind_dir'] + 180) % 360:.0f}deg)'>"
                     f"<path d='M12 3l5 9h-3.5v9h-3V12H7z' fill='currentColor'/></svg>")
        v = p.get("vis")
        if v is None:
            vis_txt = "+10 كم" if ar else "10+ km"
        elif v < 1:
            vis_txt = f"{max(100, int(round(v * 1000, -2)))} {'م' if ar else 'm'}"
        else:
            vis_txt = f"{v:.0f} {'كم' if ar else 'km'}"
        vis_t = ("الرؤية الآن، أدنى قيمة في المنطقة" if ar else "Visibility now, lowest in the region")
        chips = (f"<span class='rgx-c' title='{_e(dir_txt)}'>{arrow}<bdi>{_e(wind)}</bdi></span>"
                 + (f"<span class='rgx-c'>💧 <bdi>{p['hum']:.0f}%</bdi></span>" if p.get("hum") is not None else "")
                 + f"<span class='rgx-c{' low' if v is not None and v < 1 else ''}' title='{_e(vis_t)}'>👁️ <bdi>{_e(vis_txt)}</bdi></span>")
        if p.get("lead"):
            when = f" · {_e(p['lead_at'])}" if p.get("lead_at") else ""
            val = (f"{p['lead_val']:.0f} {'كم/س' if ar else 'km/h'}" if p.get("lead_unit") == "kmh"
                   else f"{p['lead_val']:.0f}%")
            lead = (f"<div class='rgx-hz'><i style='background:{p['lead_col']}'></i>{p['lead_icon']} {_e(p['lead'])} "
                    f"<bdi>{_e(val)}</bdi>{when}</div>")
        else:
            lead = f"<div class='rgx-hz calm'><i></i>✅ {'لا تحذيرات خلال 24 ساعة' if ar else 'No warnings in the next 24 hours'}</div>"
        cards.append(
            f"<div class='rgx' style='--g1:{grad[0]};--g2:{grad[1]};animation-delay:{i * .05:.2f}s'>{spark}"
            f"<div class='rgx-top'><div class='rgx-n'>{_e(p['sector'])}</div><div class='rgx-sky'>{_rg_sky(p)}</div></div>"
            f"<div class='rgx-t'><bdi>{p['now']:.0f}°</bdi><small>{'الإحساس' if ar else 'feels'} <bdi>{p['feels']:.0f}°</bdi></small></div>"
            f"<div class='rgx-rg'><span><bdi>{lo:.0f}°</bdi></span><div class='rgx-bar'><b style='inset-inline-start:{pos:.0f}%'></b></div>"
            f"<span><bdi>{hi:.0f}°</bdi></span></div>"
            f"<div class='rgx-cs'>{chips}</div>{lead}</div>")
    css = f"""<style>
.rgx-g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(205px,1fr));gap:12px;direction:{d};text-align:{al};margin-bottom:10px}}
@media(max-width:640px){{.rgx-g{{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}}}}
.rgx{{position:relative;overflow:hidden;border-radius:22px;padding:13px 13px 12px;color:#fff;
 background:linear-gradient(150deg,var(--g1),var(--g2));box-shadow:0 12px 26px color-mix(in srgb,var(--g1) 35%,transparent);
 animation:rgxIn .6s cubic-bezier(.2,.8,.2,1) both;transition:transform .25s}}
.rgx:hover{{transform:translateY(-4px)}}
.rgx:before{{content:'';position:absolute;width:150px;height:150px;border-radius:50%;top:-70px;{'left' if ar else 'right'}:-50px;
 background:radial-gradient(circle,rgba(255,255,255,.35),transparent 70%)}}
.rgx *{{color:#fff !important;position:relative}}
.rgx-sp{{position:absolute !important;left:0;right:0;bottom:0;width:100%;height:44%;pointer-events:none}}
.rgx-top{{display:flex;justify-content:space-between;align-items:flex-start;gap:6px}}
.rgx-n{{font-weight:800;font-size:14px;line-height:1.35;text-shadow:0 1px 2px rgba(0,0,0,.18)}}
.rgx-sky{{font-size:30px;line-height:1;filter:drop-shadow(0 4px 8px rgba(0,0,0,.25));animation:rgxF 4s ease-in-out infinite}}
.rgx-t{{font-size:40px;font-weight:900;line-height:1.1;margin:4px 0 2px;letter-spacing:-1px}}
.rgx-t small{{font-size:12px;font-weight:700;opacity:.85;margin-inline-start:6px;letter-spacing:0}}
.rgx-rg{{display:flex;align-items:center;gap:6px;font-size:11.5px;font-weight:800;opacity:.95}}
.rgx-bar{{flex:1;height:6px;border-radius:9px;background:linear-gradient(90deg,rgba(255,255,255,.35),rgba(255,255,255,.85))}}
.rgx-bar b{{position:absolute;top:50%;width:12px;height:12px;margin-inline-start:-6px;transform:translateY(-50%);border-radius:50%;
 background:#fff;box-shadow:0 0 0 3px rgba(255,255,255,.35),0 2px 6px rgba(0,0,0,.3)}}
.rgx-cs{{display:flex;gap:6px;flex-wrap:wrap;margin:9px 0 8px}}
.rgx-c{{display:inline-flex;align-items:center;gap:3px;background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.22);
 border-radius:99px;padding:2px 8px;font-size:12px;font-weight:800;backdrop-filter:blur(6px)}}
.rgx-c.low{{background:#dc2626;border-color:#fecaca;box-shadow:0 0 0 2px rgba(254,202,202,.45);animation:rgxP 1.8s infinite}}
.rgx-ar{{width:13px;height:13px;display:inline-block}}
.rgx-hz{{display:flex;align-items:center;gap:5px;flex-wrap:wrap;background:rgba(15,23,42,.30);border-radius:12px;padding:5px 8px;
 font-size:12px;font-weight:800;line-height:1.5;backdrop-filter:blur(6px)}}
.rgx-hz i{{width:8px;height:8px;border-radius:50%;flex:none;box-shadow:0 0 0 2px rgba(255,255,255,.6);animation:rgxP 1.8s infinite}}
.rgx-hz.calm i{{background:#22c55e}}
@keyframes rgxIn{{from{{opacity:0;transform:translateY(16px) scale(.98)}}to{{opacity:1;transform:none}}}}
@keyframes rgxF{{50%{{transform:translateY(-4px)}}}}
@keyframes rgxP{{50%{{opacity:.45}}}}
</style>"""
    return css + f"<div class='rgx-g'>{''.join(cards)}</div>"
