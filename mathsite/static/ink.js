(function(){
'use strict';
const root=document.getElementById('ink-editor');if(!root)return;
const cfg=JSON.parse(document.getElementById('ink-config').textContent),M=window.InkModel;
const canvas=document.getElementById('ink-canvas'),ctx=canvas.getContext('2d'),status=document.getElementById('ink-status');
const hidden=document.getElementById('ink-document'),tokenField=document.getElementById('ink-token'),form=document.getElementById(hidden.getAttribute('form'));
const submitStatus=document.createElement('p');submitStatus.className='notice';submitStatus.setAttribute('role','status');submitStatus.hidden=true;form.append(submitStatus);
const key=`math-ink-v1:${cfg.user_id}:${cfg.context}`,emergencyKey=key+':emergency';
const button=name=>root.querySelector(`[data-ink="${name}"]`);
const random=()=>{const b=new Uint8Array(16);crypto.getRandomValues(b);return Array.from(b,x=>x.toString(16).padStart(2,'0')).join('');};
let model=new M.History(cfg.document),version=cfg.version,dirty=false,revision=0,token=random(),ready=false,localSafe=false;
let flight=null,timer=null,localQueue=Promise.resolve(),conflict=null,active=null,tool='pen',zoom=1,offset=[0,0],gesture=null,submitting=false,nativeHint=false,frame=0;
const mode=button('mode');mode.value=navigator.maxTouchPoints>1?'pen':'all';
const initialFields=cfg.fields||{};
const backgroundImages=new Map(),figureStatus=document.createElement('p');figureStatus.className='ink-figure-status';figureStatus.setAttribute('role','status');figureStatus.hidden=true;root.querySelector('.ink-paper').before(figureStatus);
function loadBackground(background=cfg.background){
 cfg.background=background;
 const items=background.elements.filter(e=>e.type==='image');figureStatus.hidden=!items.length;
 function loaded(){
  if(cfg.background!==background)return;
  const states=items.map(e=>backgroundImages.get(e.src));
  figureStatus.replaceChildren();
  if(states.some(s=>s?.failed)){figureStatus.append('原题配图未能载入，笔迹仍保留。');const retry=document.createElement('button');retry.type='button';retry.textContent='重新载入配图';retry.onclick=()=>{for(const el of items)if(backgroundImages.get(el.src)?.failed)backgroundImages.delete(el.src);loadBackground();};figureStatus.append(retry);}
  else figureStatus.textContent=states.every(s=>s?.ready)?'原题配图已锁定，可直接画辅助线；清空和橡皮只影响你的笔迹。':'正在载入原题配图…';
  render();
 }
 for(const el of items){if(backgroundImages.has(el.src))continue;const image=new Image(),entry={image,ready:false,failed:false};backgroundImages.set(el.src,entry);image.onload=()=>{entry.ready=true;loaded();};image.onerror=()=>{entry.failed=true;loaded();};image.src=el.src;}
 loaded();
}
function message(text,state=''){status.textContent=text;status.dataset.state=state;}
function submissionMessage(text,state=''){message(text,state);submitStatus.textContent=text;submitStatus.hidden=false;submitStatus.classList.toggle('error',state==='error');}
function fields(){const result={};for(const name of ['reasoning','answer','response','confidence','help','uncertain','note']){const els=[...form.elements].filter(e=>e.name===name);if(!els.length)continue;const choice=els.find(e=>['checkbox','radio'].includes(e.type)&&e.checked);result[name]=els.some(e=>['checkbox','radio'].includes(e.type))?(choice?choice.value:''):els[0].value;}return result;}
function restoreFields(values){for(const [name,value] of Object.entries(values||{})){for(const e of [...form.elements].filter(e=>e.name===name)){if(['radio','checkbox'].includes(e.type))e.checked=e.value===value;else e.value=value;}}}
function record(){return {schema:1,context:cfg.context,user:cfg.user_id,document:M.clone(model.doc),fields:fields(),serverVersion:version,dirty,token,updatedAt:Date.now()};}
const CACHE_TIMEOUT=2000;let cacheUnavailable=false;
// Safari can leave IDB open/read/write requests pending without an error. Every
// operation is bounded; after failure, leave that cache untouched for recovery.
const dbPromise=new Promise(resolve=>{
 let settled=false;
 const done=db=>{if(settled){if(db)db.close();return;}settled=true;clearTimeout(timeout);if(!db)cacheUnavailable=true;resolve(db);};
 const timeout=setTimeout(()=>done(null),CACHE_TIMEOUT);
 try{const r=indexedDB.open('mathsite-handwriting',1);
  r.onupgradeneeded=()=>{if(settled){r.transaction.abort();return;}r.result.createObjectStore('drafts');};
  r.onsuccess=()=>{const db=r.result;db.onversionchange=()=>{cacheUnavailable=true;db.close();};done(db);};
  r.onerror=()=>done(null);r.onblocked=()=>done(null);
 }catch(_){done(null);}
});
async function storage(action,value){
 const db=await dbPromise;if(!db||cacheUnavailable)return null;
 return new Promise(resolve=>{
  let settled=false,tx;
  const done=result=>{if(settled)return;settled=true;clearTimeout(timeout);resolve(result);};
  const fail=()=>{if(settled)return;cacheUnavailable=true;done(null);try{tx?.abort();}catch(_){}try{db.close();}catch(_){}};
  const timeout=setTimeout(fail,CACHE_TIMEOUT);
  try{tx=db.transaction('drafts',action==='get'?'readonly':'readwrite');const store=tx.objectStore('drafts');
   const request=action==='get'?store.get(key):action==='put'?store.put(value,key):store.delete(key);let result=null;
   request.onsuccess=()=>{result=request.result;};tx.oncomplete=()=>done(action==='get'?result:true);tx.onerror=fail;tx.onabort=fail;
  }catch(_){fail();}
 });
}
function saveLocal(){const r=record(),localRevision=revision;let syncSaved=false;try{localStorage.setItem(emergencyKey,JSON.stringify(r));syncSaved=true;}catch(_){}localSafe=syncSaved;localQueue=localQueue.then(async()=>{const ok=await storage('put',r);if((ok||syncSaved)&&revision===localRevision)localSafe=true;else if(!ok&&!syncSaved&&dirty)message('本机缓存不可用；请保持页面打开，联网保存或下载备份。','error');});return localQueue;}
function changed(){revision++;dirty=true;saveLocal();message('草稿已更新，正在保存…');clearTimeout(timer);timer=setTimeout(()=>sync(),800);render();}
function equivalent(a,b){return M.sameDraft(a,b);}
function showConflict(remote){conflict=remote;document.getElementById('ink-conflict').hidden=false;message('发现另一份更新，当前笔迹已保留；请选择要继续的版本。','error');}
async function sync(){
 if(!ready||conflict)return false;if(flight)return flight;if(!dirty)return true;
 if(active){clearTimeout(timer);timer=setTimeout(()=>sync(),800);return false;}
 if(!navigator.onLine){message(localSafe?'离线草稿已保存在本机，联网后同步。':'当前离线；请下载备份，避免丢失笔迹。','error');return false;}
 const saved=record(),sentRevision=revision;message('正在保存到服务器…');
 flight=(async()=>{const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),12000);
 try{
  const response=await fetch(cfg.url,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':cfg.csrf},body:JSON.stringify({version,document:saved.document,fields:saved.fields}),signal:controller.signal});
  if(response.status===401||response.redirected){message('登录可能已过期。请另开页面登录，再刷新本页恢复草稿；本机草稿保留。','error');return false;}
  const data=await response.json();
  const background=data.background||data.state?.background;if(background&&background.id!==cfg.background.id)loadBackground(background);
  if(response.status===409){if(equivalent(data.state,saved)){version=data.state.version;dirty=revision!==sentRevision;}else{showConflict(data.state);return false;}}
  else if(!response.ok){message(data.error||`同步未成功（${response.status}），请保留本机备份。`,'error');return false;}
  else{version=data.version;dirty=revision!==sentRevision;}
  await saveLocal();message(dirty?'仍有新笔迹，继续同步…':'已保存到服务器 · 草稿可继续编辑',dirty?'':'saved');return !dirty;
 }catch(_){message(localSafe?'尚未连接服务器；已留本机草稿，联网后重试。':'保存未完成，请立即下载本机备份。','error');return false;}
 finally{clearTimeout(timeout);flight=null;if(dirty&&!conflict)timer=setTimeout(()=>sync(),10000);}
 })();return flight;
}
function transform(){const r=canvas.getBoundingClientRect();return M.transform(r.width,r.height,zoom,offset);}
function coords(e){const r=canvas.getBoundingClientRect();return M.point(e.clientX-r.left,e.clientY-r.top,transform(),e.pressure,model.doc.height);}
function render(){if(!frame)frame=requestAnimationFrame(()=>{frame=0;paint();});}
function paint(){
 const r=canvas.getBoundingClientRect();if(!r.width||!r.height)return;
 clampPan();
 const dpr=Math.min(window.devicePixelRatio||1,2.5);const w=Math.round(r.width*dpr),h=Math.round(r.height*dpr);
 if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
 ctx.setTransform(dpr,0,0,dpr,0,0);ctx.fillStyle='#eaf0f4';ctx.fillRect(0,0,r.width,r.height);
 const t=transform(),height=model.doc.height;ctx.translate(t.x,t.y);ctx.scale(t.scale,t.scale);ctx.save();ctx.beginPath();ctx.rect(0,0,M.W,height);ctx.clip();ctx.fillStyle='#fffef9';ctx.fillRect(0,0,M.W,height);
 if(model.doc.grid){const top=Math.max(0,Math.floor(-t.y/t.scale/25)*25),bottom=Math.min(height,(r.height-t.y)/t.scale);ctx.beginPath();for(let x=0;x<=M.W;x+=25){ctx.moveTo(x,top);ctx.lineTo(x,bottom);}for(let y=top;y<=bottom;y+=25){ctx.moveTo(0,y);ctx.lineTo(M.W,y);}ctx.strokeStyle='#e5edf2';ctx.lineWidth=1;ctx.stroke();}
 ctx.strokeStyle='#8b9aaa';ctx.lineWidth=3;ctx.fillStyle='#61758a';ctx.font='25px sans-serif';ctx.lineJoin='round';ctx.lineCap='round';
 for(const el of cfg.background.elements){if(el.type==='image'){const cached=backgroundImages.get(el.src);if(cached?.ready)ctx.drawImage(cached.image,el.x,el.y,el.width,el.height);}else if(el.type==='text')ctx.fillText(el.text,el.x,el.y);else{ctx.beginPath();el.points.forEach((p,i)=>i?ctx.lineTo(...p):ctx.moveTo(...p));ctx.stroke();}}
 function draw(s){ctx.strokeStyle=s.color;ctx.fillStyle=s.color;ctx.lineWidth=s.width;if(s.points.length===1){ctx.beginPath();ctx.arc(s.points[0][0],s.points[0][1],s.width/2,0,Math.PI*2);ctx.fill();}else{ctx.beginPath();s.points.forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]));ctx.stroke();}}
 model.doc.strokes.forEach(draw);if(active?.stroke)draw(active.stroke);ctx.restore();
 button('undo').disabled=!model.undoStack.length;button('redo').disabled=!model.redoStack.length;
 const position=button('position'),top=Math.max(0,-t.y/t.scale),end=Math.max(0,height-r.height/t.scale);
 position.max=String(Math.ceil(end));position.value=String(Math.min(end,top));position.disabled=!end;
 button('page-up').disabled=top<=0;button('page-down').disabled=top>=end;
 button('add-space').disabled=height>=M.MAX_H;
 button('paper-size').textContent=`当前第 ${Math.min(Math.ceil(height/M.H),Math.floor(top/M.H)+1)} / ${Math.ceil(height/M.H)} 段${height>=M.MAX_H?' · 已达空间上限':' · 接近底部自动加空白'}`;
}
function finish(cancel=false){if(!active)return;const saved=active;active=null;if(cancel){model.doc.strokes=saved.before;render();return;}
 if(saved.stroke){const candidate={...model.doc,strokes:[...model.doc.strokes,saved.stroke]};if(!M.valid(candidate)){message('本页笔迹已较多，请下载备份后整理，或撤销几笔再提交。','error');render();return;}model.doc.strokes=candidate.strokes;}
 if(model.doc.strokes!==saved.before){
  // Wait until pen-up: extending must not move the paper under a live stroke.
  const bottom=saved.stroke?.points.reduce((y,p)=>Math.max(y,p[1]),0);
  const extended=bottom!==undefined&&M.grow(model.doc,bottom+M.H/4+1);
  model.commit(saved.before);changed();if(extended)message('已自动增加下方空白；向下移动答题纸可继续书写。');
 }else render();}
