/* Speech is an editable draft, never an automatically submitted chat turn. */
(function(){
'use strict';
window.AssistantVoice={attach({getConfig,input,onChange,onBusy,isBlocked}){
 const el=id=>document.getElementById(id),record=el('ai-record'),upload=el('ai-audio-upload'),file=el('ai-audio-file');
 const cancelButton=el('ai-voice-cancel'),retry=el('ai-voice-retry'),status=el('ai-voice-status'),overflow=el('ai-voice-overflow'),result=el('ai-voice-text');
 const supported=Boolean(window.isSecureContext&&navigator.mediaDevices?.getUserMedia&&window.MediaRecorder);
 const limit=4*1024*1024;
 let phase='idle',epoch=0,stream=null,recorder=null,timer=null,permissionTimer=null,controller=null,saved=null;
 const busy=()=>['permission','recording','stopping','transcribing'].includes(phase);
 function say(text){status.textContent=text;}
 function update(){
  record.disabled=isBlocked()||['permission','stopping','transcribing'].includes(phase);
  record.textContent=phase==='recording'?'结束并转成文字':supported?'语音输入':'键盘听写';
  record.setAttribute('aria-pressed',String(phase==='recording'));
  upload.disabled=isBlocked()||busy();retry.hidden=phase!=='failed'||!saved;retry.disabled=isBlocked();
  cancelButton.hidden=phase==='idle';onBusy();
 }
 function release(){clearInterval(timer);clearTimeout(permissionTimer);timer=null;permissionTimer=null;stream?.getTracks().forEach(track=>track.stop());stream=null;}
 function cancel(note='已取消语音输入，已有文字保留。'){
  epoch++;controller?.abort();controller=null;
  if(recorder&&recorder.state!=='inactive'){try{recorder.stop();}catch(_){}}
  recorder=null;release();saved=null;phase='idle';overflow.hidden=true;result.value='';file.value='';say(note);update();
 }
 function insert(text){
  const joined=input.value+(input.value&&text?'\n':'')+text;
  if(joined.length>input.maxLength){
   result.value=text;overflow.hidden=false;phase='review';say('合并后超过 4000 字，请精简问题或转写结果，再添加。');update();return;
  }
  input.value=joined;onChange();saved=null;phase='idle';overflow.hidden=true;result.value='';update();
  say('已转成文字，请核对公式和变量名，再点击发送。');input.focus();
 }
 async function transcribe(){
  if(!saved||isBlocked())return;
  const id=++epoch,context=getConfig(),audio=saved;
  phase='transcribing';say('正在转成文字…你可以继续编辑原有问题。');update();
  const abort=new AbortController();controller=abort;
  const timeout=setTimeout(()=>abort.abort(),65000);
  const body=new FormData();body.append('csrf',context.csrf);body.append('context',context.token);body.append('audio',audio.blob,audio.name);
  try{
   const response=await fetch(context.transcribe_url,{method:'POST',body,signal:abort.signal});
   if(response.redirected||response.status===401)throw Error('登录已过期，请重新登录后再转写。');
   let data;try{data=await response.json();}catch(_){throw Error('页面已过期或录音过大，请刷新后重试（文件最多 4 MB）。');}
   if(!response.ok)throw Error(data.error||'语音转写未完成，请稍后重试。');
   if(typeof data.text!=='string'||!data.text.trim())throw Error('没有识别到内容，请重新录音。');
   if(id===epoch&&context.token===getConfig().token)insert(data.text.trim());
  }catch(error){
   if(id===epoch){phase='failed';say(error.name==='AbortError'?'转写等待超时，录音仍保留在当前窗口，可重试。':error.message);update();}
  }finally{clearTimeout(timeout);if(id===epoch)controller=null;}
 }
 function finish(){
  if(phase!=='recording')return;
  phase='stopping';clearInterval(timer);say('正在整理录音…');update();
  try{recorder.stop();}catch(_){cancel('录音已中断，请重试或上传录音文件。');}
  release();
 }
 async function start(){
  if(isBlocked()||busy())return;
  if(!supported){input.focus();say('请点屏幕键盘上的麦克风进行听写；也可以在“语音备忘录”录好后保存到文件，再点“上传录音”。');return;}
  cancel('');const id=epoch;phase='permission';say('请允许使用麦克风，准备好后开始说话。');update();
  permissionTimer=setTimeout(()=>{if(id===epoch)cancel('尚未获得麦克风权限。请检查浏览器权限后重试，或上传录音。');},20000);
  try{
   const acquired=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true},video:false});
   if(id!==epoch){acquired.getTracks().forEach(track=>track.stop());return;}
   clearTimeout(permissionTimer);stream=acquired;
   const mime=['audio/mp4','audio/webm;codecs=opus','audio/webm','audio/ogg;codecs=opus'].find(type=>MediaRecorder.isTypeSupported(type));
   const current=new MediaRecorder(stream,mime?{mimeType:mime,audioBitsPerSecond:64000}:{});recorder=current;
   const chunks=[];let bytes=0;
   current.ondataavailable=event=>{
    if(id!==epoch||!event.data.size)return;chunks.push(event.data);bytes+=event.data.size;
    if(bytes>limit)cancel('录音超过 4 MB，请分成更短的问题重新录制。');
   };
   current.onerror=()=>{if(id===epoch)cancel('录音被中断，请重试或上传录音文件。');};
   current.onstop=()=>{
    if(id!==epoch)return;release();recorder=null;
    const type=current.mimeType||chunks[0]?.type||'audio/mp4';
    const blob=new Blob(chunks,{type});
    if(!blob.size){cancel('没有录到声音，请重新录音。');return;}
    saved={blob,name:'question.'+(type.includes('mp4')?'mp4':type.includes('ogg')?'ogg':'webm')};transcribe();
   };
   for(const track of stream.getTracks())track.onended=()=>{if(id===epoch&&phase==='recording')finish();};
   current.start(1000);phase='recording';update();const started=Date.now();
   const tick=()=>{const seconds=Math.floor((Date.now()-started)/1000);say(`正在录音 ${seconds} / 60 秒 · 说完点“结束并转成文字”`);if(seconds>=60)finish();};
   tick();timer=setInterval(tick,250);
  }catch(error){if(id===epoch)cancel(error.name==='NotAllowedError'?'麦克风权限未开启。请允许麦克风，或改用键盘听写、上传录音。':'无法使用麦克风，请检查设备或上传录音。');}
 }
 record.onclick=()=>phase==='recording'?finish():start();cancelButton.onclick=()=>cancel();retry.onclick=transcribe;
 upload.onclick=()=>{file.value='';file.click();};
 file.onchange=()=>{
  const selected=file.files?.[0];if(!selected||isBlocked()||busy())return;
  cancel('');if(selected.size>limit||!selected.size){say('请选择非空、且不超过 4 MB 的录音文件。');return;}
  saved={blob:selected,name:selected.name};transcribe();
 };
 el('ai-voice-insert').onclick=()=>{if(!isBlocked()&&!busy())insert(result.value.trim());};
 window.addEventListener('pagehide',()=>cancel(''));
 document.addEventListener('visibilitychange',()=>{if(document.hidden&&['permission','recording','stopping'].includes(phase))cancel('离开页面后录音已停止，请回到页面重新录制。');});
 if(!supported)el('ai-voice-help').textContent='当前浏览器或网址不能直接录音。可用键盘麦克风听写，或上传 4 MB 内的录音交由 OpenAI 转写。核对后再发送；本站不长期保存原始录音。';
 update();return {busy,cancel,update};
}};
})();
