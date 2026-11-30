/* Offline geometry. Every animated length uses a rigid motion or an arc-length preserving map. */
'use strict';
const $ = id => document.getElementById(id);
const C = {a:'#66cefa',b:'#f4ce69',gold:'#f4ce69',c:'#f18bb6',ink:'#e7edf6',muted:'#8fa2bb',green:'#90dbb0'};
const num = x => Number(x.toFixed(2)).toString();
const pts = ps => ps.map(p=>p.map(v=>num(v)).join(',')).join(' ');
const polygon = (ps,color,opacity=.12) => `<polygon points="${pts(ps)}" fill="${color}" fill-opacity="${opacity}" stroke="${color}" stroke-width="2" stroke-linejoin="round"/>`;
const line = (p,q,color=C.ink,dash='') => `<path d="M${p.join(',')}L${q.join(',')}" fill="none" stroke="${color}" stroke-width="2"${dash?` stroke-dasharray="${dash}"`:''}/>`;
const label = (p,s,color=C.ink,cls='') => `<text x="${num(p[0])}" y="${num(p[1])}" text-anchor="middle" fill="${color}" style="fill:${color}" class="${cls}">${s}</text>`;
// Length labels belong to endpoints, never to fixed screen coordinates.
function segmentLabel(p,q,text,color=C.ink,offset=22,dimension=false,parallel=false){
  const dx=q[0]-p[0],dy=q[1]-p[1],length=Math.hypot(dx,dy);
  if(length<1e-6)return '';
  const n=[-dy/length,dx/length],mid=[(p[0]+q[0])/2,(p[1]+q[1])/2];
  const at=[mid[0]+n[0]*offset,mid[1]+n[1]*offset];
  let angle=Math.atan2(dy,dx)*180/Math.PI;if(angle>90)angle-=180;if(angle< -90)angle+=180;
  const rotation=parallel?` transform="rotate(${num(angle)} ${num(at[0])} ${num(at[1])})"`:'';
  let guide='';
  if(dimension){
    const u=[p[0]+n[0]*offset,p[1]+n[1]*offset],v=[q[0]+n[0]*offset,q[1]+n[1]*offset];
    guide=line(p,u,color)+line(q,v,color)+line(u,v,color);
  }else{
    guide=line(mid,[at[0]-n[0]*Math.sign(offset)*10,at[1]-n[1]*Math.sign(offset)*10],color);
  }
  return `<g class="segment-label" data-segment="${pts([p,q])}" data-label-center="${pts([at])}"><g opacity=".65">${guide}</g><text${rotation} x="${num(at[0])}" y="${num(at[1])}" text-anchor="middle" dominant-baseline="central" fill="${color}" style="fill:${color};paint-order:stroke;stroke:#0c1523;stroke-width:5px;stroke-linejoin:round;font-size:16px">${text}</text></g>`;
}
const dot = (p,color=C.ink) => `<circle cx="${num(p[0])}" cy="${num(p[1])}" r="4" fill="${color}"/>`;
const path = (ps,color=C.ink,dash='') => `<polyline points="${pts(ps)}" fill="none" stroke="${color}" stroke-width="2"${dash?` stroke-dasharray="${dash}"`:''}/>`;
const right = (p,u,v,size=12) => path([[p[0]+u[0]*size,p[1]+u[1]*size],[p[0]+(u[0]+v[0])*size,p[1]+(u[1]+v[1])*size],[p[0]+v[0]*size,p[1]+v[1]*size]],C.muted);
let reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const jobs = new Map();
const finishJobs = new Map();
function animate(key,from,to,duration,draw){
  if(jobs.has(key)) cancelAnimationFrame(jobs.get(key));
  if(reduced){draw(to);jobs.delete(key);finishJobs.delete(key);return;}
  finishJobs.set(key,()=>draw(to));
  const start=performance.now();
  function frame(now){const p=Math.min(1,(now-start)/duration);draw(from+(to-from)*(p*p*(3-2*p)));if(p<1)jobs.set(key,requestAnimationFrame(frame));else{jobs.delete(key);finishJobs.delete(key);}}
  jobs.set(key,requestAnimationFrame(frame));
}
function stop(key){if(jobs.has(key))cancelAnimationFrame(jobs.get(key));jobs.delete(key);finishJobs.delete(key);}
function syncMotion(){document.body.classList.toggle('reduce-motion',reduced);$('motion-toggle').setAttribute('aria-pressed',String(reduced));$('motion-toggle').textContent=reduced?'已减少动画':'减少动画';}
$('motion-toggle').addEventListener('click',()=>{reduced=!reduced;syncMotion();if(reduced){jobs.forEach(id=>cancelAnimationFrame(id));finishJobs.forEach(f=>f());jobs.clear();finishJobs.clear();}});syncMotion();
function bindSlider(id,render,key){$(id).addEventListener('input',()=>{if(key)stop(key);render();});}
function playSlider(button,id,key,render){$(button).addEventListener('click',()=>{const input=$(id);const from=Number(input.value);const to=from>=99?0:100;animate(key,from,to,1800,v=>{input.value=String(Math.round(v));render();});});}

