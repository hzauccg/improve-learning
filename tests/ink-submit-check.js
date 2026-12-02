// Execute the real editor submit handler without a browser. Pointer/rendering
// have separate tests; here the boundary is the form, HTTP request and redirect.
load('mathsite/static/ink-model.js');
function assert(ok,message){if(!ok)throw Error(message);}
class Element{
 constructor(value=''){this.value=value;this.listeners={};this.attrs={};this.children=[];this.hidden=false;this.classList={toggle(){}};}
 addEventListener(type,fn){this.listeners[type]=fn;}
 setAttribute(name,value){this.attrs[name]=value;}
 getAttribute(name){return this.attrs[name]??null;}
 removeAttribute(name){delete this.attrs[name];}
 append(node){this.children.push(node);}
 before(){}
 replaceChildren(...nodes){this.children=nodes;}
}
async function check({action=null,override=null,ok=true,cache='unavailable',offlineDraft=false}={}){
 const doc={schema:1,width:1000,height:720,grid:true,strokes:[{id:'saved_ink',tool:'pen',color:'#18344d',width:3.5,points:[[10,20,.5],[30,40,.5]]}]};
 const cfg={user_id:1,context:'lesson:test',id:'s02',document:doc,version:0,fields:{answer:'TEST_ONLY'},url:'/ink/workspaces/1',background:{elements:[]}};
 const form=new Element(),canvas=new Element(),root=new Element(),buttons={},nodes={};
 const answer=new Element('TEST_ONLY');answer.name='answer';answer.type='textarea';
 const submitter=new Element('submit');submitter.name='action';submitter.setAttribute('formaction',override);
 // This is the DOM named-property collision: form.action is a control collection.
 form.action={toString:()=>'[object RadioNodeList]'};form.setAttribute('action',action);
 form.elements=[answer,submitter];
 root.querySelector=selector=>buttons[selector]||(buttons[selector]=new Element());root.querySelectorAll=()=>[];
 canvas.getContext=()=>({});
 nodes['ink-editor']=root;nodes['ink-canvas']=canvas;nodes['ink-config']={textContent:JSON.stringify(cfg)};
 for(const id of ['ink-document','ink-token','ink-version','ink-status','ink-conflict'])nodes[id]=new Element();
 nodes['ink-status'].dataset={};nodes['ink-document'].setAttribute('form','test-form');nodes['test-form']=form;
 const requests=[],navigations=[],local=new Map(),timers=new Map();let nextTimer=1,inputOptions,openRequest,closed=0,aborted=0,writes=0;
 const recovered=InkModel.clone(doc);recovered.strokes[0].points.push([50,60,.5]);
 const emergencyKey='math-ink-v1:1:lesson:test:emergency';
 if(offlineDraft)local.set(emergencyKey,JSON.stringify({schema:1,user:1,context:cfg.context,document:recovered,fields:{answer:'TEST_ONLY_UNSYNCED'},serverVersion:0,dirty:true,token:'recovered0123456789',updatedAt:123}));
 const flush=async()=>{for(let n=0;n<16;n++)await Promise.resolve();};
 const expireCache=async()=>{await flush();for(const [id,timer] of [...timers])if(timer.ms===2000){timers.delete(id);timer.fn();}await flush();};
 globalThis.window={InkModel,InkInput:{attach:options=>{inputOptions=options;return {reset(){}};}},addEventListener(){}};
 globalThis.document={getElementById:id=>nodes[id],createElement:()=>new Element(),addEventListener(){}};
 globalThis.navigator={maxTouchPoints:0,onLine:!offlineDraft};
 globalThis.location={href:'http://test.local/learn/s02',assign:url=>navigations.push(url)};
 globalThis.crypto={getRandomValues:bytes=>bytes.fill(7)};
 globalThis.localStorage={setItem:(k,v)=>local.set(k,v),getItem:k=>local.get(k),removeItem:k=>local.delete(k)};
 const cacheDB={close(){closed++;},transaction(){
  const tx={abort(){aborted++;tx.onabort?.();},objectStore:()=>({
   get(){const r={result:null};if(cache!=='read-pending')Promise.resolve().then(()=>{r.onsuccess?.();tx.oncomplete?.();});return r;},
   put(){writes++;return {};},
   delete(){const r={};Promise.resolve().then(()=>tx.oncomplete?.());return r;}
  })};return tx;
 }};
 globalThis.indexedDB={open(){
  if(cache==='unavailable')throw Error('unavailable');
  openRequest={result:cacheDB};if(cache!=='open-pending')Promise.resolve().then(()=>openRequest.onsuccess());return openRequest;
 }};
 globalThis.ResizeObserver=class{observe(){}};
 globalThis.requestAnimationFrame=()=>1;
 globalThis.setTimeout=(fn,ms)=>{const id=nextTimer++;timers.set(id,{fn,ms});return id;};globalThis.clearTimeout=id=>timers.delete(id);
 globalThis.AbortController=class{constructor(){this.signal={};}abort(){}};
 globalThis.URL=class{constructor(url){this.pathname=url.endsWith('/login')?'/login':'/learn/s02';}};
 globalThis.FormData=class{
  constructor(){this.data=new Map([['answer',answer.value],['ink_document',nodes['ink-document'].value],['ink_token',nodes['ink-token'].value]]);}
  set(k,v){this.data.set(k,v);}get(k){return this.data.get(k);}
 };
 globalThis.fetch=async(url,options)=>{requests.push({url,options});return {ok,redirected:ok,status:ok?200:404,url:'http://test.local/learn/s02?phase=explanation'};};
 load('mathsite/static/ink.js');
 // Let async draft restoration finish, then invoke the registered real handler.
 await flush();
 if(cache==='open-pending'||cache==='read-pending'){
  assert(!inputOptions.enabled(),'editor waits briefly for local recovery');
  await expireCache();
 }
 assert(inputOptions.enabled(),'cache failures cannot keep the canvas disabled');
 assert(JSON.stringify(window.MathInk.capture().document)===JSON.stringify(offlineDraft?recovered:doc),'server ink or newer unsynced ink survives recovery');
 if(cache==='open-pending'){openRequest.onsuccess();assert(closed===1,'late open is closed instead of replacing restored work');}
 if(cache==='read-pending')assert(aborted===1&&closed===1,'stalled read is aborted and old cache left untouched');
 if(offlineDraft){assert(answer.value==='TEST_ONLY_UNSYNCED'&&JSON.parse(local.get(emergencyKey)).dirty,'unsynced text and ink remain in emergency backup');assert(requests.length===0&&writes===0,'offline recovery neither submits nor overwrites inaccessible cache');return;}
 let prevented=false;
 const pending=form.listeners.submit({preventDefault(){prevented=true;},submitter});
 assert(form.attrs['aria-busy']==='true'&&!form.children[0].hidden,'click immediately shows progress beside form');
 if(cache==='write-pending')await expireCache();
 await pending;
 assert(prevented&&requests.length===1,'submit sends one HTTP request');
 assert(requests[0].url===(override??action??location.href),'request uses the HTML destination, never named controls');
 assert(requests[0].options.body.get('action')==='submit','clicked action is preserved in request body');
 assert(requests[0].options.body.get('answer')==='TEST_ONLY','answer is included');
 assert(JSON.parse(requests[0].options.body.get('ink_document')).schema===1,'ink snapshot accompanies text');
 assert(JSON.stringify(JSON.parse(requests[0].options.body.get('ink_document')))==JSON.stringify(doc),'existing answer can be submitted again with all original ink');
 if(cache==='open-pending'||cache==='read-pending')assert(writes===0,'inaccessible old cache is never overwritten');
 if(cache==='write-pending')assert(writes===1&&aborted===1,'stalled write cannot block resubmission');
 assert(!form.attrs['aria-busy'],'busy state clears after completion');
 if(ok){assert(navigations.length===1&&navigations[0].includes('phase=explanation'),'successful submission enters explanation');assert(local.size===0,'confirmed success clears local draft');}
 else{assert(navigations.length===0&&!form.children[0].hidden&&form.children[0].textContent.includes('提交未成功'),'failure stays on form with a visible explanation');assert(local.size===1,'failure preserves local draft');}
}
(async()=>{
 await check();await check({action:'/learn/s03'});await check({action:'/learn/s03',override:'/learn/s04'});await check({ok:false});
 await check({cache:'open-pending'});await check({cache:'read-pending'});await check({cache:'write-pending'});
 await check({cache:'open-pending',offlineDraft:true});await check({cache:'read-pending',offlineDraft:true});
 print('PASS: submit routing, stalled cache open/read/write recovery, saved/unsynced ink, visible feedback and draft preservation');
})().catch(error=>{print(error.stack);quit(1);});
