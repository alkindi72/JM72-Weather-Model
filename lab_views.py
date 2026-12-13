"""
Animated scenes of the smart weather lab (culture portal).

Each scene is a self-contained canvas page driven by the timeline that lab_physics computed, so what the
learner sees is the model's actual result: fog thickening hour by hour, a parcel rising to its real cloud
base, the sea-breeze front reaching its computed distance, dust lifting only above the computed threshold.
"""

from __future__ import annotations

import json
from typing import Dict

_T = {
    "ar": {"run_hint": "🔮 سجّل توقعك أولاً، ثم اضغط «▶ شغّل التجربة»", "replay": "↻ إعادة", "vis": "الرؤية", "km": "كم",
           "t": "الحرارة", "td": "نقطة الندى", "gap": "الفرق", "night": "ليل", "fog": "ضباب", "time": "الوقت",
           "base": "قاعدة السحابة", "top": "قمة السحابة", "freeze": "مستوى التجمد 0°", "parcel": "فقاعة الهواء",
           "env": "الهواء المحيط", "warmer": "أدفأ ← يصعد", "colder": "أبرد ← يهبط", "alt": "الارتفاع", "cape": "الطاقة CAPE",
           "sea": "الخليج العربي", "front": "جبهة النسيم", "return": "تيار عائد", "synoptic": "الرياح العامة",
           "wind": "الرياح", "thr": "عتبة التحريك", "ustar": "سرعة الاحتكاك", "kmh": "كم/س", "lift": "الرفع",
           "mtn": "جبال", "m": "م", "jkg": "جول/كغ", "li": "مؤشر الرفع", "houses": ["0.5", "1", "2", "5", "10"], "now": "الآن"},
    "en": {"run_hint": "🔮 Make your prediction, then press “▶ Run experiment”", "replay": "↻ Replay", "vis": "Visibility", "km": "km",
           "t": "Temperature", "td": "Dew point", "gap": "Gap", "night": "Night", "fog": "Fog", "time": "Time",
           "base": "Cloud base", "top": "Cloud top", "freeze": "Freezing level 0°", "parcel": "Air parcel",
           "env": "Surrounding air", "warmer": "Warmer → rises", "colder": "Colder → sinks", "alt": "Altitude", "cape": "CAPE energy",
           "sea": "Arabian Gulf", "front": "Breeze front", "return": "Return flow", "synoptic": "Background wind",
           "wind": "Wind", "thr": "Lift threshold", "ustar": "Friction velocity", "kmh": "km/h", "lift": "Lift",
           "mtn": "Mountains", "m": "m", "jkg": "J/kg", "li": "Lifted index", "houses": ["0.5", "1", "2", "5", "10"], "now": "Now"},
}

_BASE = r"""<!doctype html><html><head><meta charset='utf-8'><style>
@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;700;900&display=swap');
html,body{margin:0;background:transparent;font-family:'Tajawal',system-ui,sans-serif}
.wrap{position:relative;border-radius:24px;overflow:hidden;background:#020617;box-shadow:0 20px 50px rgba(2,6,23,.35);border:1px solid rgba(148,163,184,.25)}
canvas{display:block;width:100%;height:auto}
.ov{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;background:rgba(2,6,23,.45);backdrop-filter:blur(3px);transition:opacity .6s}
.ov span{color:#fff;font-weight:900;font-size:20px;background:linear-gradient(135deg,rgba(14,165,233,.9),rgba(168,85,247,.9));padding:14px 26px;border-radius:999px;box-shadow:0 10px 30px rgba(14,165,233,.4);animation:pu 2s infinite}
@keyframes pu{50%{transform:scale(1.04)}}
.rp{position:absolute;top:12px;__SIDE__:12px;font-family:inherit;font-weight:800;color:#e0f2fe;background:rgba(15,23,42,.6);border:1px solid rgba(125,211,252,.4);border-radius:999px;padding:6px 14px;cursor:pointer}
</style></head><body><div class='wrap'><canvas id='c' width='1000' height='460'></canvas>__OV__</div>
<script>
const D=__DATA__, L=__L__, RTL=__RTL__, RAN=__RAN__;
const cv=document.getElementById('c'), x=cv.getContext('2d'), W=1000, H=460;
const dpr=Math.min(2,window.devicePixelRatio||1); cv.width=W*dpr; cv.height=H*dpr; x.scale(dpr,dpr);
const lerp=(a,b,t)=>a+(b-a)*t, clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
function txt(s,X,Y,o){o=o||{};x.save();x.font=(o.w||700)+' '+(o.s||14)+'px Tajawal,system-ui';x.fillStyle=o.c||'#e2e8f0';
 x.textAlign=o.a||'center';x.textBaseline=o.b||'middle';x.direction=RTL?'rtl':'ltr';if(o.sh){x.shadowColor='rgba(0,0,0,.6)';x.shadowBlur=6;}x.fillText(s,X,Y);x.restore();}
function pill(X,Y,w,h,fill,stroke){x.save();x.beginPath();x.roundRect(X,Y,w,h,h/2);x.fillStyle=fill;x.fill();if(stroke){x.strokeStyle=stroke;x.stroke();}x.restore();}
function glass(X,Y,w,h){x.save();x.beginPath();x.roundRect(X,Y,w,h,16);x.fillStyle='rgba(15,23,42,.62)';x.fill();x.strokeStyle='rgba(148,163,184,.35)';x.stroke();x.restore();}
const DUR=__DUR__; let t0=null, prog=RAN?0:0, done=false;
function interp(arr,p){const f=p*(arr.length-1),i=Math.floor(f),r=f-i;return i>=arr.length-1?arr[arr.length-1]:lerp(arr[i],arr[i+1],r);}
__SCENE__
function loop(ts){if(t0===null)t0=ts;if(RAN&&!done){prog=clamp((ts-t0)/DUR,0,1);if(prog>=1)done=true;}
 draw(prog,ts/1000);requestAnimationFrame(loop);}
requestAnimationFrame(loop);
const rp=document.getElementById('rp'); if(rp) rp.onclick=()=>{t0=null;done=false;prog=0;};
</script></body></html>"""