let areaStep=0;
function area(){
  const a=+$('area-a').value,b=+$('area-b').value;
  let svg='';
  if(areaStep===0){
    const x=140,y=90,size=240,cell=size/a;
    svg+=polygon([[x,y],[x+size,y],[x+size,y+size],[x,y+size]],C.a);
    for(let i=1;i<a;i++)svg+=line([x+i*cell,y],[x+i*cell,y+size],C.a)+line([x,y+i*cell],[x+size,y+i*cell],C.a);
    svg+=segmentLabel([x,y],[x+size,y],`${a} cm`,C.a,-24,true)+label([260,370],`${a} 行 × 每行 ${a} 格 = ${num(a*a)} 格`,C.a);
    svg+=label([260,410],'每个小方格的面积：1 cm²',C.ink);
    $('area-readout').textContent=`先数方格：边长 ${a} 厘米，对应面积 ${num(a*a)} 平方厘米。长度与面积描述不同的量。`;
  }else{
    const s=Math.min(450/(a+2*b),360/(2*a+b));
    const project=([x,y])=>[55+(x+b)*s,410-(y+a)*s];
    const O=[0,0],A=[a,0],B=[0,b];
    svg+=polygon([O,A,[a,-a],[0,-a]].map(project),C.a)+polygon([O,B,[-b,b],[-b,0]].map(project),C.b)+polygon([A,B,[b,a+b],[a+b,a]].map(project),C.c);
    svg+=polygon([O,A,B].map(project),C.ink,.02)+right(project(O),[1,0],[0,-1]);
    svg+=label(project([a/2,-a/2]),`${num(a*a)} cm²`,C.a)+label(project([-b/2,b/2]),`${num(b*b)} cm²`,C.b)+label(project([(a+b)/2,(a+b)/2]),'c² cm²',C.c);
    svg+=segmentLabel(project(O),project(A),`${a} cm`,C.a,-12,false,true)+segmentLabel(project(O),project(B),`${b} cm`,C.b,12,false,true);
    svg+=segmentLabel(project(A),project(B),'c cm',C.c,14,false,true);
    $('area-readout').textContent=areaStep===1?`给三边配正方形：蓝色 ${num(a*a)} 平方厘米，黄色 ${num(b*b)} 平方厘米，粉色 c² 平方厘米（数值未知）。`:`已知：蓝色＋黄色 = ${num(a*a+b*b)} 平方厘米。待证明：这个和是否等于粉色的 c² 平方厘米？`;
  }
  $('area-svg').innerHTML=svg;$('area-a-out').textContent=a;$('area-b-out').textContent=b;
  $('area-step').textContent=`${areaStep+1} / 3`;$('area-prev').disabled=areaStep===0;$('area-next').disabled=areaStep===2;
  $('area-b').disabled=areaStep===0;
}
function areaSet(step){areaStep=Math.max(0,Math.min(2,step));area();}
$('area-prev').addEventListener('click',()=>areaSet(areaStep-1));$('area-next').addEventListener('click',()=>areaSet(areaStep+1));
bindSlider('area-a',area);bindSlider('area-b',area);area();

