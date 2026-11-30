load('mathsite/static/ink-input.js');
function assert(condition,message){if(!condition)throw Error(message);}
class Target{
 constructor(){this.listeners={};this.listenerOptions={};this.captured=new Set();this.failCapture=false;}
 addEventListener(type,fn,options){(this.listeners[type]||=[]).push(fn);this.listenerOptions[type]=options;}
 removeEventListener(type,fn){this.listeners[type]=(this.listeners[type]||[]).filter(f=>f!==fn);}
 dispatch(type,data={}){const event={type,pointerId:1,pointerType:'pen',button:0,buttons:1,clientX:10,clientY:20,width:1,height:1,cancelable:true,preventDefault(){this.prevented=true;},...data};for(const fn of this.listeners[type]||[])fn(event);return event;}
 setPointerCapture(id){if(this.failCapture)throw Error('NotFoundError');this.captured.add(id);}
 hasPointerCapture(id){return this.captured.has(id);}
 releasePointerCapture(id){this.captured.delete(id);this.dispatch('lostpointercapture',{pointerId:id,buttons:0});}
}
function setup(mode='pen'){
 const canvas=new Target(),win=new Target(),doc=new Target(),strokes=[];let active=null,clock=1000,moves=0,gestures=0,cancelled=0;
 const session=InkInput.attach({canvas,windowTarget:win,documentTarget:doc,enabled:()=>true,mode:()=>mode,now:()=>clock,
  start:e=>{assert(!active,'only one stroke owner');active=[[e.clientX,e.clientY]];},
  move:e=>{assert(active,'move has an owner');active.push([e.clientX,e.clientY]);moves++;},
  finish:cancel=>{assert(active,'a stroke commits only once');if(cancel)cancelled++;else strokes.push(active);active=null;},
  gesture:(points,rebase)=>{if(points.length&&!rebase)gestures++;}});
 return {canvas,win,doc,strokes,session,tick:()=>{clock+=1000;},get active(){return active;},get moves(){return moves;},get gestures(){return gestures;},get cancelled(){return cancelled;}};
}
// Regression: a lost pointerup used to leave active set and reject every new down.
for(const id of [1,7]){
 const s=setup();s.canvas.dispatch('pointerdown');s.win.dispatch('pointermove');
 s.canvas.dispatch('pointerdown',{pointerId:id});
 s.win.dispatch('pointerup',{pointerId:id,buttons:0,clientX:80,clientY:90});
 assert(s.strokes.length===2&&!s.active,'fresh down recovers from missing up, including reused IDs');
 assert(s.strokes[1].at(-1)[0]===80,'final pointerup position is kept');
}
// Capture failure/loss must not stop ink or lose an up outside the canvas.
for(const failing of [false,true]){
 const s=setup();s.canvas.failCapture=failing;s.canvas.dispatch('pointerdown');
 s.canvas.dispatch('lostpointercapture',{buttons:0});
 s.win.dispatch('pointermove',{clientX:1200});s.win.dispatch('pointerup',{buttons:0,clientX:1201});
 assert(s.strokes.length===1&&s.strokes[0].length===3,'window receives a complete stroke after capture loss/failure');
 s.canvas.dispatch('pointerdown');s.win.dispatch('pointerup',{buttons:0});assert(s.strokes.length===2,'next stroke works without refresh');
}
// Palm contact must not terminate or pan an in-progress pen stroke.
{
 const s=setup();s.canvas.dispatch('pointerdown');
 const palm=s.canvas.dispatch('pointerdown',{pointerId:2,pointerType:'touch',width:60});
 s.win.dispatch('pointermove',{pointerId:2,pointerType:'touch'});s.win.dispatch('pointerup',{pointerId:2,pointerType:'touch',buttons:0});
 s.win.dispatch('pointermove');s.win.dispatch('pointerup',{buttons:0});
 assert(palm.prevented&&s.strokes.length===1&&s.gestures===0,'palm cannot steal pen ownership');
}
// A resting finger must not prevent the pen from starting.
{
 const s=setup('all');s.canvas.dispatch('pointerdown',{pointerId:2,pointerType:'touch',isPrimary:true});
 s.canvas.dispatch('pointerdown');s.win.dispatch('pointermove');s.win.dispatch('pointerup',{buttons:0});
 assert(s.strokes.length===2,'pen takes over an active finger without getting stuck');
}
// Real two-finger navigation remains usable and never creates an accidental line.
{
 const s=setup('all');s.canvas.dispatch('pointerdown',{pointerId:2,pointerType:'touch',isPrimary:true});
 s.canvas.dispatch('pointerdown',{pointerId:3,pointerType:'touch',isPrimary:false});
 s.win.dispatch('pointermove',{pointerId:3,pointerType:'touch'});
 for(const id of [2,3])s.win.dispatch('pointerup',{pointerId:id,pointerType:'touch',buttons:0});
 s.canvas.dispatch('pointerdown');s.win.dispatch('pointerup',{buttons:0});
 assert(s.cancelled===1&&s.gestures===1&&s.strokes.length===1,'two fingers pan then pen can write');
}
// A new primary touch recovers stale touch state rather than entering permanent pan.
{
 const s=setup('all');s.canvas.dispatch('pointerdown',{pointerId:2,pointerType:'touch',isPrimary:true});
 s.canvas.dispatch('pointerdown',{pointerId:3,pointerType:'touch',isPrimary:true});
 s.win.dispatch('pointerup',{pointerId:3,pointerType:'touch',buttons:0});
 assert(s.strokes.length===2&&s.cancelled===0,'fresh primary finger recovers missing touch end');
}
for(const interruption of ['pointercancel','blur','pagehide','visibilitychange']){
 const s=setup();s.canvas.dispatch('pointerdown');s.win.dispatch('pointermove');
 if(interruption==='visibilitychange'){s.doc.hidden=true;s.doc.dispatch(interruption);s.doc.hidden=false;}
 else s.win.dispatch(interruption,{buttons:0,clientX:0,clientY:0});
 assert(s.strokes.length===1&&s.strokes[0].length===2,'interruption preserves partial stroke without fake final coordinates');
 s.canvas.dispatch('pointerdown');s.win.dispatch('pointerup',{buttons:0});
 assert(s.strokes.length===2,'writing resumes after '+interruption);
}
// Safari's parallel touch stream must be cancelled locally to keep Scribble from
// intercepting re-contact, but must never create a second copy of the pen stroke.
{
 const s=setup();
 assert(s.canvas.listenerOptions.touchmove.passive===false&&s.canvas.listenerOptions.touchmove.capture===true,'canvas touch guard can cancel native gestures');
 assert(!s.canvas.listeners.touchstart&&!s.win.listeners.touchmove&&!s.doc.listeners.touchmove,'do not cancel touchstart or page-wide touch scrolling');
 for(let stroke=0;stroke<30;stroke++){
  s.canvas.dispatch('pointerdown');
  assert(!s.canvas.dispatch('touchstart').prevented,'leave native touchstart alone');
  for(let step=0;step<3;step++){
   assert(s.canvas.dispatch('touchmove').prevented,'canvas touchmove blocks Scribble interception');
   s.win.dispatch('pointermove',{clientX:20+step*10});
  }
  s.win.dispatch('pointerup',{buttons:0,clientX:60});
  s.canvas.dispatch('touchend');s.canvas.dispatch('lostpointercapture');
  assert(!s.active&&s.strokes.length===stroke+1,'each lift and re-contact yields exactly one stroke');
 }
 assert(s.strokes.every(stroke=>stroke.length===5),'repeated strokes keep every sample');
 assert(!s.canvas.dispatch('touchmove',{cancelable:false}).prevented,'noncancelable events do not throw');
 s.session.dispose();assert(!s.canvas.dispatch('touchmove').prevented,'dispose removes touch guard');
}
for(const pointerType of ['pen','mouse']){
 const s=setup();s.canvas.dispatch('pointerdown',{pointerType});
 s.win.dispatch('pointermove',{pointerType,buttons:0,pressure:.4,clientX:30});
 s.win.dispatch('pointermove',{pointerType,buttons:0,pressure:0,clientX:60});
 assert(s.active&&s.active.length===3,'zero button/pressure samples must not end a contact');
 s.win.dispatch('pointerup',{pointerType,buttons:0,clientX:80});
 assert(s.strokes.length===1&&s.strokes[0].length===4,'whole stroke survives until explicit up');
 s.session.dispose();s.canvas.dispatch('pointerdown');assert(!s.active,'dispose removes listeners');
}
print('PASS: missing up, capture loss/failure, outside release, palm rejection, finger/pen handoff, gestures and interruption recovery');
