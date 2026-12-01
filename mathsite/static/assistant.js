(function(){
'use strict';
const configNode=document.getElementById('ai-config');if(!configNode)return;
const initial=JSON.parse(configNode.textContent),el=id=>document.getElementById(id);
const panel=el('ai-panel'),launcher=el('ai-launch'),input=el('ai-input'),form=el('ai-form'),log=el('ai-messages'),status=el('ai-status');
let config=initial,chat=null,loading=false,sending=false,poll=null,generation=0,pending=null,lastSignature='';let voice=null;
const random=()=>{const bytes=new Uint8Array(16);crypto.getRandomValues(bytes);return Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');};
const storageKey=()=>`math-ai-draft:${config.draft_key}`;
function syncControls(){el('ai-send').disabled=sending||loading||Boolean(voice?.busy())||Boolean(chat?.messages.some(m=>m.status==='running'));}
function message(text){status.textContent=text;}
function cache(){try{localStorage.setItem(storageKey(),JSON.stringify({text:input.value,pending}));return true;}catch(_){return false;}}
function restore(){pending=null;input.value='';try{const saved=JSON.parse(localStorage.getItem(storageKey()));if(saved){input.value=typeof saved.text==='string'?saved.text:'';pending=saved.pending||null;}}catch(_){} }
async function request(url,data){
 const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),15000);
 try{
  const response=await fetch(url,{method:data?'POST':'GET',headers:data?{'Content-Type':'application/json','X-CSRF-Token':config.csrf}:{},body:data?JSON.stringify(data):undefined,signal:controller.signal});
  if(response.redirected||response.status===401)throw Error('登录已过期，请重新登录后刷新页面。输入内容仍在本机。');
  let body;try{body=await response.json();}catch(_){throw Error('页面或登录状态已过期，请刷新后重试；已发送的问题会保留。');}
  if(!response.ok)throw Error(body.error||'暂时未能完成请求，请稍后重试。');return body;
 }finally{clearTimeout(timeout);}
}
function textWithMath(target,text){
 const pattern=/\\\(([\s\S]*?)\\\)|\\\[([\s\S]*?)\\\]/g;let last=0,match;
 while((match=pattern.exec(text))){target.append(document.createTextNode(text.slice(last,match.index)));const span=document.createElement('span');
  if(window.katex){try{katex.render(match[1]||match[2],span,{displayMode:match[2]!==undefined,throwOnError:false,trust:false,maxExpand:200,maxSize:10});}catch(_){span.textContent=match[0];}}
  else span.textContent=match[0];target.append(span);last=pattern.lastIndex;}
 target.append(document.createTextNode(text.slice(last)));
}
function render(data){
 chat=data;el('ai-history-link').href=data.history_url;el('ai-history-link').hidden=false;
 const running=data.messages.some(m=>m.status==='running');syncControls();input.disabled=sending;voice?.update();
 const signature=JSON.stringify(data.messages);if(signature!==lastSignature){
  const atBottom=log.scrollHeight-log.scrollTop-log.clientHeight<100;log.replaceChildren();
  if(!data.messages.length){const p=document.createElement('p');p.className='ai-empty';p.textContent='从一个具体问题开始：哪条条件不理解？哪一步不知道为什么？';log.append(p);}
  for(const m of data.messages){
   const box=document.createElement('article');box.className='ai-message ai-'+m.role;
   const who=document.createElement('strong');who.textContent=m.role==='user'?'你':'AI 助手';box.append(who);
   const text=document.createElement('div');text.className='ai-text';textWithMath(text,m.content);box.append(text);
   if(Object.keys(m.evidence).length){const details=document.createElement('details'),summary=document.createElement('summary');summary.textContent='已附上这次作答';details.append(summary);
    for(const [key,value] of Object.entries(m.evidence.fields||{})){if(value&&value!=='unknown'){const p=document.createElement('p');const display=key==='response'&&m.evidence.selected_option?m.evidence.selected_option:({high:'比较确定',medium:'有些犹豫',low:'主要在猜测',independent:'自报独立完成',assisted:'得到过帮助',written:'手写作答',unsure:'暂时不会',yes:'是'}[value]||value);p.textContent=({code:'代码',stdin:'运行输入',latest_run_feedback:'最近运行反馈',reasoning:'文字步骤',answer:'思路',response:'选择',note:'订正',confidence:'信心',help:'帮助',uncertain:'暂时不会'}[key]||key)+'：'+display;details.append(p);}}
    if(m.image_url){const img=document.createElement('img');img.src=m.image_url;img.alt='本次提问所附手写作答';img.loading='lazy';details.append(img);}box.append(details);}
   if(m.status==='failed'){const warning=document.createElement('p');warning.className='ai-error';warning.textContent=m.error;box.append(warning);
    const retry=document.createElement('button');retry.type='button';retry.textContent='重试这次回复';retry.onclick=async()=>{retry.disabled=true;try{render(await request(`/ai/turns/${m.turn_id}/retry`,{}));schedule();}catch(error){message(error.message);}finally{retry.disabled=false;}};box.append(retry);}
   if(m.status==='running'){const p=document.createElement('p');p.className='ai-wait';p.textContent='问题已保存，AI 正在思考…';box.append(p);}log.append(box);
  }
  if(atBottom||!lastSignature)log.scrollTop=log.scrollHeight;lastSignature=signature;
 }
 if(running)message('问题已保存。可以收起窗口继续思考，回复会保留在记录中。');
 else message(data.messages.length?'对话已保存到学习记录。':'');
}
function schedule(){clearTimeout(poll);if(chat&&chat.messages.some(m=>m.status==='running')&&!panel.hidden){poll=setTimeout(refresh,2500);}}
async function refresh(){if(!chat)return;const id=chat.id,epoch=generation;try{const data=await request(`/ai/conversations/${id}`);if(epoch===generation){render(data);schedule();}}catch(error){message('暂时无法刷新。已有对话保留；恢复连接后继续检查。');if(!panel.hidden)poll=setTimeout(refresh,8000);}}
async function open(){
 panel.hidden=false;launcher.setAttribute('aria-expanded','true');fit();
 if(loading)return;if(chat){refresh();return;}loading=true;el('ai-send').disabled=true;message('正在恢复这页的对话…');const epoch=generation;
 try{const data=await request(config.open_url,{context:config.token});if(epoch===generation){render(data);schedule();}}
 catch(error){message(error.message||'暂时无法连接，请再次打开助手重试。');}
 finally{loading=false;syncControls();voice?.update();}
}
function close(){voice?.cancel('');panel.hidden=true;launcher.setAttribute('aria-expanded','false');clearTimeout(poll);launcher.focus();}
launcher.onclick=()=>panel.hidden?open():close();el('ai-close').onclick=close;
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.hidden){close();}});
input.addEventListener('input',()=>cache());
input.addEventListener('keydown',e=>{if(e.key==='Enter'&&(e.metaKey||e.ctrlKey)){e.preventDefault();form.requestSubmit();}});
form.addEventListener('submit',async event=>{
 event.preventDefault();if(sending||voice?.busy()||!input.value.trim())return;
 if(!chat){await open();if(!chat||voice?.busy()||sending)return;}sending=true;voice?.update();el('ai-send').disabled=true;input.disabled=true;
 const epoch=generation;
 try{
  if(!pending){const next={message:input.value.trim(),token:random(),attach:el('ai-attach').checked};if(next.attach&&window.CppLearning)Object.assign(next,window.CppLearning.capture());if(next.attach&&window.MathInk)Object.assign(next,window.MathInk.capture());pending=next;}
  const cached=cache();message(cached?'正在发送…':'正在发送…本机缓存不可用，请保持页面打开。');
  const data=await request(chat.messages_url,pending);
  if(epoch===generation){if(input.value.trim()===pending.message)input.value='';pending=null;cache();render(data);schedule();}
 }catch(error){cache();message(error.message||'暂时无法发送。再次点击发送会重试同一条消息，不重复保存。');}
 finally{sending=false;input.disabled=false;syncControls();voice?.update();}
});
function fit(){const viewport=window.visualViewport;panel.classList.toggle('ai-compact',(viewport?viewport.height:window.innerHeight)<600);panel.style.maxHeight=Math.max(230,(viewport?viewport.height:window.innerHeight)-110)+'px';panel.style.bottom=Math.max(76,window.innerHeight-(viewport?viewport.height+viewport.offsetTop:window.innerHeight)+16)+'px';}
window.visualViewport?.addEventListener('resize',fit);window.addEventListener('resize',fit);window.addEventListener('online',()=>{if(!panel.hidden)chat?refresh():open();});
const sceneSelect=el('ai-scene');
function switchScene(id){
 if(!initial.scenes?.[id]||config.token===initial.scenes[id].token)return;
 if(sending){message('正在发送，请稍后再切换讨论画面。');return;}
 voice?.cancel('');cache();clearTimeout(poll);generation++;config=initial.scenes[id];chat=null;lastSignature='';loading=false;restore();
 sceneSelect.value=id;el('ai-context-title').textContent=config.title;el('ai-history-link').hidden=true;log.replaceChildren();if(!panel.hidden)open();
}
if(sceneSelect){sceneSelect.onchange=()=>switchScene(sceneSelect.value);window.addEventListener('hashchange',()=>switchScene(location.hash.slice(1)));switchScene(location.hash.slice(1)||'s01');}
window.addEventListener('guided-checkpoint',event=>switchScene(event.detail));
if(initial.scenes&&document.getElementById('guided-form')?.dataset.gate)switchScene(document.getElementById('guided-form').dataset.gate);
restore();
voice=window.AssistantVoice?.attach({getConfig:()=>config,input,onChange:cache,onBusy:syncControls,isBlocked:()=>sending||Boolean(pending)});
})();