function eraseAt(e){model.doc.strokes=M.erase(model.doc.strokes,coords(e),13/zoom);}
function beginGesture(ps){if(!ps.length){gesture=null;return;}gesture={center:ps.length>1?[(ps[0][0]+ps[1][0])/2,(ps[0][1]+ps[1][1])/2]:ps[0],distance:ps.length>1?Math.hypot(ps[0][0]-ps[1][0],ps[0][1]-ps[1][1]):0,zoom,offset:[...offset]};}
function clampPan(){
 const r=canvas.getBoundingClientRect(),base=M.transform(r.width,r.height);if(!base.scale)return;
 offset[0]=Math.max(-M.W*(zoom-1)-200,Math.min(200,offset[0]));
 const bottom=Math.min(0,(r.height-base.y)/base.scale-model.doc.height*zoom-150);
 offset[1]=Math.max(bottom,Math.min(150,offset[1]));
}
function scrollToPaper(y){
 const r=canvas.getBoundingClientRect(),base=M.transform(r.width,r.height);if(!base.scale)return;
 const end=Math.max(0,model.doc.height-r.height/(base.scale*zoom));
 offset[1]=-Math.max(0,Math.min(end,y))*zoom-base.y/base.scale;clampPan();render();
}
function pageBy(direction){if(!ready||submitting)return;finish();const r=canvas.getBoundingClientRect(),t=transform();if(t.scale)scrollToPaper(-t.y/t.scale+direction*r.height/t.scale*.85);}
function startStroke(e){
 active={before:model.doc.strokes};
 if(tool==='eraser')eraseAt(e);else{const p=coords(e);active.stroke={id:random(),tool,color:button('color').value,width:Number(button('width').value),points:tool==='line'?[p,p]:[p]};}render();
}
function panGesture(ps,rebase){
 if(rebase){beginGesture(ps);return;}
 if(gesture&&ps.length){
  const center=ps.length>1?[(ps[0][0]+ps[1][0])/2,(ps[0][1]+ps[1][1])/2]:ps[0];
  const rect=canvas.getBoundingClientRect(),fit=M.transform(rect.width,rect.height).scale;
  const z=gesture.distance&&ps.length>1?Math.min(3,Math.max(1,gesture.zoom*Math.hypot(ps[0][0]-ps[1][0],ps[0][1]-ps[1][1])/gesture.distance)):gesture.zoom;
  const base=M.transform(rect.width,rect.height,gesture.zoom,gesture.offset),anchor=[(gesture.center[0]-rect.left-base.x)/base.scale,(gesture.center[1]-rect.top-base.y)/base.scale];
  zoom=z;offset=[gesture.offset[0]+(center[0]-gesture.center[0])/fit-anchor[0]*(z-gesture.zoom),gesture.offset[1]+(center[1]-gesture.center[1])/fit-anchor[1]*(z-gesture.zoom)];clampPan();render();
 }
}
function moveStroke(e){
 if(!active)return;
 if(tool==='eraser')eraseAt(e);else if(active.stroke.tool==='line')active.stroke.points[1]=coords(e);else{
  let events=[e];try{const batch=e.getCoalescedEvents?.();if(batch?.length)events=batch;}catch(_){}
  for(const item of events.length?events:[e]){const p=coords(item),last=active.stroke.points.at(-1);if(Math.hypot(p[0]-last[0],p[1]-last[1])>.65&&active.stroke.points.length<12000)active.stroke.points.push(p);}
 }render();
}
const inputSession=window.InkInput.attach({canvas,windowTarget:window,documentTarget:document,
 enabled:()=>ready&&!submitting,mode:()=>mode.value,start:startStroke,move:moveStroke,finish,gesture:panGesture});
