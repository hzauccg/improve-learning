// Exercise the actual editor with a viewport-sized canvas, persisted drafts and
// deterministic pen coordinates. No browser, compiler or external requests.
load('mathsite/static/ink-model.js');
function assert(ok,message){if(!ok)throw Error(message);}
class Element{
 constructor(value=''){this.value=value;this.listeners={};this.attrs={};this.children=[];this.dataset={};this.hidden=false;this.classList={toggle(){},contains(){return false;}};}
 addEventListener(type,fn){this.listeners[type]=fn;}
 setAttribute(k,v){this.attrs[k]=v;} getAttribute(k){return this.attrs[k]??null;} removeAttribute(k){delete this.attrs[k];}
 append(...nodes){this.children.push(...nodes);} before(){} replaceChildren(...nodes){this.children=nodes;}
}
const original={schema:1,width:1000,height:720,grid:true,strokes:[{id:'original',tool:'line',color:'#18344d',width:3,points:[[100,100,.5],[200,200,.5]]}]};
let stored={document:InkModel.clone(original),fields:{reasoning:'原有草稿'},version:0},nextToken=0;
const local=new Map(),requests=[];
async function setup(){
 const cfg={user_id:1,context:'practice:test:H01',id:1,...InkModel.clone(stored),url:'/ink/workspaces/1',background:{elements:[{type:'path',points:[[180,120],[780,370]]}]}};
 const buttons={},nodes={},form=new Element(),canvas=new Element(),root=new Element();
 const answer=new Element();answer.name='reasoning';answer.type='textarea';form.elements=[answer];
 let bounds={left:0,top:0,width:1000,height:720},callbacks=[],inputOptions;
 const context=new Proxy({},{get:()=>()=>{}});
 canvas.getContext=()=>context;canvas.getBoundingClientRect=()=>bounds;
 root.querySelector=s=>buttons[s]||(buttons[s]=new Element());root.querySelectorAll=()=>[];
 const button=name=>root.querySelector(`[data-ink="${name}"]`);
 button('color').value='#18344d';button('width').value='3.5';
 Object.assign(nodes,{'ink-editor':root,'ink-canvas':canvas,'ink-config':{textContent:JSON.stringify(cfg)},'test-form':form});
 for(const id of ['ink-document','ink-token','ink-version','ink-status','ink-conflict'])nodes[id]=new Element();
 nodes['ink-document'].setAttribute('form','test-form');
 globalThis.window={InkModel,devicePixelRatio:2,InkInput:{attach:options=>{inputOptions=options;return {reset(){}};}},addEventListener(){}};
 globalThis.document={getElementById:id=>nodes[id],createElement:()=>new Element(),addEventListener(){},body:{style:{}}};
 globalThis.navigator={maxTouchPoints:0,onLine:false};
 globalThis.crypto={getRandomValues:bytes=>bytes.fill(++nextToken)};
 globalThis.localStorage={setItem:(k,v)=>local.set(k,v),getItem:k=>local.get(k),removeItem:k=>local.delete(k)};
 globalThis.indexedDB={open(){throw Error('cache unavailable');}};
 globalThis.ResizeObserver=class{observe(){}};
 globalThis.requestAnimationFrame=fn=>{callbacks.push(fn);return callbacks.length;};
 globalThis.setTimeout=()=>1;globalThis.clearTimeout=()=>{};
 globalThis.AbortController=class{constructor(){this.signal={};}abort(){}};
 globalThis.fetch=async(url,options)=>{
  const data=JSON.parse(options.body);requests.push(data);
  assert(data.version===stored.version,'sync retains optimistic version checks');
  assert(InkModel.valid(data.document),'only valid extended documents are saved');
  stored={document:data.document,fields:data.fields,version:stored.version+1};
  return {ok:true,status:200,json:async()=>InkModel.clone(stored)};
 };
 load('mathsite/static/ink.js');
 const flush=async()=>{for(let i=0;i<20;i++)await Promise.resolve();while(callbacks.length){const pending=callbacks;callbacks=[];pending.forEach(fn=>fn());}};
 await flush();
 const capture=()=>window.MathInk.capture().document;
 const stroke=(x,y)=>{inputOptions.start({clientX:x,clientY:y,pressure:.5});inputOptions.move({clientX:x+20,clientY:y+10,pressure:.5});inputOptions.finish();};
 return {button,canvas,capture,stroke,flush,answer,inputOptions,resize:r=>{bounds={...bounds,...r};button('reset').onclick();}};
}
(async()=>{
 let editor=await setup();
 assert(editor.inputOptions.enabled(),'editor recovered old paper');
 assert(editor.capture().height===720,'old paper is not silently rewritten on load');
 const originalPoints=JSON.stringify(editor.capture().strokes[0]);
 editor.stroke(300,650);await editor.flush();
 let doc=editor.capture();
 assert(doc.height===1440,'writing near bottom automatically adds blank space');
 assert(doc.strokes[1].points[0][1]===650,'auto growth never moves the triggering stroke');
 assert(JSON.stringify(doc.strokes[0])===originalPoints,'existing diagram ink keeps exact coordinates');
 assert(editor.canvas.width===2000&&editor.canvas.height===1440,'bitmap is sized to viewport, not the growing document');
 assert(editor.button('paper-size').textContent.includes('/ 2 段'),'space indicator announces extended paper');
 assert([...local.values()].some(value=>JSON.parse(value).document.height===1440),'offline cache includes paper height');
 editor.button('page-down').onclick();editor.stroke(300,500);await editor.flush();
 assert(editor.capture().strokes.at(-1).points[0][1]>720,'lower paper can be reached and written on');
 const lower=JSON.stringify(editor.capture().strokes.at(-1));
 editor.button('undo').onclick();editor.button('redo').onclick();await editor.flush();
 assert(JSON.stringify(editor.capture().strokes.at(-1))===lower,'undo and redo retain lower-page coordinates');
 editor.button('clear').onclick();assert(editor.capture().strokes.length===0,'clear removes student ink');
 editor.button('undo').onclick();assert(editor.capture().strokes.length===3,'undo clear recovers all sections');
 editor.button('add-space').onclick();await editor.flush();
 assert(editor.capture().height===2160,'manual extension adds space even before reaching bottom');
 editor.stroke(300,300);await editor.flush();
 assert(editor.capture().strokes.at(-1).points[0][1]>1440,'manual extension opens the new space');
 assert(editor.canvas.height===1440,'long paper still uses a viewport-sized bitmap');
 const beforeReload=JSON.stringify(editor.capture());
 // The new document is recoverable offline even when the server still has 720px.
 editor=await setup();assert(JSON.stringify(editor.capture())===beforeReload,'offline refresh restores full extended draft');
 navigator.onLine=true;assert(await editor.button('sync').onclick(),'extended paper synchronizes successfully');
 assert(stored.document.height===2160&&requests.length===1,'server receives one complete extended draft');
 local.clear();editor=await setup();
 assert(JSON.stringify(editor.capture())===beforeReload,'server restoration includes bottom strokes');
 editor.resize({width:500,height:360});await editor.flush();
 editor.button('position').oninput({target:{value:'1500'}});editor.stroke(100,100);await editor.flush();
 doc=editor.capture();assert(doc.strokes.at(-1).points[0][0]===200&&doc.strokes.at(-1).points[0][1]===1640,'resize and position slider preserve document coordinates');
 editor.button('zoom-in').onclick();await editor.flush();
 assert(InkModel.valid(editor.capture()),'zoom does not change persisted geometry');
 let prevented=false;editor.canvas.listeners.wheel({deltaY:100,deltaMode:0,preventDefault(){prevented=true;}});await editor.flush();
 assert(prevented,'wheel scrolls extended paper');
 // A replacement with a shorter server draft must not leave the viewport beyond its end.
 stored={document:InkModel.clone(original),fields:{},version:stored.version+1};local.clear();editor=await setup();
 for(let i=0;i<25;i++)editor.button('add-space').onclick();await editor.flush();
 assert(editor.capture().height===InkModel.MAX_H&&editor.button('add-space').disabled,'space growth is bounded with a visible disabled control');
 print('PASS: automatic/manual extension, stable pen coordinates, lower-page navigation, viewport rendering, undo/redo, offline/server recovery, resize/zoom and growth limit');
})().catch(error=>{print('FAIL: '+error.message+'\n'+error.stack);quit(1);});
