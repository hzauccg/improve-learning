(async()=>{'use strict';
// Existing server-rendered pages can outlive a static-asset deployment.
if(!window.CppQuestion)await import(new URL('cpp-question.js',document.currentScript.src).href);
for(const id of ['cpp-thinking-question','cpp-thinking-verdict','cpp-thinking-explanation']){
 const previous=document.getElementById(id);
 if(previous.tagName!=='DIV'){const block=document.createElement('div');for(const attr of previous.attributes)block.setAttribute(attr.name,attr.value);block.replaceChildren(...previous.childNodes);previous.replaceWith(block);}
}
const cfg=JSON.parse(document.getElementById('cpp-video-config').textContent),el=id=>document.getElementById(id),video=el('cpp-video'),status=el('cpp-player-status');
let state=cfg.state,beat=0,frame=0,textMode=false,working=false,lastSave=0,pending=null,finished=false,restored=false,lastGate=null,gateView=null;
const storageKey='cpp-video-pending:'+cfg.user+':'+cfg.id+':'+cfg.fingerprint,ns='http://www.w3.org/2000/svg';
const colors={blue:'#66cffa',gold:'#f5ce69',pink:'#f38db8',gray:'#8295aa'};
const random=()=>{const b=new Uint8Array(16);crypto.getRandomValues(b);return Array.from(b,n=>n.toString(16).padStart(2,'0')).join('');};
const gate=()=>state.gates.find(g=>!state.answers[String(g.index)]?.acknowledged);
const clock=n=>Math.floor(n/60)+':'+String(Math.floor(n%60)).padStart(2,'0');
function beatAt(time){let index=0;for(let i=0;i<cfg.timings.length;i++){if(cfg.timings[i].start>time+.025)break;index=i;}return index;}
function say(s){status.textContent=s;el('cpp-thinking-status').textContent=el('cpp-thinking').hidden?'':s;}
function hideGate(){el('cpp-play').disabled=false;el('cpp-thinking').hidden=true;el('cpp-thinking').closest('.cpp-stage').classList.remove('thinking-active');gateView=null;}
async function api(url,data){const controller=new AbortController(),t=setTimeout(()=>controller.abort(),15000);try{const response=await fetch(url,{method:data?'POST':'GET',headers:data?{'Content-Type':'application/json','X-CSRF-Token':cfg.csrf}:{},body:data?JSON.stringify({...data,fingerprint:cfg.fingerprint}):undefined,signal:controller.signal});if(response.redirected||response.status===401)throw Error('登录过期，请重新登录；已提交的预测和进度会保留。');let body;try{body=await response.json();}catch(_){throw Error('请求未完成，请刷新页面重试。');}if(!response.ok)throw Error(body.error||'课程状态已变化，请刷新后继续。');return body;}finally{clearTimeout(t);}}
function node(tag,attrs,text){const n=document.createElementNS(ns,tag);for(const[k,v]of Object.entries(attrs))n.setAttribute(k,v);if(text!==undefined)n.textContent=text;return n;}
function draw(){const b=cfg.beats[beat],f=b.frames[frame],svg=el('cpp-board');svg.replaceChildren();
 const codeView=el('cpp-code-view');codeView.hidden=!f.listing;svg.style.display=f.listing?'none':'';
 if(f.listing){
  el('cpp-listing-label').textContent=f.listing_label;el('cpp-listing').replaceChildren();
  f.listing.split('\n').forEach((line,i)=>{const row=document.createElement('span');row.className='cpp-code-line'+(f.active.includes(i+1)?' current':'');const number=document.createElement('span');number.className='cpp-line-number';number.textContent=i+1;number.setAttribute('aria-hidden','true');const code=document.createElement('code');code.textContent=line||' ';row.append(number,code);el('cpp-listing').append(row);});
  el('cpp-values').replaceChildren();for(const value of f.values){const p=document.createElement('p');p.textContent=value;el('cpp-values').append(p);}
  el('cpp-console').textContent=f.console;
 }
 if(!f.listing){
 const defs=node('defs',{}),marker=node('marker',{id:'cpp-arrow',markerWidth:8,markerHeight:8,refX:7,refY:3,orient:'auto'});marker.append(node('path',{d:'M0,0 L0,6 L8,3 z',fill:colors.gray}));defs.append(marker);svg.append(defs);
 const pos=n=>({x:n.x*9,y:n.y*5});
 for(const [edgeIndex,e] of f.edges.entries()){
 const a=f.nodes.find(n=>n.id===e.source),b=f.nodes.find(n=>n.id===e.target);if(!a||!b)continue;
 const u=pos(a),v=pos(b),dx=v.x-u.x,dy=v.y-u.y,len=Math.hypot(dx,dy)||1,ux=dx/len,uy=dy/len;
 if(e.source===e.target){const path=node('path',{d:`M${u.x+70},${u.y-38} C${u.x+135},${u.y-115} ${u.x+185},${u.y-25} ${u.x+104},${u.y-8}`,fill:'none',stroke:colors.gray,'stroke-width':2});if(e.directed!==false)path.setAttribute('marker-end','url(#cpp-arrow)');svg.append(path);svg.append(node('text',{x:u.x+110,y:u.y-85,fill:colors.gold,'font-size':16},e.label));continue;}
 const clearance=Math.min(104/Math.max(Math.abs(ux),.0001),42/Math.max(Math.abs(uy),.0001));
 const peers=f.edges.map((edge,index)=>({edge,index})).filter(({edge})=>(edge.source===e.source&&edge.target===e.target)||(edge.source===e.target&&edge.target===e.source));
 const bend=peers.length>1?(peers.findIndex(({index})=>index===edgeIndex)-(peers.length-1)/2)*60*(e.source<e.target?1:-1):0;
 const path=node('path',{d:`M${u.x+ux*clearance},${u.y+uy*clearance} Q${(u.x+v.x)/2-uy*bend},${(u.y+v.y)/2+ux*bend} ${v.x-ux*clearance},${v.y-uy*clearance}`,fill:'none',stroke:colors.gray,'stroke-width':2});
 if(e.directed!==false)path.setAttribute('marker-end','url(#cpp-arrow)');svg.append(path);
 if(e.label)svg.append(node('text',{x:(u.x+v.x)/2-uy*bend/2,y:(u.y+v.y)/2+ux*bend/2-12,fill:colors.gold,'font-size':18,'text-anchor':'middle'},e.label));
 }
 for(const n of f.nodes){const p=pos(n),group=node('g',{});group.append(node('rect',{x:p.x-100,y:p.y-38,width:200,height:76,rx:12,fill:'#10253b',stroke:colors[n.tone],'stroke-width':2}));const text=node('text',{x:p.x,y:p.y-5,fill:colors[n.tone],'font-size':22,'text-anchor':'middle'});const chars=Array.from(n.label);for(let i=0;i<chars.length;i+=9)text.append(node('tspan',{x:p.x,dy:i===0?0:27},chars.slice(i,i+9).join('')));group.append(text);svg.append(group);}
 }
 el('cpp-beat-title').textContent=b.title;el('cpp-frame-caption').textContent=f.caption;el('cpp-screen').textContent=b.screen;el('cpp-frame-count').textContent=`${frame+1} / ${b.frames.length}`;el('cpp-frame-prev').disabled=frame===0;el('cpp-frame-next').disabled=frame===b.frames.length-1;
}
function render(){el('cpp-current-title').textContent=cfg.beats[beat].title;el('cpp-current-narration').textContent=cfg.beats[beat].narration;el('cpp-beat-list').replaceChildren();cfg.beats.forEach((b,i)=>{const button=document.createElement('button');button.type='button';button.textContent=`${String(i+1).padStart(2,'0')} · ${b.title}${i>=state.unlocked?' · 待思考':''}`;button.disabled=i>=state.unlocked;button.className=i===beat?'active':'';button.onclick=()=>jump(i);el('cpp-beat-list').append(button);});el('cpp-beat-prev').disabled=beat===0;el('cpp-understand').hidden=state.unlocked<cfg.beats.length;draw();}
function jump(i){if(i<0)return;if(i>=cfg.beats.length){finish();return;}if(i>=state.unlocked){showGate();return;}beat=i;frame=0;video.currentTime=cfg.timings[i].start;hideGate();render();save();}
function showGate(){
 const g=gate();if(!g)return;
 video.pause();el('cpp-play').textContent='继续播放';
 const panel=el('cpp-thinking'),a=state.answers[String(g.index)],view=g.index+':'+(a?.id||'question');
 const changed=panel.hidden||gateView!==view;
 panel.hidden=false;el('cpp-play').disabled=true;panel.closest('.cpp-stage').classList.add('thinking-active');
 // timeupdate/seeking may repeat while paused. Keep focus, selection and scroll intact.
 if(!changed)return;
 gateView=view;CppQuestion.render(el('cpp-thinking-question'),g.question);
 window.QuestionFavorites?.mount(el('cpp-gate-favorite'),'cpp-gate',cfg.id+':'+cfg.fingerprint+':'+g.index);
 el('cpp-thinking-form').hidden=!!a;el('cpp-thinking-feedback').hidden=!a;
 if(a){
  CppQuestion.render(el('cpp-thinking-verdict'),(a.correct?'这次预测正确':'这次预测需要修正')+' · 你的选择：'+g.options[a.choice]);
  CppQuestion.render(el('cpp-thinking-explanation'),a.feedback);
 }else if(lastGate!==g.index){
  el('cpp-thinking-options').replaceChildren();
  g.options.forEach((o,i)=>{const label=document.createElement('label');label.className='option';const input=document.createElement('input');input.type='radio';input.name='choice';input.value=i;input.required=true;const content=document.createElement('div');CppQuestion.render(content,o);label.append(input,content);el('cpp-thinking-options').append(label);});
  lastGate=g.index;
 }
 panel.scrollTop=0;panel.focus({preventScroll:true});
 say(a?'预测已保存。阅读反馈后，点击继续讲解。':'讲解已暂停。请先提交自己的预测。');
}
async function save(){if(!restored)return;lastSave=Date.now();try{await api(cfg.progress_url,{position:video.currentTime});}catch(e){say(e.message);}}
async function finish(){if(gate()){showGate();return;}if(finished)return;try{state=await api(cfg.progress_url,{position:cfg.duration,complete:true});finished=state.complete;say('本节学习过程已保存。动画看完不等于已经掌握，请独立解释例子并完成练习。');el('cpp-understand').hidden=false;}catch(e){say(e.message);}}
video.addEventListener('loadedmetadata',()=>{if(!restored){video.currentTime=Math.min(state.position,cfg.duration);restored=true;sync();}});
function sync(){const time=video.currentTime,g=gate();if(g&&time>=g.at-.03){if(time>g.at+.05)video.currentTime=g.at;showGate();}const index=Math.min(state.unlocked-1,beatAt(time));const timing=cfg.timings[index],amount=Math.max(0,Math.min(.999,(time-timing.start)/(timing.end-timing.start))),fi=timing.frames?Math.max(0,timing.frames.filter(start=>start<=time+.025).length-1):Math.floor(amount*cfg.beats[index].frames.length);if(index!==beat||fi!==frame){beat=index;frame=fi;render();}el('cpp-seek').value=Math.min(time,state.limit);el('cpp-clock').textContent=clock(time)+' / '+clock(cfg.duration);if(Date.now()-lastSave>5000&&!video.paused)save();}
video.addEventListener('timeupdate',sync);video.addEventListener('seeking',()=>{if(video.currentTime>state.limit)video.currentTime=state.limit;sync();});video.addEventListener('ended',finish);video.addEventListener('pause',()=>{el('cpp-play').textContent='继续播放';save();});video.addEventListener('error',()=>{say('视频暂时无法播放，可以使用完整的逐步动画与文字讲解。');setText(true);});
async function play(){if(gate()&&video.currentTime>=state.limit-.03){showGate();return;}try{await video.play();el('cpp-play').textContent='暂停';}catch(_){say('请再点一次播放，或切换逐步图解。');}}
el('cpp-play').onclick=()=>video.paused?play():video.pause();el('cpp-speed').onchange=()=>video.playbackRate=Number(el('cpp-speed').value);el('cpp-seek').oninput=()=>{video.currentTime=Math.min(Number(el('cpp-seek').value),state.limit);sync();};
function setText(value){textMode=value;if(value){video.pause();restored=true;}el('cpp-visual').hidden=!value;video.hidden=value;el('cpp-play').hidden=value;el('cpp-text-mode').textContent=value?'切换视频讲解':'切换逐步图解';render();}
el('cpp-text-mode').onclick=()=>setText(!textMode);el('cpp-frame-prev').onclick=()=>{frame=Math.max(0,frame-1);draw();};el('cpp-frame-next').onclick=()=>{frame=Math.min(cfg.beats[beat].frames.length-1,frame+1);draw();};el('cpp-beat-prev').onclick=()=>jump(beat-1);el('cpp-beat-next').onclick=()=>{const g=gate();if(g&&beat===g.after){video.currentTime=g.at;showGate();}else jump(beat+1);};
el('cpp-thinking-form').onsubmit=async e=>{e.preventDefault();if(working)return;const g=gate(),selected=new FormData(e.target).get('choice');if(selected===null||!g)return;working=true;el('cpp-thinking-submit').disabled=true;try{pending=pending||{gate:g.index,choice:Number(selected),token:random()};try{sessionStorage.setItem(storageKey,JSON.stringify(pending));}catch(_){}state=await api(cfg.answer_url,pending);pending=null;try{sessionStorage.removeItem(storageKey);}catch(_){}showGate();}catch(error){say(error.message+' 再次提交会重试同一条作答。');}finally{working=false;el('cpp-thinking-submit').disabled=false;}};
el('cpp-thinking-continue').onclick=async()=>{const g=gate(),a=g&&state.answers[String(g.index)];if(!a||working)return;working=true;el('cpp-thinking-continue').disabled=true;try{state=await api(cfg.continue_url,{answer_id:a.id});hideGate();lastGate=null;jump(g.after+1);say('反馈已保存，继续推导。');if(!textMode)await play();}catch(e){say(e.message);}finally{working=false;el('cpp-thinking-continue').disabled=false;}};
async function copyCode(text){try{await navigator.clipboard.writeText(text);say('示例代码已复制。');}catch(_){const area=document.createElement('textarea');area.value=text;document.body.append(area);area.select();const ok=document.execCommand('copy');area.remove();say(ok?'示例代码已复制。':'请选中上方代码后手动复制。');}}
el('cpp-copy-example').onclick=()=>copyCode(JSON.parse(el('cpp-example').textContent));
for(const button of document.querySelectorAll('[data-copy-code]'))button.onclick=()=>copyCode(button.dataset.copyCode);
try{pending=JSON.parse(sessionStorage.getItem(storageKey));if(pending&&state.answers[String(pending.gate)]){pending=null;sessionStorage.removeItem(storageKey);}}catch(_){}
render();if(state.complete)say('这节已学过，可以回看任意步骤。');const waiting=gate();if(waiting&&state.answers[String(waiting.index)])showGate();document.addEventListener('visibilitychange',()=>{if(document.hidden){video.pause();save();}});window.addEventListener('online',async()=>{try{state=await api(cfg.state_url);render();}catch(e){say(e.message);}});
})();