# ---------------------------------------------------------------------------
_FOG = r"""
const stars=[...Array(90)].map(()=>({x:Math.random()*W,y:Math.random()*220,r:Math.random()*1.4+.3,p:Math.random()*6}));
const blobs=[...Array(26)].map((_,i)=>({x:Math.random()*W,y:300+Math.random()*120,r:80+Math.random()*120,v:.15+Math.random()*.35}));
const towers=[...Array(16)].map((_,i)=>({x:80+i*56+Math.random()*20,w:26+Math.random()*24,h:60+Math.random()*120}));
const hrs=D.hours;
function skyCol(h){ // 18..9
 if(h>=18&&h<19.5)return['#1e1b4b','#f97316'];if(h>=19.5||h<5)return['#020617','#0f172a'];if(h<6.5)return['#1e293b','#fb923c'];return['#0ea5e9','#bae6fd'];}
function draw(p,sec){
 const idx=p*(hrs.length-1), k=Math.min(hrs.length-1,Math.round(idx));
 let hr=hrs[0]+idx; if(hr>=24)hr-=24;
 const T=interp(D.t,p), Td=interp(D.td,p), dens=interp(D.density,p), vis=interp(D.vis,p);
 const sc=skyCol(hr); const g=x.createLinearGradient(0,0,0,H);g.addColorStop(0,sc[0]);g.addColorStop(.75,sc[1]);x.fillStyle=g;x.fillRect(0,0,W,H);
 const night=(hr>=19.5||hr<5.5);
 if(night){for(const s of stars){x.globalAlpha=(.4+.6*Math.abs(Math.sin(sec+s.p)))*(1-D.cloud/120)*(1-dens*.9);x.fillStyle='#fff';x.beginPath();x.arc(s.x,s.y,s.r,0,7);x.fill();}x.globalAlpha=1;
  x.fillStyle='#f8fafc';x.shadowColor='#f8fafc';x.shadowBlur=30;x.beginPath();x.arc(RTL?140:860,80,24,0,7);x.fill();x.shadowBlur=0;}
 else{const sy=hr>=18?lerp(160,300,(hr-18)/1.5):lerp(300,90,(hr-5.5)/3.5);x.fillStyle='#fde047';x.shadowColor='#fbbf24';x.shadowBlur=50;x.beginPath();x.arc(RTL?140:860,sy,30,0,7);x.fill();x.shadowBlur=0;}
 // cloud blanket
 if(D.cloud>5){x.fillStyle=`rgba(148,163,184,${D.cloud/260})`;for(let i=0;i<8;i++){const cx=((i*150+sec*12)%1200)-100;x.beginPath();x.ellipse(cx,60+(i%3)*25,130,26,0,0,7);x.fill();}}
 // city
 for(const b of towers){x.fillStyle=night?'#0b1222':'#334155';x.fillRect(b.x,380-b.h,b.w,b.h);
  if(night){x.fillStyle='rgba(253,224,71,.85)';for(let yy=380-b.h+8;yy<372;yy+=14)for(let xx=b.x+5;xx<b.x+b.w-4;xx+=9)if((xx*7+yy*3)%5<2)x.fillRect(xx,yy,3,5);}}
 // ground
 const gg=x.createLinearGradient(0,380,0,H);gg.addColorStop(0,night?'#3f2a12':'#b45309');gg.addColorStop(1,night?'#1c1208':'#78350f');x.fillStyle=gg;x.fillRect(0,380,W,H-380);
 // wind streaks
 x.strokeStyle='rgba(226,232,240,.25)';x.lineWidth=1.5;for(let i=0;i<Math.round(D.wind/2);i++){const yy=250+(i*37)%120, xx=((i*97+sec*D.wind*12)%1100)-50;x.beginPath();x.moveTo(xx,yy);x.lineTo(xx+20+D.wind,yy);x.stroke();}
 // fog
 if(dens>0.01){for(const b of blobs){const bx=((b.x+sec*b.v*(8+D.wind))%(W+300))-150;const rg=x.createRadialGradient(bx,b.y,0,bx,b.y,b.r);
   rg.addColorStop(0,`rgba(226,232,240,${.55*dens})`);rg.addColorStop(1,'rgba(226,232,240,0)');x.fillStyle=rg;x.beginPath();x.arc(bx,b.y,b.r,0,7);x.fill();}
  x.fillStyle=`rgba(203,213,225,${.55*dens})`;x.fillRect(0,0,W,H);}
 // HUD
 glass(RTL?W-300:20,20,280,150);const hx=RTL?W-160:160;
 txt(`${L.time}  ${String(Math.floor(hr)).padStart(2,'0')}:${String(Math.floor((hr%1)*60)).padStart(2,'0')}`,hx,44,{s:20,w:900,c:'#f8fafc'});
 txt(`${L.t} ${T.toFixed(1)}°   ·   ${L.td} ${Td.toFixed(1)}°`,hx,74,{s:14,c:'#cbd5e1'});
 const gap=Math.max(0,T-Td);txt(`${L.gap}: ${gap.toFixed(1)}°`,hx,100,{s:14,c:gap<1.2?'#7dd3fc':'#fbbf24',w:900});
 const bw=220,bx0=(RTL?W-300:20)+30;pill(bx0,116,bw,12,'rgba(148,163,184,.25)');pill(bx0,116,Math.max(12,bw*clamp(1-gap/8,0,1)),12,gap<1.2?'#38bdf8':'#f59e0b');
 txt(`${L.vis}: ${vis>=10?'10+':vis.toFixed(2)} ${L.km}`,hx,150,{s:16,w:900,c:vis<1?'#f87171':vis<5?'#fbbf24':'#86efac'});
 // mini chart
 const cx0=RTL?20:W-340, cy0=300, cw=320, ch=140; glass(cx0,cy0,cw,ch);
 const tmin=Math.min(...D.t,...D.td)-1, tmax=Math.max(...D.t,...D.td)+1, X_=i=>cx0+14+i*(cw-28)/(hrs.length-1), Y_=v=>cy0+ch-14-(v-tmin)/(tmax-tmin)*(ch-28);
 const upto=Math.floor(idx);
 for(let i=0;i<=upto;i++){if(D.density[i]>0.2){x.fillStyle=`rgba(125,211,252,${D.density[i]*.35})`;x.fillRect(X_(i)-8,cy0+6,16,ch-12);}}
 [['t','#fb923c'],['td','#38bdf8']].forEach(([key,col])=>{x.strokeStyle=col;x.lineWidth=3;x.beginPath();for(let i=0;i<=upto;i++){const v=D[key][i];i?x.lineTo(X_(i),Y_(v)):x.moveTo(X_(i),Y_(v));}
  if(upto<hrs.length-1){x.lineTo(X_(idx),Y_(interp(D[key],p)));}x.stroke();});
 txt('— '+L.t,cx0+cw-60,cy0+16,{s:12,c:'#fb923c'});txt('-- '+L.td,cx0+70,cy0+16,{s:12,c:'#38bdf8'});
}
"""

