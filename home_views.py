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
.wrap{position:relative;height:__H__px;border-radius:30px;overflow:hidden;direction:__DIR__;color:#fff;
 box-shadow:0 30px 70px rgba(2,6,23,.45);isolation:isolate;user-select:none}
canvas{position:absolute;inset:0;width:100%;height:100%;display:block;z-index:0}
.ui{position:absolute;inset:0;z-index:2;display:flex;flex-direction:column;padding:22px 26px 18px;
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
.ai{margin-top:auto;max-width:900px;background:rgba(2,6,23,.42);border:1px solid rgba(255,255,255,.18);backdrop-filter:blur(14px);
 border-radius:18px;padding:11px 16px;font-size:16px;line-height:1.7;min-height:52px}
.ai b{color:#67e8f9}
.cur{display:inline-block;width:2px;height:18px;background:#67e8f9;vertical-align:middle;margin-inline-start:3px;animation:bl .8s infinite}
@keyframes bl{50%{opacity:0}}
.strip{display:flex;gap:6px;margin-top:12px;overflow-x:auto;padding-bottom:4px;direction:ltr;scrollbar-width:thin}
.hr{flex:0 0 58px;text-align:center;border-radius:16px;padding:7px 2px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.16);
 cursor:pointer;transition:.25s;backdrop-filter:blur(8px)}
.hr:hover{background:rgba(255,255,255,.22);transform:translateY(-3px)}
.hr.on{background:#fff;color:#0f172a;transform:translateY(-5px);box-shadow:0 10px 24px rgba(0,0,0,.3)}
.hr .h{font-size:12px;font-weight:700;opacity:.85}.hr .i{font-size:20px;margin:2px 0}.hr .t{font-size:15px;font-weight:900}
.hr .d{font-size:9.5px;font-weight:800;color:#fde68a}.hr.on .d{color:#b45309}
.play{flex:0 0 46px;border:none;border-radius:16px;font-size:18px;cursor:pointer;background:linear-gradient(135deg,#22d3ee,#6366f1);color:#fff;font-weight:900}
.fade{animation:fd .7s ease both}@keyframes fd{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@media(max-width:760px){.tmp{font-size:92px}.meta .city{font-size:26px}.side{display:none}.wrap{height:__HM__px}}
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
   <div class='v'><span id='scv'>0</span><small>__SCL__</small></div></div></div>
 </div>
 <div class='ai' id='ai'></div>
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
function cond(s){const night=s.sun.el<-4;
 if(s.storm>=55)return ['⛈️',T.storm];if(s.rain>=50)return ['🌧️',T.rain];if(s.fog>=55)return ['🌫️',T.fog];
 if(s.dust>=60)return ['🌪️',T.dust];if(s.fog>=35)return ['🌫️',T.mist];if(s.dust>=40)return ['🌫️',T.haze];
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
function cloud(x,y,s,o,dark){const g=cx.createRadialGradient(x,y,4,x,y,90*s);const c=dark?'150,160,175':'255,255,255';
 g.addColorStop(0,`rgba(${c},${.9*o})`);g.addColorStop(1,`rgba(${c},0)`);cx.fillStyle=g;
 [[0,0,1],[-48,10,.75],[50,8,.8],[-20,-22,.7],[25,-18,.75]].forEach(p=>{cx.beginPath();cx.ellipse(x+p[0]*s,y+p[1]*s,70*s*p[2],38*s*p[2],0,0,6.29);cx.fill();});}
const cx_=cx;
__LANDMARKS__
function frame(now){if(!P.cities.length)return;const s=S();const [top,bot]=skyCols(s);
 cur.top=mix(cur.top,top,.04);cur.bot=mix(cur.bot,bot,.04);
 const g=cx.createLinearGradient(0,0,0,H);g.addColorStop(0,rgb(cur.top));g.addColorStop(1,rgb(cur.bot));cx.fillStyle=g;cx.fillRect(0,0,W,H);
 const el=s.sun.el,night=el<-4;
 if(el<2){const a=Math.min(1,(2-el)/10);stars.forEach(st=>{cx.globalAlpha=a*(.35+.65*Math.abs(Math.sin(now/900+st.p)))*(1-Math.min(1,clouds.length/10));
  cx.fillStyle='#fff';cx.beginPath();cx.arc(st.x,st.y,st.r,0,6.29);cx.fill();});cx.globalAlpha=1;}
 // sun or moon
 const fr=Math.max(-.1,Math.min(1.1,s.sun.frac));const bx=W*(.08+fr*.84);
 if(el>-6){const sy=H*.46-Math.max(-.15,Math.min(1,el/45))*H*.38;const rad=el<10?44:32;const sg=cx.createRadialGradient(bx,sy,0,bx,sy,rad*5);
  sg.addColorStop(0,el<10?'rgba(255,200,120,.95)':'rgba(255,250,220,1)');sg.addColorStop(.18,el<10?'rgba(255,170,90,.55)':'rgba(255,240,180,.55)');sg.addColorStop(1,'rgba(255,220,150,0)');
  cx.fillStyle=sg;cx.beginPath();cx.arc(bx,sy,rad*5,0,6.29);cx.fill();cx.fillStyle=el<10?'#ffd9a0':'#fffbe8';cx.beginPath();cx.arc(bx,sy,rad*.55,0,6.29);cx.fill();}
 else{const mx=W*.5,my=H*.16;const mg=cx.createRadialGradient(mx,my,0,mx,my,90);mg.addColorStop(0,'rgba(226,232,240,.5)');mg.addColorStop(1,'rgba(226,232,240,0)');
  cx.fillStyle=mg;cx.beginPath();cx.arc(mx,my,90,0,6.29);cx.fill();cx.fillStyle='#f1f5f9';cx.beginPath();cx.arc(mx,my,22,0,6.29);cx.fill();
  cx.fillStyle=rgb(cur.top);cx.beginPath();cx.arc(mx+9,my-5,20,0,6.29);cx.fill();}
 // clouds
 const wx=Math.sin((s.d+180)*Math.PI/180)*(.15+s.w/60);const dark=s.storm>=40||s.rain>=50;
 clouds.forEach(c=>{c.o+=((c.t?1:0)-c.o)*.02;c.x+=wx;if(c.x>W+150)c.x=-150;if(c.x<-150)c.x=W+150;cloud(c.x,c.y,c.s,c.o*(night?.55:1),dark);});
 // lightning
 if(s.storm>=55&&Math.random()<.006*(s.storm/60))flash=1;
 if(flash>0){cx.fillStyle=`rgba(255,255,255,${flash*.55})`;cx.fillRect(0,0,W,H);
  if(flash>.85){cx.strokeStyle='rgba(255,255,230,.95)';cx.lineWidth=3;cx.beginPath();let lx=W*(.2+Math.random()*.6),ly=40;cx.moveTo(lx,ly);
   while(ly<H*.6){lx+=(Math.random()-.5)*60;ly+=30+Math.random()*30;cx.lineTo(lx,ly);}cx.stroke();}flash*=.86;if(flash<.02)flash=0;}
 // landscape
 const scn0=s.c.scene;const ground=scn0==='city'||scn0==='coastmtn'?H*.74:H*.6;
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
 drawLandmark(s,el,night,ground,now,bx);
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
function typeAI(txt){const el=document.getElementById('ai');clearInterval(typer);let i=0;el.innerHTML='';
 typer=setInterval(()=>{i+=2;el.innerHTML='🧠 '+txt.slice(0,i)+(i<txt.length?"<span class='cur'></span>":'');if(i>=txt.length)clearInterval(typer);},14);}
function narrative(s){const c=cond(s);const parts=[];const when=k===0?(AR?'الآن':'Right now'):(AR?`${dayWord(k)} الساعة ${P.times[k]}`:`${dayWord(k)} at ${P.times[k]}`);
 if(AR){parts.push(`${when} في ${s.c.name}: ${c[1]} و${tempWord(s.f)}، والحرارة ${Math.round(s.t)}° والإحساس ${Math.round(s.f)}°.`);
  parts.push(`الرياح ${dirName(s.d)} ${Math.round(s.w)} كم/س`+(s.gs>=35?` مع هبات حتى ${Math.round(s.gs)} كم/س`:'')+`، والرطوبة ${Math.round(s.h)}٪.`);
  const hz=[['احتمال عواصف رعدية',s.storm],['احتمال أمطار',s.rain],['احتمال ضباب',s.fog],['مؤشر الغبار',s.dust]].filter(x=>x[1]>=30).sort((a,b)=>b[1]-a[1]);
  if(hz.length)parts.push(`انتبه: ${hz[0][0]} ${Math.round(hz[0][1])}٪.`);}
 else{parts.push(`${when} in ${s.c.name}: ${c[1].toLowerCase()} and ${tempWord(s.f)}, ${Math.round(s.t)}° feeling like ${Math.round(s.f)}°.`);
  const dn=dirName(s.d);parts.push(`${dn[0].toUpperCase()+dn.slice(1)} wind ${Math.round(s.w)} km/h`+(s.gs>=35?`, gusting ${Math.round(s.gs)} km/h`:'')+`; humidity ${Math.round(s.h)}%.`);
  const hz=[['thunderstorm chance',s.storm],['rain chance',s.rain],['fog chance',s.fog],['dust index',s.dust]].filter(x=>x[1]>=30).sort((a,b)=>b[1]-a[1]);
  if(hz.length)parts.push(`Watch: ${hz[0][0]} ${Math.round(hz[0][1])}%.`);}
 return parts.join(' ')+(k===0&&HEAD?' <b>'+(AR?'وعلى مستوى الدولة: ':'Nationwide: ')+'</b>'+HEAD:'');}
function render(anim){const s=S();ensureParticles(s);const c=cond(s);
 const tm=document.getElementById('tmp');tm.innerHTML=`${Math.round(s.t)}<sup>°</sup>`;
 document.getElementById('meta').innerHTML=`<div class='city'>${s.c.name}</div><div class='st'>📍 ${s.c.station}${LMK[s.c.key]?' · 🏛️ '+(AR?LMK[s.c.key].ar:LMK[s.c.key].en):''}${PH[s.c.key]&&PH[s.c.key].credit?' · 📷 '+PH[s.c.key].credit:''}</div>
  <div class='cond'>${c[0]} ${c[1]}</div><div class='row'><span>🌡️ ${T.feels} ${Math.round(s.f)}°</span>
  <span><svg class='comp' viewBox='0 0 20 20' style='transform:rotate(${(s.d+180)%360}deg)'><path d='M10 1 L15 17 L10 13 L5 17 Z' fill='#fff'/></svg>${Math.round(s.w)} ${T.wind}</span>
  <span>💧 ${Math.round(s.h)}% ${T.hum}</span></div>`;
 if(anim){['tmp','meta'].forEach(id=>{const e=document.getElementById(id);e.classList.remove('fade');void e.offsetWidth;e.classList.add('fade');});}
 [...document.querySelectorAll('.hr')].forEach((h,i)=>h.classList.toggle('on',i===k));
 const raw=narrative(s);typeAI(raw);}
function strip(){const st=document.getElementById('strip');st.innerHTML='';const b=document.createElement('button');b.className='play';b.textContent='▶';
 b.onclick=()=>{if(playT){clearInterval(playT);playT=null;b.textContent='▶';return;}b.textContent='⏸';playT=setInterval(()=>{k=(k+1)%P.times.length;render(false);
  const on=document.querySelector('.hr.on');if(on)on.scrollIntoView({block:'nearest',inline:'center',behavior:'smooth'});},1600);};st.appendChild(b);
 const c=P.cities[ci];P.times.forEach((t,i)=>{const s0={storm:c.storm[i]||0,rain:c.rain[i]||0,fog:c.fog[i]||0,dust:c.dust[i]||0,kous:c.kous[i]||0,h:c.h[i]||0,sun:sun(c.lat,c.lon,P.iso[i])};
  const d=document.createElement('div');d.className='hr';d.innerHTML=`<div class='d'>${i===0||P.times[i]==='00:00'?dayWord(i):'&nbsp;'}</div><div class='h'>${i===0?T.now:t.slice(0,2)}</div><div class='i'>${cond(s0)[0]}</div><div class='t'>${Math.round(c.t[i]??0)}°</div>`;
  d.onclick=()=>{k=i;render(true);};st.appendChild(d);});}
function chips(){const ch=document.getElementById('chips');P.cities.forEach((c,i)=>{const b=document.createElement('button');b.className='chip'+(i===ci?' on':'');b.textContent=c.name;
 b.onclick=()=>{ci=i;document.querySelectorAll('.chip').forEach((x,j)=>x.classList.toggle('on',j===i));clouds=[];drops=[];dusts=[];buildScene();strip();render(true);};ch.appendChild(b);});}
function tick(){const d=new Date(Date.now()+new Date().getTimezoneOffset()*6e4+4*36e5);document.getElementById('clk').firstChild.textContent=d.toTimeString().slice(0,8);}
setInterval(tick,1000);tick();
setTimeout(()=>{document.getElementById('arc').setAttribute('stroke-dasharray',SCORE+' 100');let s0=null;(function f(ts){if(!s0)s0=ts;const p=Math.min(1,(ts-s0)/1600);
 document.getElementById('scv').textContent=Math.round(SCORE*(1-Math.pow(1-p,3)));if(p<1)requestAnimationFrame(f);})(performance.now());},300);
window.addEventListener('resize',size);
if(P.cities.length){size();chips();strip();render(true);requestAnimationFrame(frame);}
</script></body></html>"""


def living_sky(payload: Dict, lang: str, score: int, headline: str, height: int = 640,
               photos: Dict = None) -> str:
    """photos: optional {city_key: {"src": data-url, "mask": optional data-url, "credit": str}}."""
    ar = lang == "ar"
    tpl = LIVING_SKY.replace("__LANDMARKS__", LANDMARK_JS)
    return _fill(tpl, {"__PHOTOS__": json.dumps(photos or {}),
        "__FONT__": _FONT, "__H__": str(height), "__HM__": str(height + 80), "__DIR__": "rtl" if ar else "ltr",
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
function skyMask(img){const w=240,h=Math.round(img.height*w/img.width);const c=document.createElement('canvas');c.width=w;c.height=h;const g=c.getContext('2d');g.drawImage(img,0,0,w,h);
 const d=g.getImageData(0,0,w,h).data;const m=new Float32Array(w*h);const top=[0,0,0];for(let x=0;x<w;x++){const i=x*4;top[0]+=d[i];top[1]+=d[i+1];top[2]+=d[i+2];}top.forEach((v,i)=>top[i]=v/w);
 const lim=[];for(let x=0;x<w;x++){let ref=[d[x*4],d[x*4+1],d[x*4+2]];let y=0;for(;y<h;y++){const i=(y*w+x)*4,r=d[i],gg=d[i+1],b=d[i+2];
   const dist=Math.abs(r-ref[0])+Math.abs(gg-ref[1])+Math.abs(b-ref[2]);const br=(r+gg+b)/3;const sky=(b>=r-12&&br>70)||(br>200&&Math.max(r,gg,b)-Math.min(r,gg,b)<28);
   const cloudy=br>185&&Math.max(r,gg,b)-Math.min(r,gg,b)<40;if(!sky||(dist>90&&!cloudy))break;ref=[ref[0]*.85+r*.15,ref[1]*.85+gg*.15,ref[2]*.85+b*.15];}lim.push(y);}
 const sm=lim.map((v,i)=>{const a=lim.slice(Math.max(0,i-3),i+4).sort((p,q)=>p-q);return a[Math.floor(a.length/2)];});
 const mc=document.createElement('canvas');mc.width=w;mc.height=h;const mg=mc.getContext('2d');const id=mg.createImageData(w,h);
 for(let x=0;x<w;x++)for(let y=0;y<h;y++){const a=y<sm[x]-1?0:y<sm[x]+2?(y-sm[x]+1)/3*255:255;id.data[(y*w+x)*4+3]=a;}mg.putImageData(id,0,0);return mc;}
function loadPhoto(key){if(photoCache[key]!==undefined)return photoCache[key];photoCache[key]=null;const p=PH[key];if(!p)return null;const img=new Image();
 img.onload=()=>{const mask=p.mask?Object.assign(new Image(),{src:p.mask}):null;photoCache[key]={img,mask:null,ready:false};
  const fin=m=>{photoCache[key]={img,mask:m||skyMask(img),ready:true};};if(mask){mask.onload=()=>fin(mask);mask.onerror=()=>fin(null);}else fin(null);};img.src=p.src;return null;}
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
 if(ph&&ph.ready){const iw=ph.img.width,ih=ph.img.height;const k=Math.max(W/iw,H/ih),tw=iw*k,th=ih*k,x0=(W-tw)/2,y0=(H-th)/2;
  lx.drawImage(ph.img,x0,y0,tw,th);lx.globalCompositeOperation='destination-in';lx.drawImage(ph.mask,x0,y0,tw,th);lx.globalCompositeOperation='source-over';
  lightOverlay(lx,s,el,night,bx,0,W,0,H);
  if(night){lx.globalCompositeOperation='source-atop';const fl=lx.createRadialGradient(W/2,H*.85,20,W/2,H*.85,H*.8);
   fl.addColorStop(0,`rgba(${L.night.join(',')},.45)`);fl.addColorStop(1,`rgba(${L.night.join(',')},0)`);lx.fillStyle=fl;lx.fillRect(0,0,W,H);lx.globalCompositeOperation='source-over';}
  usedPhoto=true;}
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
