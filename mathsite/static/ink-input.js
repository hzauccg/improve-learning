/* Pointer lifecycle shared by the canvas and deterministic regression tests. */
(function(global){
'use strict';
function attach(options){
 const {canvas,windowTarget,documentTarget}=options,now=options.now||Date.now;
 let owner=null,touches=new Map(),lastPen=-Infinity,pan=false;
 const bindings=[];
 const listen=(target,type,handler,extra={})=>{const opts={passive:false,...extra};target.addEventListener(type,handler,opts);bindings.push(()=>target.removeEventListener(type,handler,opts));};
 const prevent=e=>{if(e.cancelable!==false)e.preventDefault();};
 function capture(id){try{canvas.setPointerCapture(id);}catch(_){/* Window listeners still receive the stroke. */}}
 function release(id){try{if(canvas.hasPointerCapture(id))canvas.releasePointerCapture(id);}catch(_){} }
 function end(cancel=false){if(!owner)return;const previous=owner;owner=null;options.finish(cancel);release(previous.id);}
 function reset(){end();const ids=[...touches.keys()];touches.clear();pan=false;options.gesture([],true);ids.forEach(release);}
 function down(e){
  if(!options.enabled()||e.button>0)return;
  if(e.pointerType==='touch'){
   if(owner?.type==='pen'||now()-lastPen<700||e.width>45||e.height>45){prevent(e);return;}
   // A fresh down for an existing ID means its prior up/cancel was missed.
   if(touches.has(e.pointerId)||(e.isPrimary&&touches.size)){end();touches.clear();pan=false;}
   touches.set(e.pointerId,[e.clientX,e.clientY]);capture(e.pointerId);prevent(e);
   if(options.mode()==='pen'||touches.size>1){end(true);pan=true;options.gesture([...touches.values()],true);return;}
   pan=false;options.gesture([],true);
  }else{
   // Pen/mouse always recover from a stale owner; pen takes precedence over a finger.
   end();const ids=[...touches.keys()];touches.clear();pan=false;options.gesture([],true);ids.forEach(release);
   if(e.pointerType==='pen')lastPen=now();
   prevent(e);capture(e.pointerId);
  }
  if(owner)end();
  owner={id:e.pointerId,type:e.pointerType};options.start(e);
 }
 function move(e){
  if(e.pointerType==='pen')lastPen=now();
  if(owner?.id===e.pointerId){
   // Contact ends on up/cancel, not on buttons/pressure samples. Some input
   // paths report zero while dragging; treating that as a lift drops the stroke.
   prevent(e);options.move(e);return;
  }
  if(pan&&touches.has(e.pointerId)){
   prevent(e);touches.set(e.pointerId,[e.clientX,e.clientY]);options.gesture([...touches.values()],false);
  }
 }
 function up(e){
  if(owner?.id===e.pointerId){
   prevent(e);if(e.type==='pointerup')options.move(e);end();
  }
  if(e.pointerType==='pen')lastPen=now();
  if(touches.delete(e.pointerId)){
   pan=touches.size>0;options.gesture([...touches.values()],true);release(e.pointerId);
  }
 }
 listen(canvas,'pointerdown',down);
 // On iPad, touch-action and pointer preventDefault alone may not stop Scribble
 // from swallowing the next Pencil contact. Cancel the native touchmove on this
 // canvas only; leave touchstart alone (cancelling it can block input in WebKit).
 // Pointer Events remain the sole source of strokes, so there is no double ink.
 // https://github.com/flutter/flutter/issues/172865
 listen(canvas,'touchmove',e=>{if(options.enabled())prevent(e);},{capture:true});
 // Capture loss is not a pen lift. Window listeners keep receiving moves/up.
 // Do not recapture on loss: another element may have intentionally taken capture.
 listen(windowTarget,'pointermove',move,{capture:true});
 listen(windowTarget,'pointerup',up,{capture:true});
 listen(windowTarget,'pointercancel',up,{capture:true});
 listen(windowTarget,'blur',reset);
 listen(windowTarget,'pagehide',reset);
 listen(windowTarget,'pageshow',reset);
 listen(documentTarget,'visibilitychange',()=>{if(documentTarget.hidden)reset();});
 return {reset,dispose(){reset();bindings.forEach(remove=>remove());}};
}
global.InkInput={attach};
})(typeof window==='undefined'?globalThis:window);