let proofStep=0,packed=0;
const proofNotes=['四块全等直角三角形。先想：怎样让每条外边都长 a＋b？','直角朝外，四条外边都由 a 和 b 接成。中央的角还需要证明。','每条内边都是 c；每个内角为 180°−α−β＝90°。中央是正方形。','整体面积＝四个三角形＋中央正方形。消去共同的 2ab，剩下 a²＋b²＝c²。'];
function proofDraw(){
  const x=140,y=75,a=120,b=160,L=a+b;const P=([u,v])=>[x+u,y+v];
  const tris=[[[0,0],[a,0],[0,b]],[[L,0],[L,a],[a,0]],[[L,L],[b,L],[L,a]],[[0,L],[0,b],[b,L]]];
  const shifts=[[-45,-35],[45,-35],[45,35],[-45,35]];
  let svg=polygon([[x,y],[x+L,y],[x+L,y+L],[x,y+L]],C.muted,0);
  const moved=tris.map((t,i)=>t.map(p=>[P(p)[0]+shifts[i][0]*(1-packed),P(p)[1]+shifts[i][1]*(1-packed)]));
  moved.forEach((t,i)=>svg+=polygon(t,i%2?C.b:C.a,.2));
  if(proofStep>=2){svg+=polygon([[a,0],[L,a],[b,L],[0,b]].map(P),C.c,.18)+label(P([L/2,L/2]),'c²',C.c,'big');const length=Math.hypot(a,b);svg+=right(P([a,0]),[b/length,a/length],[-a/length,b/length])+label(P([a-29,20]),'β',C.a,'small')+label(P([a+37,16]),'α',C.b,'small');}
  svg+=segmentLabel(moved[0][0],moved[0][1],'a',C.a,-20)+segmentLabel(moved[1][2],moved[1][0],'b',C.b,-20)+segmentLabel(moved[1][0],moved[1][1],'a',C.a,-20)+segmentLabel(moved[2][2],moved[2][0],'b',C.b,-20);
  svg+=label([280,420],proofStep===3?'(a + b)² = 4 × ab/2 + c²':'每块面积 = ab / 2',C.ink);
  $('proof-svg').innerHTML=svg;$('proof-step').textContent=`${proofStep+1} / 4`;$('proof-caption').textContent=proofNotes[proofStep];$('proof-prev').disabled=proofStep===0;$('proof-next').disabled=proofStep===3;
}
function proofSet(step){proofStep=Math.max(0,Math.min(3,step));animate('proof',packed,proofStep?1:0,800,v=>{packed=v;proofDraw();});proofDraw();}
$('proof-next').addEventListener('click',()=>proofSet(proofStep+1));$('proof-prev').addEventListener('click',()=>proofSet(proofStep-1));$('proof-play').addEventListener('click',()=>proofSet(proofStep===0?1:0));proofDraw();
function zhao(){
  const a=3,b=4;
  const outer=[[0,0],[b,a],[b-a,a+b],[-a,b]],inner=[[0,a],[b-a,a],[b-a,b],[0,b]];
  const tris=outer.map((p,i)=>[p,outer[(i+1)%4],inner[i]]);
  const Q=([x,y])=>[190+36*x,22+36*y];
  let svg=polygon(outer.map(Q),C.c,.03);tris.forEach((t,i)=>svg+=polygon(t.map(Q),i%2?C.b:C.a,.18));svg+=polygon(inner.map(Q),C.green,.22);
  svg+=segmentLabel(Q(outer[0]),Q(outer[1]),'c',C.c,-20)+segmentLabel(Q(inner[0]),Q(inner[1]),'b − a',C.green,-22)+label([245,310],'c² = 2ab + (b − a)²',C.ink);
  $('zhao-svg').innerHTML=svg;
}zhao();