# ---------------------------------------------------------------------------
_STORM = r"""
const ZMAX=16, gy=400, ZTOPY=40, Z=z=>gy-(z/ZMAX)*(gy-ZTOPY);
const lcl=D.lcl_m/1000, ztop=Math.max(lcl,D.top_km);
const tenv=z=>z<=5.6?lerp(D.t_sfc,D.t500,z/5.6):D.t500-6.5*(z-5.6);
const tpar=z=>{if(z<=lcl)return D.t_sfc-9.8*z+(D.mountain?D.boost*z/Math.max(lcl,.5):0);const tl=D.t_sfc-9.8*lcl+(D.mountain?D.boost:0);return tl-(D.moist)*(z-lcl);};
const puffs=[...Array(70)].map(()=>({dx:(Math.random()-.5),dz:Math.random(),r:.6+Math.random()*.6}));
const drops=[...Array(140)].map(()=>({x:Math.random(),y:Math.random(),v:.6+Math.random()*.6}));
const scx=RTL?690:310;
function draw(p,sec){
 const g=x.createLinearGradient(0,0,0,H);const dark=D.lightning&&p>.6?.6:0;g.addColorStop(0,dark?'#0f172a':'#0c4a6e');g.addColorStop(1,dark?'#334155':'#7dd3fc');x.fillStyle=g;x.fillRect(0,0,W,H);
 // altitude axis
 for(let z=0;z<=ZMAX;z+=2){x.strokeStyle='rgba(255,255,255,.08)';x.beginPath();x.moveTo(0,Z(z));x.lineTo(W,Z(z));x.stroke();txt(z+' '+L.km,RTL?W-32:32,Z(z),{s:11,c:'rgba(226,232,240,.6)'});}
 // freezing level
 let zf=0;for(let z=0;z<ZMAX;z+=.1){if(tenv(z)<=0){zf=z;break;}}
 x.setLineDash([6,6]);x.strokeStyle='rgba(125,211,252,.7)';x.beginPath();x.moveTo(60,Z(zf));x.lineTo(W-60,Z(zf));x.stroke();x.setLineDash([]);txt(L.freeze,scx+250*(RTL?-1:1),Z(zf)-10,{s:12,c:'#7dd3fc'});
 // ground / mountains
 x.fillStyle='#92400e';x.fillRect(0,gy,W,H-gy);
 if(D.mountain){x.fillStyle='#57534e';x.beginPath();x.moveTo(scx-260,gy);x.lineTo(scx-90,gy-95);x.lineTo(scx-20,gy-60);x.lineTo(scx+70,gy-130);x.lineTo(scx+240,gy);x.fill();}
 // phases: 0-.45 parcel rises, .45-.75 cloud grows, .75-1 mature
 const zp=p<.45?ztop*(p/.45):ztop, grow=clamp((p-.3)/.45,0,1), mature=clamp((p-.7)/.3,0,1);
 // cloud
 if(D.verdict!=='clear'){const cTop=lcl+(ztop-lcl)*grow;
  for(const q of puffs){const zz=lcl+q.dz*(cTop-lcl);const wid=(70+60*(zz-lcl)/Math.max(1,ztop-lcl))*(D.verdict==='fair'?.8:1);
   const px=scx+q.dx*wid*1.6+Math.sin(sec+q.dz*9)*3, py=Z(zz), pr=q.r*(18+wid*.2);
   const rg=x.createRadialGradient(px-pr*.35,py-pr*.4,pr*.1,px,py,pr);rg.addColorStop(0,dark?'#e2e8f0':'#ffffff');rg.addColorStop(.7,dark?'#94a3b8':'#e2e8f0');rg.addColorStop(1,dark?'#475569':'#94a3b8');
   x.fillStyle=rg;x.beginPath();x.arc(px,py,pr,0,7);x.fill();}
  if(ztop>10&&grow>.75){const a=clamp((grow-.75)/.25,0,1), aw=lerp(50,190,a), yb=Z(cTop-1.4), yt=Z(cTop)-6, dw=RTL?1:-1;
   const ag=x.createLinearGradient(0,yt,0,yb);ag.addColorStop(0,dark?'#cbd5e1':'#ffffff');ag.addColorStop(1,dark?'#64748b':'#cbd5e1');x.fillStyle=ag;
   x.beginPath();x.moveTo(scx-40*dw,yb);x.quadraticCurveTo(scx-aw*.55*dw,yt+8,scx-aw*.6*dw,yt+2);x.lineTo(scx+aw*1.25*dw,yt);
   x.quadraticCurveTo(scx+aw*1.35*dw,yt+12,scx+aw*1.1*dw,yt+20);x.quadraticCurveTo(scx+aw*.4*dw,yb-6,scx+40*dw,yb);x.closePath();x.fill();}
  x.strokeStyle='rgba(255,255,255,.6)';x.setLineDash([4,4]);x.beginPath();x.moveTo(scx-180,Z(lcl));x.lineTo(scx+180,Z(lcl));x.stroke();x.setLineDash([]);
  txt(`${L.base} ${D.lcl_m.toLocaleString()} ${L.m}`,scx+(RTL?-260:260),Z(lcl),{s:13,c:'#f8fafc',w:900,sh:1});
  if(grow>.95)txt(`${L.top} ${D.top_km} ${L.km}`,scx+(RTL?-260:260),Z(ztop),{s:13,c:'#f8fafc',w:900,sh:1});}
 // rain + hail + lightning
 if(D.rain>=30&&mature>0){for(const d of drops){const yy=Z(lcl)+((d.y+sec*d.v)%1)*(gy-Z(lcl));x.strokeStyle=`rgba(191,219,254,${.7*mature})`;x.lineWidth=1.5;x.beginPath();x.moveTo(scx-120+d.x*240,yy);x.lineTo(scx-123+d.x*240,yy+12);x.stroke();}
  if(D.hail){x.fillStyle='#f8fafc';for(let i=0;i<20;i++){const yy=Z(lcl)+((i*.07+sec*.8)%1)*(gy-Z(lcl));x.beginPath();x.arc(scx-80+(i*37)%160,yy,3,0,7);x.fill();}}}
 if(D.lightning&&mature>0&&(Math.sin(sec*7)>.96)){x.strokeStyle='#fde047';x.lineWidth=4;x.shadowColor='#fde047';x.shadowBlur=25;x.beginPath();let lx=scx+20,ly=Z(lcl);x.moveTo(lx,ly);while(ly<gy){lx+=(Math.random()-.5)*40;ly+=30;x.lineTo(lx,ly);}x.stroke();x.shadowBlur=0;
  x.fillStyle='rgba(255,255,255,.12)';x.fillRect(0,0,W,H);}
 // parcel bubble
 if(p<.5||D.verdict==='clear'){const zz=D.verdict==='clear'?Math.min(zp,Math.max(lcl,.6)*(.6+.4*Math.abs(Math.sin(sec)))):zp;const warm=tpar(zz)>=tenv(zz);
  x.fillStyle=warm?'rgba(248,113,113,.9)':'rgba(96,165,250,.9)';x.shadowColor=x.fillStyle;x.shadowBlur=24;x.beginPath();x.arc(scx,Z(zz),16,0,7);x.fill();x.shadowBlur=0;
  txt(L.parcel,scx,Z(zz)-28,{s:12,c:'#fff',w:900,sh:1});}
 // mini sounding: environment vs parcel temperature with height
 const px0=RTL?30:W-300, pw=270, ph=300, py0=50; glass(px0,py0,pw,ph);
 const Tmin=-70,Tmax=48, PX=t=>px0+12+(t-Tmin)/(Tmax-Tmin)*(pw-24), PY=z=>py0+ph-12-(z/ZMAX)*(ph-24);
 x.save();x.beginPath();x.roundRect(px0+2,py0+26,pw-4,ph-28,14);x.clip();
 x.beginPath();for(let z=lcl;z<=ZMAX;z+=.2){x.lineTo(PX(Math.max(tpar(z),tenv(z))),PY(z));}for(let z=ZMAX;z>=lcl;z-=.2){x.lineTo(PX(tenv(z)),PY(z));}x.closePath();x.fillStyle='rgba(248,113,113,.28)';x.fill();
 x.strokeStyle='#38bdf8';x.lineWidth=2.5;x.beginPath();for(let z=0;z<=ZMAX;z+=.2)z?x.lineTo(PX(tenv(z)),PY(z)):x.moveTo(PX(tenv(z)),PY(z));x.stroke();
 x.strokeStyle='#f87171';x.beginPath();for(let z=0;z<=Math.min(ZMAX,zp+.01);z+=.2)z?x.lineTo(PX(tpar(z)),PY(z)):x.moveTo(PX(tpar(z)),PY(z));x.stroke();x.restore();
 txt('— '+L.env,px0+pw*.3,py0+16,{s:12,c:'#38bdf8'});txt('— '+L.parcel,px0+pw*.72,py0+16,{s:12,c:'#f87171'});
 txt(`${L.cape}: ${Math.round(D.cape*Math.min(1,p/.45)).toLocaleString()} ${L.jkg}`,px0+pw/2,py0+ph+16,{s:13,c:'#fde68a',w:900});
 txt(`${L.li}: ${D.li}`,px0+pw/2,py0+ph+36,{s:12,c:'#cbd5e1'});
}
"""

