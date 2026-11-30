(function(){
'use strict';
const el=id=>document.getElementById(id),course=JSON.parse(el('video-course-data').textContent),assets=JSON.parse(el('video-media-data').textContent),key='guided-video:'+course.id+':'+course.fingerprint;
let saved=null,restoreMessage='',storageOK=true;
try{const raw=localStorage.getItem(key);if(raw)saved=JSON.parse(raw);}catch(e){restoreMessage='无法读取本机缓存；请使用导出功能保存答案。';storageOK=false;}
let model;
try{model=new window.PythagoreanVideoModel(course,course.fingerprint,saved);if(saved)restoreMessage='已恢复上次的答案和学习位置，点击播放继续。';}catch(e){model=new window.PythagoreanVideoModel(course,course.fingerprint);restoreMessage='上次记录无效，未载入；请保留已有导出文件。';}
const video=el('course-video');let objectURL=null,clipId='',lastPersist=0,loadToken=0;
function persist(){try{localStorage.setItem(key,JSON.stringify(model.state));storageOK=true;el('video-save-status').textContent='答案和进度已缓存于当前浏览器；建议导出学习记录作为备份。';}catch(e){storageOK=false;el('video-save-status').textContent='浏览器缓存不可用：答案目前仅在本页内，请在关闭页面前导出学习记录。';}}
function time(n){n=Math.max(0,Math.floor(n||0));return Math.floor(n/60)+':'+String(n%60).padStart(2,'0');}
function saveDraft(){if(model.state.phase==='question'){model.draft(el('checkpoint-answer').value,el('checkpoint-uncertain').checked);persist();}}
function paint(){
 const unit=model.unit(),phase=model.state.phase;
 el('video-unit-title').textContent=String(model.state.index+1).padStart(2,'0')+' / 12 · '+unit.title;
 el('video-phase').textContent={intro:'观察与提问',question:'已暂停 · 等待你的回答',explanation:'推导讲解',done:'本轮学习已完成'}[phase];
 el('checkpoint-panel').hidden=phase!=='question';el('video-done').hidden=phase!=='done';el('video-controls').hidden=['question','done'].includes(phase);el('video-replay').hidden=phase!=='question';
 el('video-progress').textContent=`已提交 ${Object.keys(model.state.answers).length} / ${course.units.length} 道思考题 · 已看完 ${model.state.finished.length} 幕讲解`;
 el('checkpoint-question').textContent=unit.question;el('checkpoint-hint').textContent=unit.hint;
 if(phase==='question'){
  const d=model.state.drafts[unit.id]||model.state.answers[unit.id]||{};el('checkpoint-answer').value=d.text||'';el('checkpoint-uncertain').checked=d.uncertain===true;el('checkpoint-hint').hidden=d.hintUsed!==true;el('checkpoint-hint-button').textContent=d.hintUsed?'提示已显示':'需要一点提示';
 }
 el('video-chapters').replaceChildren();course.units.forEach((u,i)=>{const b=document.createElement('button');b.type='button';b.textContent=`${String(i+1).padStart(2,'0')} ${u.title}${model.state.finished.includes(u.id)?' ✓':''}`;b.disabled=i>model.unlocked();b.setAttribute('aria-current',i===model.state.index?'step':'false');b.addEventListener('click',()=>{saveDraft();video.pause();model.choose(i);persist();render(false);});el('video-chapters').append(b);});
 const transcript=phase==='explanation'||phase==='done'?unit.explanation:unit.intro;el('video-transcript').replaceChildren();transcript.forEach(s=>{const p=document.createElement('p');p.textContent=s;el('video-transcript').append(p);});
}
function safePlay(){
 if(!['intro','explanation'].includes(model.state.phase))return;
 const token=loadToken;const result=video.play();if(result&&result.catch)result.catch(()=>{if(token===loadToken)el('video-message').textContent='浏览器尚未开始播放，请点击“播放”。';});
}
function loadClip(autoplay){
 const id=model.unit().id+'-'+model.state.phase;if(id===clipId){if(autoplay)safePlay();return;}
 const data=assets[id];clipId=id;loadToken++;const token=loadToken;video.pause();const previousURL=objectURL;
 el('video-error').hidden=true;el('video-play').disabled=false;el('video-seek').value=0;el('video-time').textContent='0:00';
 if(!data){showError();return;}
 if(data.url){objectURL=data.url;}else{const raw=atob(data.base64),bytes=new Uint8Array(raw.length);for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);objectURL=URL.createObjectURL(new Blob([bytes],{type:'video/mp4'}));}
 video.onloadedmetadata=()=>{if(token!==loadToken)return;video.currentTime=Math.min(model.state.positions[id]||0,Math.max(0,video.duration-.15));el('video-seek').max=video.duration;el('video-time').textContent=time(video.currentTime)+' / '+time(video.duration);if(autoplay)safePlay();};
 video.src=objectURL;video.load();if(previousURL)URL.revokeObjectURL(previousURL);
}
function render(autoplay){paint();if(['intro','explanation'].includes(model.state.phase))loadClip(autoplay);else{video.pause();el('video-play').textContent='播放';el('video-error').hidden=true;}}
function reachedEnd(){
 video.pause();if(!['intro','explanation'].includes(model.state.phase))return;
 model.state.positions[clipId]=0;const old=model.state.phase;model.end();persist();render(old==='explanation');
 if(model.state.phase==='question'){el('video-message').textContent='讲解已暂停。请先提交你的想法，也可以如实选择暂时不会。';el('checkpoint-answer').focus({preventScroll:true});}
 else if(model.state.phase==='done')el('video-message').textContent='12 道思考题已提交。请导出学习记录，再用独立试卷检验理解。';
 else el('video-message').textContent='进入下一幕；到思考点会再次暂停。';
}
function showError(){el('video-error').hidden=false;el('video-message').textContent='此段视频未能播放。可以重试，或阅读下方本段讲稿后继续。';el('video-fallback').textContent=model.state.phase==='intro'?'已阅读本段，进入思考题':'已阅读本段，进入下一幕';}
video.addEventListener('ended',reachedEnd);video.addEventListener('error',()=>{if(video.getAttribute('src'))showError();});
video.addEventListener('play',()=>{if(!['intro','explanation'].includes(model.state.phase)){video.pause();return;}el('video-play').textContent='暂停';});video.addEventListener('pause',()=>{el('video-play').textContent='播放';});
video.addEventListener('timeupdate',()=>{if(['intro','explanation'].includes(model.state.phase)&&Number.isFinite(video.duration)){el('video-seek').value=video.currentTime;el('video-time').textContent=time(video.currentTime)+' / '+time(video.duration);model.state.positions[clipId]=video.currentTime;if(Date.now()-lastPersist>5000){persist();lastPersist=Date.now();}}});
el('video-play').addEventListener('click',()=>{if(video.paused)safePlay();else video.pause();});el('video-seek').addEventListener('input',()=>{if(['intro','explanation'].includes(model.state.phase)&&Number.isFinite(video.duration))video.currentTime=Math.min(Number(el('video-seek').value),video.duration);});
el('video-rate').addEventListener('change',()=>video.playbackRate=Number(el('video-rate').value));el('video-mute').addEventListener('click',()=>{video.muted=!video.muted;el('video-mute').textContent=video.muted?'开启声音':'静音';el('video-mute').setAttribute('aria-pressed',String(video.muted));});
el('checkpoint-form').addEventListener('submit',e=>{e.preventDefault();try{saveDraft();model.submit(el('checkpoint-answer').value,el('checkpoint-uncertain').checked);el('checkpoint-error').textContent='';el('video-message').textContent='答案已记录。现在将你的思路与讲解核对；本页不自动判断自由回答是否正确。';persist();render(true);}catch(err){el('checkpoint-error').textContent=err.message;}});
el('checkpoint-answer').addEventListener('input',saveDraft);el('checkpoint-uncertain').addEventListener('change',saveDraft);
el('checkpoint-hint-button').addEventListener('click',()=>{saveDraft();model.hint();el('checkpoint-hint').hidden=false;el('checkpoint-hint-button').textContent='提示已显示';persist();});
el('video-replay').addEventListener('click',()=>{saveDraft();model.state.phase='intro';model.state.positions[model.unit().id+'-intro']=0;clipId='';persist();render(true);});
el('video-retry').addEventListener('click',()=>{clipId='';render(true);});el('video-fallback').addEventListener('click',()=>{model.state.history.push({unitId:model.unit().id,phase:model.state.phase,event:'transcript-fallback',at:new Date().toISOString()});reachedEnd();});
function download(){saveDraft();const record=model.export(),json=JSON.stringify(record,null,2);el('video-backup-text').value=json;try{const url=URL.createObjectURL(new Blob([json],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download='勾股定理_视频学习_'+record.attemptId+'_'+new Date().toISOString().replace(/[:.]/g,'-')+'.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);el('video-message').textContent='已请求下载学习记录，请核对下载目录；若没有文件，可复制备份文本保存。';}catch(e){el('video-backup').hidden=false;el('video-message').textContent='下载未能发起，请复制下方完整 JSON 备份。';}}
el('video-export').addEventListener('click',download);el('video-show-backup').addEventListener('click',()=>{saveDraft();el('video-backup-text').value=JSON.stringify(model.export(),null,2);el('video-backup').hidden=!el('video-backup').hidden;});
window.addEventListener('pagehide',()=>{video.pause();persist();});window.addEventListener('beforeunload',e=>{if(!storageOK&&Object.keys(model.state.answers).length){e.preventDefault();e.returnValue='';}});
el('video-message').textContent=restoreMessage||'点击播放开始。到达思考点后，视频会暂停，提交回答后继续。';render(false);
})();