function angle(){const theta=+$('angle').value,rad=theta*Math.PI/180;const O=[200,290],A=[410,290],B=[200+157.5*Math.cos(rad),290-157.5*Math.sin(rad)];const c=Math.sqrt((A[0]-B[0])**2+(A[1]-B[1])**2)/52.5;
  let svg=polygon([O,A,B],C.ink,.02)+line(O,A,C.b)+line(O,B,C.a)+line(A,B,C.c);if(theta===90)svg+=right(O,[1,0],[0,-1]);
  svg+=segmentLabel(O,A,'4',C.b,24)+segmentLabel(O,B,'3',C.a,-22)+segmentLabel(A,B,`c ≈ ${num(c)}`,C.c,30)+label([O[0]+35,O[1]-20],`${theta}°`,C.gold);
  $('angle-svg').innerHTML=svg;$('angle-out').textContent=theta+'°';$('angle-readout').textContent=`3² + 4² = 25；c² ≈ ${num(c*c)}${theta===90?'。此时才相等。':'。直角条件改变，等式不再成立。'}`;
}bindSlider('angle',angle);$('angle-reset').addEventListener('click',()=>{$('angle').value=90;angle();});angle();
document.querySelectorAll('[data-check="condition"] button').forEach(b=>b.addEventListener('click',()=>{b.closest('.checkpoint').querySelector('.feedback').textContent=b.dataset.answer==='no'?'这一步判断正确：没有直角条件，第三边并不唯一。例如 5、12、12 也能组成三角形。接着试着说明 13 是在什么条件下得到的。':'先检查条件。5²＋12²＝13² 可以说明三边为 5、12、13 的三角形是直角三角形，却不能说明所有含 5、12 两边的三角形都有第三边 13。';}));

let inverseT=0,inverseTarget=0;
function inverse(){const left=[[65,290],[245,290],[65,215]],rightPts=[[330,290],[510,290],[330,215]];const moving=rightPts.map((p,i)=>[p[0]+(left[i][0]-p[0])*inverseT,p[1]]);let svg='';
  [left,moving].forEach((t,i)=>{svg+=polygon(t,i?C.green:C.ink,.04)+line(t[0],t[1],C.b)+line(t[0],t[2],C.a)+line(t[1],t[2],C.c);svg+=segmentLabel(t[0],t[1],'12',C.b,24)+segmentLabel(t[0],t[2],'5',C.a,-20)+segmentLabel(t[1],t[2],'13',C.c,24);});svg+=right(moving[0],[1,0],[0,-1]);
  svg+=label([150,110],'待判断的三角形',C.ink)+label([415,110],'主动构造直角',C.green)+label([280,365],inverseT===1?'三边对应相等 → SSS 全等 → 对应角相等':'先构造，再比较三边',C.ink);
  $('inverse-svg').innerHTML=svg;
}
$('inverse-toggle').addEventListener('click',()=>{inverseTarget=1-inverseTarget;$('inverse-toggle').setAttribute('aria-pressed',String(!!inverseTarget));$('inverse-toggle').textContent=inverseTarget?'分开比较':'将三个对应边重合';animate('inverse',inverseT,inverseTarget,1200,v=>{inverseT=v;inverse();});});inverse();

function triples(){const m=+$('triple-m').value;$('triple-n').max=m-1;if(+$('triple-n').value>=m)$('triple-n').value=m-1;const n=+$('triple-n').value,a=m*m-n*n,b=2*m*n,c=m*m+n*n,s=Math.min(370/b,245/a);const O=[90,290],A=[90+b*s,290],B=[90,290-a*s];
  $('triple-svg').innerHTML=polygon([O,A,B],C.ink,.04)+line(O,A,C.b)+line(O,B,C.a)+line(A,B,C.c)+right(O,[1,0],[0,-1])+segmentLabel(O,B,a,C.a,-24)+segmentLabel(O,A,b,C.b,24)+segmentLabel(A,B,c,C.c,24)+label([280,355],`${a}² + ${b}² = ${c}²`,C.ink);
  $('triple-m-out').textContent=m;$('triple-n-out').textContent=n;$('triple-readout').textContent=`m²−n² = ${a}，2mn = ${b}，m²+n² = ${c}`;
}bindSlider('triple-m',triples);bindSlider('triple-n',triples);triples();