# ---------------------------------------------------------------------------
_BREEZE = r"""
const KM=140, x0=RTL?W-170:170, x1=RTL?40:W-40, X=km=>lerp(x0,x1,km/KM), gy=330, seaEnd=x0;
const pts=[...Array(160)].map(()=>({u:Math.random(),v:Math.random()}));
function draw(p,sec){
 const hrs=D.hours, hr=lerp(hrs[0],hrs[hrs.length-1]+1,p), front=interp(D.front_km,p);
 const g=x.createLinearGradient(0,0,0,H);g.addColorStop(0,hr>17.5?'#7c2d12':'#0369a1');g.addColorStop(1,hr>17.5?'#fdba74':'#e0f2fe');x.fillStyle=g;x.fillRect(0,0,W,H);
 const sx=lerp(RTL?W-120:120,RTL?120:W-120,(hr-7)/12), sy=200-150*Math.sin(Math.PI*clamp((hr-6)/13,0,1));
 x.fillStyle='#fde047';x.shadowColor='#f59e0b';x.shadowBlur=40;x.beginPath();x.arc(sx,sy,24,0,7);x.fill();x.shadowBlur=0;
 // sea
 x.fillStyle='#0284c7';if(RTL)x.fillRect(seaEnd,gy,W-seaEnd,H-gy);else x.fillRect(0,gy,seaEnd,H-gy);
 for(let i=0;i<6;i++){x.strokeStyle='rgba(255,255,255,.35)';x.beginPath();for(let k=0;k<=12;k++){const xx=RTL?seaEnd+k*(W-seaEnd)/12:k*seaEnd/12;x.lineTo(xx,gy+15+i*20+Math.sin(sec*2+k+i)*3);}x.stroke();}
 txt(L.sea,RTL?(seaEnd+W)/2:seaEnd/2,H-30,{s:16,w:900,c:'#e0f2fe'});
 // land with heat shimmer
 const lg=x.createLinearGradient(0,gy,0,H);lg.addColorStop(0,'#d97706');lg.addColorStop(1,'#92400e');x.fillStyle=lg;if(RTL)x.fillRect(0,gy,seaEnd,H-gy);else x.fillRect(seaEnd,gy,W-seaEnd,H-gy);
 x.fillStyle='#57534e';x.beginPath();x.moveTo(X(118),gy);x.lineTo(X(128),gy-60);x.lineTo(X(134),gy-40);x.lineTo(X(140),gy-80);x.lineTo(X(140),gy);x.fill();
 // towns
 D.places.forEach(([km,name])=>{const reached=front>=km;x.fillStyle=reached?'#22d3ee':'#f8fafc';x.beginPath();x.arc(X(km),gy-6,7,0,7);x.fill();
  if(reached){x.strokeStyle='rgba(34,211,238,.6)';x.lineWidth=2;x.beginPath();x.arc(X(km),gy-6,12+4*Math.sin(sec*4),0,7);x.stroke();}
  txt(name,X(km),gy+24,{s:13,w:900,c:'#fff',sh:1});});
 // synoptic wind arrows (offshore positive: land -> sea)
 if(Math.abs(D.synoptic)>1){const dirS=RTL?1:-1;for(let i=0;i<5;i++){const yy=60+i*16, xx=((i*210+sec*D.synoptic*8)%(W+100))-50;const xs=RTL?xx:W-xx;x.strokeStyle='rgba(15,23,42,.55)';x.lineWidth=2;x.beginPath();x.moveTo(xs,yy);x.lineTo(xs+dirS*30,yy);x.stroke();}
  txt(`${L.synoptic} ${D.synoptic} ${L.kmh}`,W/2,40,{s:13,c:'#0f172a',w:900});}
 // sea-breeze circulation: onshore below the front, return flow aloft
 const xf=X(front);
 for(const q of pts){const low=q.v<.65;const span=Math.abs(xf-seaEnd)+120;
  let px=low?seaEnd+(RTL?1:-1)*120+(RTL?-1:1)*((q.u+sec*.12)%1)*span: seaEnd+(RTL?1:-1)*120+(RTL?-1:1)*(1-((q.u+sec*.08)%1))*span;
  const py=low?gy-10-q.v*70:gy-150-(q.v-.65)*120;
  if(front<1&&low)continue; x.fillStyle=low?'rgba(14,165,233,.85)':'rgba(248,250,252,.55)';x.beginPath();x.arc(px,py,low?2.6:2,0,7);x.fill();}
 if(front>=1){const fg=x.createLinearGradient(xf+(RTL?30:-30),0,xf,0);fg.addColorStop(0,'rgba(14,165,233,0)');fg.addColorStop(1,'rgba(14,165,233,.35)');x.fillStyle=fg;x.fillRect(Math.min(xf,xf+(RTL?30:-30)),gy-120,30,120);
  x.strokeStyle='#0ea5e9';x.lineWidth=4;x.beginPath();x.moveTo(xf,gy);x.bezierCurveTo(xf,gy-70,xf+(RTL?-25:25),gy-110,xf+(RTL?-40:40),gy-120);x.stroke();
  txt(`${L.front} · ${front.toFixed(0)} ${L.km}`,xf,gy-140,{s:14,w:900,c:'#0c4a6e'});
  if(D.convergence&&p>.6){const cs=clamp((p-.6)/.4,0,1);x.fillStyle='rgba(248,250,252,.95)';for(let i=0;i<6;i++){x.beginPath();x.arc(xf+(RTL?-1:1)*30+(i-2.5)*16,gy-215-cs*30*Math.abs(Math.sin(i)),14+cs*12,0,7);x.fill();}}}
 glass(RTL?W-250:20,20,230,72);txt(`${String(Math.floor(hr)).padStart(2,'0')}:${String(Math.floor((hr%1)*60)).padStart(2,'0')}`,RTL?W-135:135,44,{s:22,w:900,c:'#fff'});
 txt(`Δ ${D.contrast}°  ·  ${interp(D.speed,p).toFixed(1)} ${L.kmh}`,RTL?W-135:135,72,{s:13,c:'#bae6fd'});
}
"""

