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
}
async function check({action=null,override=null,ok=true}={}){
 const doc={schema:1,width:1000,height:720,grid:true,strokes:[]};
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
 const requests=[],navigations=[],local=new Map();
 globalThis.window={InkModel,InkInput:{attach:()=>({reset(){}})},addEventListener(){}};
 globalThis.document={getElementById:id=>nodes[id],createElement:()=>new Element(),addEventListener(){}};
 globalThis.navigator={maxTouchPoints:0,onLine:true};
 globalThis.location={href:'http://test.local/learn/s02',assign:url=>navigations.push(url)};
 globalThis.crypto={getRandomValues:bytes=>bytes.fill(7)};
 globalThis.localStorage={setItem:(k,v)=>local.set(k,v),getItem:k=>local.get(k),removeItem:k=>local.delete(k)};
 globalThis.indexedDB={open(){throw Error('unavailable');}};
 globalThis.ResizeObserver=class{observe(){}};
 globalThis.requestAnimationFrame=()=>1;
 globalThis.setTimeout=()=>1;globalThis.clearTimeout=()=>{};
 globalThis.AbortController=class{constructor(){this.signal={};}abort(){}};
 globalThis.URL=class{constructor(url){this.pathname=url.endsWith('/login')?'/login':'/learn/s02';}};
 globalThis.FormData=class{
  constructor(){this.data=new Map([['answer',answer.value],['ink_document',nodes['ink-document'].value],['ink_token',nodes['ink-token'].value]]);}
  set(k,v){this.data.set(k,v);}get(k){return this.data.get(k);}
 };
 globalThis.fetch=async(url,options)=>{requests.push({url,options});return {ok,redirected:ok,status:ok?200:404,url:'http://test.local/learn/s02?phase=explanation'};};
 load('mathsite/static/ink.js');
 // Let async draft restoration finish, then invoke the registered real handler.
 for(let n=0;n<8;n++)await Promise.resolve();
 let prevented=false;
 const pending=form.listeners.submit({preventDefault(){prevented=true;},submitter});
 assert(form.attrs['aria-busy']==='true'&&!form.children[0].hidden,'click immediately shows progress beside form');
 await pending;
 assert(prevented&&requests.length===1,'submit sends one HTTP request');
 assert(requests[0].url===(override??action??location.href),'request uses the HTML destination, never named controls');
 assert(requests[0].options.body.get('action')==='submit','clicked action is preserved in request body');
 assert(requests[0].options.body.get('answer')==='TEST_ONLY','answer is included');
 assert(JSON.parse(requests[0].options.body.get('ink_document')).schema===1,'ink snapshot accompanies text');
 assert(!form.attrs['aria-busy'],'busy state clears after completion');
 if(ok){assert(navigations.length===1&&navigations[0].includes('phase=explanation'),'successful submission enters explanation');assert(local.size===0,'confirmed success clears local draft');}
 else{assert(navigations.length===0&&!form.children[0].hidden&&form.children[0].textContent.includes('提交未成功'),'failure stays on form with a visible explanation');assert(local.size===1,'failure preserves local draft');}
}
(async()=>{
 await check();await check({action:'/learn/s03'});await check({action:'/learn/s03',override:'/learn/s04'});await check({ok:false});
 print('PASS: named action controls, submission destination, text/ink payload, visible feedback, redirect and draft preservation');
})().catch(error=>{print(error.stack);quit(1);});