function root(){const t=+$('root-turn').value/100,s=130,O=[70,290],A=[330,290],B=[330,160],r=Math.sqrt(5)*s,phi=Math.atan2(1,2)*(1-t),P=[O[0]+r*Math.cos(phi),O[1]-r*Math.sin(phi)];let svg=line([35,290],[515,290],C.muted)+polygon([O,A,B],C.ink,.02)+line(O,A,C.a)+line(A,B,C.b)+line(O,B,C.c,'5 6')+right(A,[-1,0],[0,-1]);
  for(let i=0;i<=3;i++)svg+=line([70+130*i,285],[70+130*i,295],C.muted)+label([70+130*i,318],i,C.muted);
  svg+=`<path d="M${B.join(',')} A${r},${r} 0 0 1 ${P.join(',')}" fill="none" stroke="${C.c}" stroke-width="2"/>`;
  svg+=line(O,P,C.c)+dot(P,C.c)+label([P[0]+24,P[1]-8],t===1?'P':'B′',C.c)+label([O[0]-12,O[1]-12],'O')+label([A[0]+18,A[1]-12],'A')+label([B[0],B[1]-18],'B')+segmentLabel(O,A,'2',C.a,50,true)+segmentLabel(A,B,'1',C.b,-22)+segmentLabel(O,P,'√5',C.c,-24)+label([280,375],t===1?'OP = OB = √5':'旋转保持半径不变',C.ink);
  $('root-svg').innerHTML=svg;$('root-turn-out').textContent=Math.round(t*100)+'%';
}bindSlider('root-turn',root,'root');playSlider('root-play','root-turn','root',root);root();

function ladder(){const x=+$('ladder-x').value,h=Math.sqrt(25-x*x),P=([a,b])=>[110+a*55,325-b*55];let svg=line(P([0,0]),P([6,0]),C.muted)+line(P([0,0]),P([0,5.4]),C.muted)+polygon([P([0,0]),P([x,0]),P([0,h])],C.ink,.03)+line(P([x,0]),P([0,h]),C.c)+right(P([0,0]),[1,0],[0,-1]);
  svg+=segmentLabel(P([0,0]),P([x,0]),`x = ${num(x)} m`,C.a,28,true)+segmentLabel(P([0,0]),P([0,h]),`h ≈ ${num(h)} m`,C.b,-46,true)+segmentLabel(P([x,0]),P([0,h]),'5 m',C.c,26);$('ladder-svg').innerHTML=svg;$('ladder-x-out').textContent=num(x);$('ladder-readout').textContent=`h = √(25 − ${num(x*x)}) ≈ ${num(h)} m。梯长不变，梯脚越远，梯顶越低。`;
}bindSlider('ladder-x',ladder);ladder();

function reflect(){const x=+$('reflect-x').value;const P=([a,b])=>[150+a*65,330-b*65];const O=P([0,0]),A=P([3,0]),Op=P([0,4]),p=P([x,2]);const length=Math.hypot(x,2)+Math.hypot(3-x,2);let svg=line(P([-.5,2]),P([3.7,2]),C.muted)+line(O,Op,C.muted,'5 5')+line(Op,A,C.green,'5 5')+line(O,p,C.a)+line(p,A,C.b)+line(Op,p,C.c);
  [[O,'O'],[A,'A'],[Op,'O′'],[p,'P']].forEach(([q,name])=>svg+=dot(q)+label([q[0]-15,q[1]-12],name));svg+=label([455,185],'y = 2',C.muted,'small')+label([285,375],'OP + PA = O′P + PA ≥ O′A',C.ink);$('reflect-svg').innerHTML=svg;$('reflect-x-out').textContent=num(x);$('reflect-readout').textContent=`当前总长 ≈ ${num(length)}；直线 O′A 的长度为 5${Math.abs(x-1.5)<.001?'。此时取到最小值。':'。移动 P，让折线变成直线。'}`;
}bindSlider('reflect-x',reflect,'reflect');$('reflect-best').addEventListener('click',()=>animate('reflect',+$('reflect-x').value,1.5,1000,v=>{$('reflect-x').value=String(v);reflect();}));reflect();