# ---------------------------------------------------------------------------
_DUST = r"""
const gy=360, grains=[...Array(260)].map(()=>({x:Math.random()*W,y:gy,vx:0,vy:0,air:false})), fine=[...Array(220)].map(()=>({x:Math.random()*W,y:gy-Math.random()*300,s:.5+Math.random()}));
const marks=[[0.5,.92],[1,.78],[2,.62],[5,.42],[10,.22]];
function draw(p,sec){
 const ramp=clamp(p/.6,0,1), w=D.wind*ramp, ust=D.ustar*ramp, active=ust>D.ut, exc=active?(ust-D.ut)/Math.max(.05,D.ustar-D.ut):0;
 const vis=active?lerp(10,D.vis,exc):10, haze=clamp(1-Math.log10(Math.max(vis,.05)*10)/2,0,1);
 const g=x.createLinearGradient(0,0,0,H);g.addColorStop(0,`rgb(${lerp(56,196,haze)|0},${lerp(189,160,haze)|0},${lerp(248,110,haze)|0})`);g.addColorStop(1,`rgb(${lerp(224,214,haze)|0},${lerp(242,170,haze)|0},${lerp(254,110,haze)|0})`);x.fillStyle=g;x.fillRect(0,0,W,H);
 x.fillStyle=`rgba(253,224,71,${1-haze})`;x.beginPath();x.arc(RTL?150:850,80,30,0,7);x.fill();
 // distance markers fade with visibility
 marks.forEach(([km,s],i)=>{const a=clamp(1-km/Math.max(vis,.05)*.8,0,1);const xx=RTL?W-140-i*150:140+i*150;x.globalAlpha=Math.max(.04,a);x.fillStyle='#334155';
  x.fillRect(xx-14*s,gy-90*s,28*s,90*s);x.fillRect(xx-24*s,gy-45*s,48*s,45*s);x.globalAlpha=1;});
 // dunes
 x.fillStyle='#d97706';x.beginPath();x.moveTo(0,gy);for(let xx=0;xx<=W;xx+=20)x.lineTo(xx,gy-8*Math.sin(xx/90)-6);x.lineTo(W,H);x.lineTo(0,H);x.fill();
 marks.forEach(([km],i)=>{const xx=RTL?W-140-i*150:140+i*150;txt(`${km} ${L.km}`,xx,gy+24,{s:13,c:'#fff',w:900,sh:1});});
 // flag
 const fx=RTL?W-60:60;x.strokeStyle='#e2e8f0';x.lineWidth=3;x.beginPath();x.moveTo(fx,gy);x.lineTo(fx,gy-110);x.stroke();
 const fl=clamp(w/50,0,1), dir=RTL?-1:1;x.fillStyle='#ef4444';x.beginPath();x.moveTo(fx,gy-110);for(let k=0;k<=10;k++)x.lineTo(fx+dir*k*5*lerp(.3,1,fl),gy-110+k*2*(1-fl)+Math.sin(sec*8+k)*3*fl);for(let k=10;k>=0;k--)x.lineTo(fx+dir*k*5*lerp(.3,1,fl),gy-90+k*2*(1-fl)*1.5+Math.sin(sec*8+k)*3*fl);x.fill();
 // wind streaks
 x.strokeStyle='rgba(255,255,255,.35)';x.lineWidth=1.5;for(let i=0;i<w/1.5;i++){const yy=60+(i*53)%280, xx=((i*131+sec*w*10)%(W+200))-100;const xs=RTL?W-xx:xx;x.beginPath();x.moveTo(xs,yy);x.lineTo(xs+dir*(15+w),yy);x.stroke();}
 // saltation: grains hop when u* exceeds the threshold
 for(const gr of grains){if(!gr.air&&active&&Math.random()<exc*.04){gr.air=true;gr.vy=-(1.5+Math.random()*3*exc);gr.vx=dir*(1+w/10);}
  if(gr.air){gr.x+=gr.vx;gr.y+=gr.vy;gr.vy+=.15;if(gr.y>=gy){gr.y=gy;gr.air=false;}}else if(active)gr.x+=dir*.2*exc;
  if(gr.x>W)gr.x=0;if(gr.x<0)gr.x=W;x.fillStyle='#92400e';x.beginPath();x.arc(gr.x,gr.y-2,2,0,7);x.fill();}
 // suspended dust
 if(active){for(const f of fine){f.x+=dir*(w/12)*f.s;if(f.x>W)f.x=0;if(f.x<0)f.x=W;x.fillStyle=`rgba(180,83,9,${.35*exc})`;x.beginPath();x.arc(f.x,f.y+Math.sin(sec+f.s*9)*4,1.6,0,7);x.fill();}
  x.fillStyle=`rgba(217,160,90,${.55*haze})`;x.fillRect(0,0,W,gy);}
 // gauge
 glass(RTL?20:W-330,20,310,118);const gx=RTL?175:W-175;
 txt(`${L.wind}: ${w.toFixed(0)} ${L.kmh}`,gx,44,{s:18,w:900,c:'#fff'});
 const bx=(RTL?20:W-330)+20,bw=270;pill(bx,64,bw,14,'rgba(148,163,184,.3)');pill(bx,64,Math.max(14,bw*clamp(ust/(D.ut*2.2),0,1)),14,active?'#f97316':'#22c55e');
 const tx=bx+bw*clamp(D.ut/(D.ut*2.2),0,1);x.fillStyle='#fff';x.fillRect(tx-1.5,58,3,26);txt(`${L.thr} ≈ ${D.threshold_kmh} ${L.kmh}`,gx,96,{s:13,c:'#fde68a',w:900});
 txt(`${L.vis}: ${vis>=10?'10+':vis.toFixed(2)} ${L.km}`,gx,122,{s:15,w:900,c:vis<1?'#f87171':vis<5?'#fbbf24':'#86efac'});
}
"""

_SCENES = {"fog": (_FOG, 11000), "storm": (_STORM, 10000), "breeze": (_BREEZE, 11000), "dust": (_DUST, 7000)}


def scene_html(exp: str, data: Dict, ran: bool, lang: str = "ar") -> str:
    code, dur = _SCENES[exp]
    L = _T["ar" if lang == "ar" else "en"]
    overlay = ("<button id='rp' class='rp'>" + L["replay"] + "</button>") if ran else ("<div class='ov'><span>" + L["run_hint"] + "</span></div>")
    return (_BASE.replace("__SCENE__", code).replace("__DATA__", json.dumps(data, ensure_ascii=False))
            .replace("__L__", json.dumps(L, ensure_ascii=False)).replace("__RTL__", "true" if lang == "ar" else "false")
            .replace("__RAN__", "true" if ran else "false").replace("__DUR__", str(dur)).replace("__OV__", overlay)
            .replace("__SIDE__", "left" if lang == "ar" else "right"))
