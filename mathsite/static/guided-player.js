(function(){
'use strict';
const data=document.getElementById('guided-config');if(!data)return;
const cfg=JSON.parse(data.textContent),state=new GuidedGateState(cfg),el=id=>document.getElementById(id);
const video=el('guided-video'),form=el('guided-form'),panel=el('guided-question'),feedback=el('guided-feedback'),message=el('guided-message');
let phase='intro',blocked=false,busy=false,token=null,frame=0,completing=false,lastSave=0;
const csrf=document.querySelector('meta[name="csrf-token"]')?.content||cfg.csrf;
function note(text){message.textContent=text;}
function requestToken(){if(crypto.randomUUID)return crypto.randomUUID();const b=new Uint8Array(24);crypto.getRandomValues(b);return Array.from(b,n=>n.toString(16).padStart(2,'0')).join('');}
async function post(url,payload){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),20000);
 try{
  const response=await fetch(url,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({...payload,fingerprint:cfg.fingerprint}),signal:controller.signal});
  if(!response.ok){if(response.status===401||response.redirected)throw Error('登录已过期，请重新登录后刷新；已提交的选择会保留。');if(response.status===409)throw Error('学习进度已变化，请刷新恢复已保存的反馈。');throw Error('暂时未能保存，请重试。');}
  return await response.json();
 }catch(error){if(error.name==='AbortError'||error instanceof TypeError)throw Error('网络未响应，当前选择已保留。请联网后再次提交，重复提交不会增加记录。');throw error;}
 finally{clearTimeout(timer);}
}
function apply(result){if(result.state){Object.assign(cfg,result.state);state.update(result.state);}renderProgress();}
function renderProgress(){const done=state.gates.filter(g=>state.answers[g.id]?.acknowledged).length;el('guided-progress').textContent=`${done} / ${state.gates.length} 个思考点已查看反馈`;}
function caption(){const clip=cfg.phases[phase];if(!clip)return;const time=state.clamp(phase,video.currentTime);let i=0;clip.timings.forEach((t,index)=>{if(t.start<=time)i=index;});el('guided-caption').textContent=clip.beats[i]?.text||'';}
function transcript(){
 const gate=state.next(),beats=cfg.phases[phase]?.beats||[];const end=gate?.phase===phase?gate.after+1:beats.length;
 const prev=state.gates.filter(g=>g.phase===phase&&state.answers[g.id]?.acknowledged).at(-1);
 const start=prev?prev.after+1:0;el('guided-transcript').replaceChildren();
 beats.slice(start,end).forEach(beat=>{const p=document.createElement('p');p.textContent=beat.text;el('guided-transcript').append(p);});
 el('guided-read').textContent=gate?'已读本段，进入思考题':'已读剩余讲稿，完成本节';
}
function setClip(nextPhase,time,play=false){
 phase=nextPhase;blocked=false;panel.hidden=true;feedback.hidden=true;el('guided-favorite').hidden=true;
 const clip=cfg.phases[phase];if(!clip){note('进度正在恢复，请刷新后继续。');return;}
 el('guided-phase').textContent=phase==='intro'?'观察与预测':'逐步推导与应用';
 const position=state.clamp(phase,time);
 function seek(){video.currentTime=Math.min(position,Number.isFinite(video.duration)?video.duration:position);caption();const pending=state.pending();if(pending&&pending.gate.phase===phase)showFeedback(pending.answer);else if(play)video.play().catch(()=>note('请点击播放，继续这一段推导。'));}
 video.pause();video.onloadedmetadata=seek;video.src=clip.url;video.load();transcript();renderProgress();
}
function showQuestion(){
 const gate=state.next();if(!gate||gate.phase!==phase)return;
 blocked=true;video.pause();if(Number.isFinite(video.duration)&&Math.abs(video.currentTime-gate.at)>.06)video.currentTime=Math.min(gate.at,video.duration);
 const saved=state.answers[gate.id];if(saved){showFeedback(saved);return;}
 if(form.dataset.gate!==gate.id){
  form.dataset.gate=gate.id;token=requestToken();el('guided-options').replaceChildren();
  for(const option of gate.options){const label=document.createElement('label'),radio=document.createElement('input'),text=document.createElement('span');radio.type='radio';radio.name='choice';radio.value=option.id;radio.required=true;text.textContent=option.id+' · '+option.text;label.append(radio,text);el('guided-options').append(label);}
 }
 window.dispatchEvent(new CustomEvent('guided-checkpoint',{detail:gate.id}));
 window.QuestionFavorites?.mount(el('guided-favorite'),'math-gate',cfg.unitId+':'+cfg.fingerprint+':'+gate.id);
 el('guided-favorite').hidden=false;
 el('guided-prompt').textContent=gate.question;panel.hidden=false;feedback.hidden=true;el('guided-finished').hidden=true;note('先选择你认为能解释下一步的理由。提交后先看反馈，再继续。');
}
function showFeedback(answer){
 blocked=true;video.pause();panel.hidden=true;feedback.hidden=false;form.dataset.gate=answer.checkpoint_id;
 window.dispatchEvent(new CustomEvent('guided-checkpoint',{detail:answer.checkpoint_id}));
 window.QuestionFavorites?.mount(el('guided-favorite'),'math-gate',cfg.unitId+':'+cfg.fingerprint+':'+answer.checkpoint_id);
 el('guided-favorite').hidden=false;
 el('guided-feedback-title').textContent=answer.correct?'这一步判断正确':'先修正这一点';
 el('guided-selected').textContent='你的选择：'+answer.choice_id+' · '+answer.choice_text;
 el('guided-feedback-text').textContent=answer.feedback;
 note('看完反馈后，点击“继续推导”。答错也可以在反馈后继续学习。');
}
function check(){if(!video.paused&&state.reached(phase,video.currentTime))showQuestion();if(!video.paused)frame=requestAnimationFrame(check);}
video.addEventListener('play',()=>{if(blocked||state.pending()){video.pause();return;}if(state.reached(phase,video.currentTime)){showQuestion();return;}cancelAnimationFrame(frame);frame=requestAnimationFrame(check);});
video.addEventListener('pause',()=>cancelAnimationFrame(frame));
video.addEventListener('timeupdate',()=>{
 if(state.reached(phase,video.currentTime))showQuestion();
 caption();
 if(Date.now()-lastSave>1500){lastSave=Date.now();try{localStorage.setItem(cfg.storageKey,JSON.stringify({phase,time:state.clamp(phase,video.currentTime)}));}catch(_){}}
});
video.addEventListener('seeking',()=>{const limit=state.clamp(phase,video.currentTime);if(video.currentTime>limit+.03){video.pause();video.currentTime=limit;}if(state.reached(phase,video.currentTime))showQuestion();});
video.addEventListener('ended',()=>{if(phase==='intro'&&state.answers[state.gates[0].id]?.acknowledged){setClip('explanation',0,true);}else if(state.next())showQuestion();else finish();});
video.addEventListener('error',()=>note('视频暂时无法加载。可以阅读当前段讲稿，在相同思考点作答，或稍后重试播放。'));
document.addEventListener('visibilitychange',()=>{if(document.hidden)video.pause();});
form.addEventListener('submit',async event=>{
 event.preventDefault();if(busy)return;const gate=state.next(),choice=new FormData(form).get('choice');if(!gate||!choice){note('请先选择一个选项。');return;}
 busy=true;el('guided-submit').disabled=true;note('正在保存选择…');
 try{const result=await post(cfg.answerUrl,{checkpoint_id:gate.id,choice_id:choice,token});apply(result);showFeedback(result.answer);}
 catch(error){note(error.message);}finally{busy=false;el('guided-submit').disabled=false;}
});
el('guided-continue').addEventListener('click',async()=>{
 const pending=state.pending();if(!pending||busy)return;busy=true;el('guided-continue').disabled=true;
 try{const result=await post(cfg.continueUrl,{answer_id:pending.answer.id});apply(result);token=null;feedback.hidden=true;blocked=false;el('guided-favorite').hidden=true;
  if(pending.gate.phase==='intro'){setClip('explanation',0,true);}else{transcript();video.currentTime=pending.gate.at+.06;video.play().catch(()=>note('请点击播放继续推导。'));}
  note('反馈已保存，继续观察下一步推导。');
 }catch(error){note(error.message);}finally{busy=false;el('guided-continue').disabled=false;}
});
async function finish(){
 if(state.next()||completing)return;completing=true;video.pause();el('guided-favorite').hidden=true;
 try{apply(await post(cfg.completeUrl,{}));el('guided-finished').hidden=false;el('guided-next').href=cfg.nextUrl;note('本节讲解与思考记录已保存。是否独立掌握，还需通过练习验证。');}
 catch(error){note(error.message+' 可再次点击“完成本节”重试。');}finally{completing=false;}
}
el('guided-read').addEventListener('click',()=>{if(state.next()&&state.next().phase!==phase){setClip(state.next().phase,0);return;}if(state.next()){if(state.pending())showFeedback(state.pending().answer);else showQuestion();}else finish();});
el('guided-replay').addEventListener('click',()=>{if(blocked){note('请先提交当前选择并查看反馈，再回看讲解。');return;}setClip('intro',0,true);});
let start=state.start();try{const saved=JSON.parse(localStorage.getItem(cfg.storageKey)||'null');if(saved&&saved.phase===start.phase&&Number.isFinite(saved.time))start.time=Math.max(start.time,state.clamp(start.phase,saved.time));}catch(_){}
setClip(start.phase,start.time);if(state.complete)el('guided-finished').hidden=false;
})();