// Rotate a point about an axis in the paper using Rodrigues' formula; at pi, B maps to F.
function foldPoint(p,t){const E=[0,4/3,0],C0=[5,3,0],len=Math.hypot(5,5/3),u=[5/len,(5/3)/len,0],v=p.map((x,i)=>x-E[i]),d=v[0]*u[0]+v[1]*u[1];const co=Math.cos(t*Math.PI),si=Math.sin(t*Math.PI);const cross=[0,0,u[0]*v[1]-u[1]*v[0]];return E.map((e,i)=>e+v[i]*co+cross[i]*si+u[i]*d*(1-co));}
function fold(){const t=+$('fold-t').value/100;const P=([x,y,z=0])=>[95+72*x+z*15,85+72*y-z*52];const A=[0,0,0],B=[0,3,0],C0=[5,3,0],D=[5,0,0],E=[0,4/3,0],F=[1,0,0],moving=foldPoint(B,t);let svg=polygon([A,B,C0,D].map(P),C.muted,.015)+polygon([E,B,C0].map(P),C.muted,.03)+line(P(E),P(C0),C.green,'5 5')+polygon([P(E),P(moving),P(C0)],C.c,.16)+line(P(C0),P(F),C.b,'4 5')+line(P(E),P(F),C.a,'4 5');
  [[A,'A',[-16,-10]],[B,'B',[-16,20]],[C0,'C',[16,20]],[D,'D',[16,-10]],[E,'E',[-18,0]],[F,'F',[0,-14]]].forEach(([q,name,off])=>{const pt=P(q);svg+=dot(pt)+label([pt[0]+off[0],pt[1]+off[1]],name);});svg+=dot(P(moving),C.c);if(t>0&&t<1)svg+=label([P(moving)[0]+15,P(moving)[1]-15],'B′',C.c);
  svg+=segmentLabel(P(A),P(B),'AB = 3',C.a,46,true)+segmentLabel(P(B),P(C0),'BC = 5',C.b,38,true)+label([280,385],t===1?'B → F；CB = CF，EB = EF':'折痕 CE 上的点保持不动',C.ink);$('fold-svg').innerHTML=svg;$('fold-t-out').textContent=Math.round(t*100)+'%';
}bindSlider('fold-t',fold,'fold');playSlider('fold-play','fold-t','fold',fold);fold();

