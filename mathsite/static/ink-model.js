/* No DOM dependencies: coordinates/history are shared by every ink editor. */
(function(root){
'use strict';
const W=1000,H=720;
const MAX_H=H*20;
const clone=x=>JSON.parse(JSON.stringify(x));
const canonical=x=>JSON.stringify(x,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.keys(v).sort().reduce((o,k)=>(o[k]=v[k],o),{}):v);
const sameDraft=(a,b)=>canonical(a.document)===canonical(b.document)&&canonical(a.fields)===canonical(b.fields);
function valid(doc){
 if(!doc||doc.schema!==1||doc.width!==W||!Number.isInteger(doc.height)||doc.height<H||doc.height>MAX_H||!Array.isArray(doc.strokes)||doc.strokes.length>1500)return false;
 let count=0,ids=new Set();
 for(const s of doc.strokes){
  if(!s||typeof s.id!=='string'||!/^[a-zA-Z0-9_-]{1,64}$/.test(s.id)||ids.has(s.id)||!['pen','line'].includes(s.tool)||!['#18344d','#2563b8','#b34058'].includes(s.color)||!Number.isFinite(s.width)||s.width<1||s.width>12||!Array.isArray(s.points)||!s.points.length||s.points.length>12000||(s.tool==='line'&&s.points.length!==2))return false;
  ids.add(s.id);count+=s.points.length;if(count>40000)return false;
  if(s.points.some(p=>!Array.isArray(p)||p.length!==3||!p.every(Number.isFinite)||p[0]<0||p[0]>W||p[1]<0||p[1]>doc.height||p[2]<0||p[2]>1))return false;
 }
 return true;
}
function distance(p,a,b){const dx=b[0]-a[0],dy=b[1]-a[1],t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy||1)));return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy);}
function erase(strokes,p,r){return strokes.filter(s=>!s.points.some((a,i)=>distance(p,a,s.points[i+1]||a)<=r+s.width/2));}
function transform(width,height,zoom=1,offset=[0,0]){const fit=Math.min(width/W,height/H);return {scale:fit*zoom,x:(width-W*fit)/2+offset[0]*fit,y:(height-H*fit)/2+offset[1]*fit};}
function point(x,y,t,p=.5,height=H){return [Math.round(Math.max(0,Math.min(W,(x-t.x)/t.scale))*100)/100,Math.round(Math.max(0,Math.min(height,(y-t.y)/t.scale))*100)/100,Number.isFinite(p)&&p>0?Math.min(p,1):.5];}
// Extend only the lower edge. The viewport scale and every existing point stay fixed.
function grow(doc,minimum=doc.height+H){const next=Math.min(MAX_H,Math.ceil(minimum/H)*H);if(next<=doc.height)return false;doc.height=next;return true;}
class History{
 constructor(doc){this.doc=clone(doc);this.undoStack=[];this.redoStack=[];}
 commit(before){this.undoStack.push(before);if(this.undoStack.length>80)this.undoStack.shift();this.redoStack=[];}
 undo(){if(!this.undoStack.length)return false;this.redoStack.push(this.doc.strokes);this.doc.strokes=this.undoStack.pop();return true;}
 redo(){if(!this.redoStack.length)return false;this.undoStack.push(this.doc.strokes);this.doc.strokes=this.redoStack.pop();return true;}
}
root.InkModel={valid,erase,transform,point,grow,History,clone,sameDraft,W,H,MAX_H};
})(typeof window==='undefined'?globalThis:window);