mode.addEventListener('change',()=>inputSession.reset());
canvas.addEventListener('contextmenu',e=>e.preventDefault());
root.querySelectorAll('[data-tool]').forEach(b=>b.addEventListener('click',()=>{finish();tool=b.dataset.tool;root.querySelectorAll('[data-tool]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));}));
button('undo').onclick=()=>{finish();if(model.undo())changed();};button('redo').onclick=()=>{finish();if(model.redo())changed();};
button('clear').onclick=()=>{finish();if(!model.doc.strokes.length)return;const before=model.doc.strokes;model.doc.strokes=[];model.commit(before);changed();message('已清空学生笔迹；可点“撤销”恢复。底图保留。');};
button('grid').onchange=e=>{model.doc.grid=e.target.checked;changed();};
function zoomBy(factor){finish();const old=zoom;zoom=Math.min(3,Math.max(1,zoom*factor));offset=[offset[0]-(500-offset[0])/old*(zoom-old),offset[1]-(360-offset[1])/old*(zoom-old)];clampPan();render();}
button('zoom-in').onclick=()=>zoomBy(1.25);button('zoom-out').onclick=()=>zoomBy(.8);button('reset').onclick=()=>{zoom=1;offset=[0,0];render();};
button('page-up').onclick=()=>pageBy(-1);button('page-down').onclick=()=>pageBy(1);
button('position').oninput=e=>{if(!ready||submitting)return;finish();scrollToPaper(Number(e.target.value));};
button('add-space').onclick=()=>{
 if(!ready||submitting)return;finish();const previous=model.doc.height;
 if(!M.grow(model.doc)){message('答题纸已达空间上限；请先保存或下载备份。');return;}
 changed();scrollToPaper(previous-120);message('已增加一段空白，原有笔迹和题图保留。');
};
canvas.addEventListener('wheel',e=>{
 if(!ready||submitting||active||e.ctrlKey)return;
 const r=canvas.getBoundingClientRect(),t=transform();if(!t.scale)return;
 const factor=e.deltaMode===1?16:e.deltaMode===2?r.height:1,old=offset[1];
 scrollToPaper(-t.y/t.scale+e.deltaY*factor/t.scale);
 if(offset[1]!==old)e.preventDefault();
},{passive:false});
function expand(value){root.classList.toggle('expanded',value);button('expand').textContent=value?'收起答题纸 ↙':'展开答题纸 ↗';button('expand').setAttribute('aria-pressed',String(value));document.body.style.overflow=value?'hidden':'';render();}
button('expand').onclick=()=>expand(!root.classList.contains('expanded'));document.addEventListener('keydown',e=>{if(e.key==='Escape')expand(false);});
button('sync').onclick=()=>sync();
button('backup').onclick=()=>{finish();const url=URL.createObjectURL(new Blob([JSON.stringify({...record(),background:cfg.background})],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download=`数学手写草稿-${cfg.id}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),10000);};
button('import').onchange=async e=>{const file=e.target.files[0];if(!file)return;try{if(file.size>2000000)throw Error();const r=JSON.parse(await file.text());if(r.context!==cfg.context||r.user!==cfg.user_id||!M.valid(r.document)||!r.fields||typeof r.fields!=='object'||Object.values(r.fields).some(v=>typeof v!=='string'||v.length>10000))throw Error();model=new M.History(r.document);restoreFields(r.fields);button('grid').checked=model.doc.grid;token=random();changed();message('已导入本题备份，正在同步。');}catch(_){message('备份格式不正确，或不属于当前账号的这份答题纸。','error');}e.target.value='';};
button('use-local').onclick=()=>{if(!conflict)return;version=conflict.version;token=random();conflict=null;document.getElementById('ink-conflict').hidden=true;dirty=true;saveLocal();sync();};
button('use-server').onclick=()=>{if(!conflict)return;model=new M.History(conflict.document);restoreFields(conflict.fields);version=conflict.version;conflict=null;dirty=false;token=random();document.getElementById('ink-conflict').hidden=true;button('grid').checked=model.doc.grid;saveLocal();render();message('已载入服务器版本。','saved');};
form.addEventListener('input',e=>{if(ready&&['reasoning','answer','response','confidence','help','uncertain','note'].includes(e.target.name))changed();});
form.addEventListener('change',e=>{if(ready&&['response','confidence','help','uncertain'].includes(e.target.name))changed();});
form.addEventListener('submit',async e=>{
 if(nativeHint){nativeHint=false;return;}e.preventDefault();if(submitting)return;
 if(!ready){submissionMessage('答题纸仍在恢复，请稍候再提交。');return;}finish();
 submitting=true;form.setAttribute('aria-busy','true');submissionMessage('正在保存文字与笔迹，请稍候…');const submitter=e.submitter;try{
  await saveLocal();if(flight)await flight;if(dirty)await sync();
  if(dirty||conflict||!navigator.onLine){submissionMessage('提交尚未完成。请先联网同步草稿，解决版本冲突后再提交。','error');return;}
  hidden.value=JSON.stringify(model.doc);tokenField.value=token;document.getElementById('ink-version').value=String(version);
  if(submitter?.value==='hint'){nativeHint=true;form.requestSubmit(submitter);return;}
  const body=new FormData(form);if(submitter?.name)body.set(submitter.name,submitter.value);
  submissionMessage('正在提交，原稿将保存为独立快照…');
  const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),20000);let response;
  // Controls named "action" shadow form.action (the lesson has two such buttons).
  const target=submitter?.getAttribute('formaction')??form.getAttribute('action');
  try{response=await fetch(target||location.href,{method:'POST',body,signal:controller.signal});}finally{clearTimeout(timeout);}
  if(response.status===409){submissionMessage('草稿版本已更新，请在答题纸下方选择要保留的版本，再提交。','error');const latest=await fetch(cfg.url);if(latest.ok&&!latest.redirected){dirty=true;showConflict(await latest.json());}return;}
  if(response.ok&&response.redirected&&!new URL(response.url).pathname.endsWith('/login')){
   await storage('delete');try{localStorage.removeItem(emergencyKey);}catch(_){}dirty=false;ready=false;location.assign(response.url);return;
  }
  submissionMessage('提交未成功，请确认已填写文字、手写笔迹或勾选“暂时还不会”，并检查登录状态；本机草稿仍保留。','error');
 }catch(_){submissionMessage('未收到提交确认，原稿保留在本机；联网后再点提交，不会重复计分。','error');}finally{submitting=false;form.removeAttribute('aria-busy');}
});
window.addEventListener('online',()=>sync());window.addEventListener('offline',()=>message('当前离线；继续作答会先保存在本机。','error'));
window.addEventListener('pagehide',()=>{finish();if(ready)saveLocal();});
window.addEventListener('beforeunload',e=>{if(active)finish();if(dirty&&!localSafe){e.preventDefault();e.returnValue='';}});
new ResizeObserver(()=>render()).observe(root.querySelector('.ink-paper'));
async function init(){
 restoreFields(initialFields);let local=await storage('get');try{const other=JSON.parse(localStorage.getItem(emergencyKey));if(other&&(!local||other.updatedAt>local.updatedAt))local=other;}catch(_){}
 if(local&&local.user===cfg.user_id&&local.context===cfg.context&&M.valid(local.document)){
  if(local.dirty){model=new M.History(local.document);restoreFields(local.fields);token=local.token||token;dirty=true;localSafe=true;if(local.serverVersion!==version&&!equivalent(local,cfg))showConflict(cfg);}
 }
 ready=true;button('grid').checked=model.doc.grid;hidden.value=JSON.stringify(model.doc);tokenField.value=token;render();
 if(!conflict){message(dirty?'已恢复本机未同步草稿。':cacheUnavailable?'本机草稿缓存暂不可用，已载入服务器保存内容，可以继续作答。':'已恢复草稿 · 可用笔、鼠标或手指作答',dirty?'':'saved');if(dirty)sync();}
}
// The tutor captures current work only when the student opts to attach it.
window.MathInk={capture:()=>{if(!ready)throw Error('答题纸仍在恢复，请稍候再附上作答。');finish();return {document:M.clone(model.doc),fields:fields()};}};
loadBackground();
init().catch(()=>{ready=true;render();message('本机草稿未能完整恢复，服务器内容仍可编辑。请先下载备份再继续。','error');});
})();