// Arc-length parameter s: x=sin(ks)/k,z=(1-cos(ks))/k; |d(x,z)/ds|=1.
function surfacePoint(s,h,t){const k=(1-t)*2*Math.PI/12,u=s-6;return Math.abs(k)<1e-8?[u,h,0]:[Math.sin(k*u)/k,h,(1-Math.cos(k*u))/k];}
function surface(){const t=+$('surface-t').value/100,yaw=+$('surface-yaw').value*Math.PI/180;const P=p=>{const x=p[0]*Math.cos(yaw)+p[2]*Math.sin(yaw),z=-p[0]*Math.sin(yaw)+p[2]*Math.cos(yaw);return [280+30*x,285-38*p[1]+12*z];};const Q=(s,h)=>P(surfacePoint(s,h,t));let svg='';
  for(let j=0;j<24;j++){const s=j/2;svg+=polygon([Q(s,0),Q(s+.5,0),Q(s+.5,5),Q(s,5)],C.a,.025);}
  for(let h=0;h<=5;h++)svg+=path(Array.from({length:97},(_,i)=>Q(i/8,h)),h===0||h===5?C.a:'#315671');
  const route=Array.from({length:121},(_,i)=>Q(i/10,5*i/120));svg+=path(route,C.c);const A=Q(0,0),B=Q(12,5);svg+=dot(A,C.gold)+dot(B,C.gold)+label([A[0]-14,A[1]+22],'A',C.ink)+label([B[0]+18,B[1]-10],t===0?'B':'B′',C.ink);
  if(t===1)svg+=segmentLabel(Q(0,0),Q(12,0),'12 m',C.a,32,true)+segmentLabel(Q(12,0),Q(12,5),'5 m',C.b,30,true);
  svg+=label([280,395],t===0?'沿侧面恰好绕一周':t===1?'展开成平面，粉色路径是一条线段':'曲面变平，纸面内的长度保持不变',C.ink,'small');$('surface-svg').innerHTML=svg;$('surface-t-out').textContent=Math.round(t*100)+'%';$('surface-yaw-out').textContent=Math.round(yaw*180/Math.PI)+'°';$('surface-readout').textContent=t===1?'宽 12、高 5 → 最短路线 √(12²＋5²) = 13 m':'拖动展开滑块，追踪 A 与绕一周后 B 的对应位置。';
}bindSlider('surface-t',surface,'surface');bindSlider('surface-yaw',surface);playSlider('surface-play','surface-t','surface',surface);surface();

let synthesisStep=0;
function synthesis(){const P=([x,y])=>[85+27*x,75+27*y];const A=P([0,0]),C0=P([5,0]),B=P([5,12]),D=P([3.2,2.4]);let svg=polygon([A,B,C0,D],C.a,.15)+right(D,[-.8,-.6],[.6,-.8]);
  if(synthesisStep>=1)svg+=line(A,C0,C.c,'6 5')+segmentLabel(A,C0,'AC = 5',C.c,-24);
  if(synthesisStep>=2)svg+=right(C0,[-1,0],[0,1]);
  [[A,'A',[-15,-10]],[B,'B',[18,0]],[C0,'C',[15,-10]],[D,'D',[-12,22]]].forEach(([p,s,o])=>svg+=dot(p)+label([p[0]+o[0],p[1]+o[1]],s));svg+=segmentLabel(C0,B,'BC = 12',C.b,-48)+segmentLabel(A,B,'AB = 13',C.ink,32)+segmentLabel(A,D,'4',C.a,-12)+segmentLabel(D,C0,'3',C.b,-12);
  if(synthesisStep===3)svg+=label([385,200],'30 − 6 = 24',C.gold,'big');$('synthesis-svg').innerHTML=svg;$('synthesis-caption').textContent=['先找一条线，把两组已知边联系起来。','① 用定理：3²＋4²＝AC²，求得 AC＝5。','② 用逆定理：5²＋12²＝13²，判定 C 为直角。','③ 用面积差：大直角三角形减去凹口，得到 24。'][synthesisStep];$('synthesis-next').disabled=synthesisStep===3;
}$('synthesis-next').addEventListener('click',()=>{synthesisStep=Math.min(3,synthesisStep+1);synthesis();});$('synthesis-reset').addEventListener('click',()=>{synthesisStep=0;synthesis();});synthesis();

if('IntersectionObserver' in window){const observer=new IntersectionObserver(entries=>{entries.forEach(e=>{if(e.isIntersecting){document.querySelectorAll('.chapter-nav a').forEach(a=>{const active=a.hash==='#'+e.target.id;a.classList.toggle('active',active);if(active)a.setAttribute('aria-current','step');else a.removeAttribute('aria-current');});}});},{rootMargin:'-8% 0px -70% 0px'});document.querySelectorAll('.scene').forEach(e=>observer.observe(e));}
let printOpen=[];
window.addEventListener('beforeprint',()=>{printOpen=[...document.querySelectorAll('details')].filter(d=>d.open);document.querySelectorAll('details').forEach(d=>d.open=true);});
window.addEventListener('afterprint',()=>{document.querySelectorAll('details').forEach(d=>d.open=printOpen.includes(d));});
$('print').addEventListener('click',()=>window.print());
