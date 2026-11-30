// JavaScriptCore DOM simulation: tests persistence and exports, not browser rendering.
const ROOT='docs/初中数学/diagnostics/pythagorean';
const html=readFile(`${ROOT}/index.html`);
const exam=JSON.parse(html.match(/<script id="exam-data" type="application\/json">(.*?)<\/script>/s)[1]);
function assert(ok,message){if(!ok)throw Error(message);}
class El {
  constructor(id=''){this.id=id;this.value='';this.textContent='';this.dataset={};this.style={};this.listeners={};this.hidden=false;this.disabled=false;this.files=[];}
  addEventListener(type,fn){(this.listeners[type]||=[]).push(fn);}
  async emit(type,event={}){for(const fn of this.listeners[type]||[])await fn({target:this,preventDefault(){},...event});}
  append(){} remove(){} focus(){} select(){} scrollIntoView(){} showModal(){this.open=true;} close(){this.open=false;}
  click(){if(this.download)downloads.push({filename:this.download,payload:JSON.parse(lastBlob.text)});}
}
let document,window,els,controls,storage={},denyStorage=false,denyDownload=false,lastBlob,downloads=[];
const localStorage={getItem:k=>{if(denyStorage)throw Error('denied');return storage[k]||null;},setItem:(k,v)=>{if(denyStorage)throw Error('denied');storage[k]=v;}};
class Blob {constructor(parts){this.text=parts.join('');}}
const URL={createObjectURL(blob){if(denyDownload)throw Error('denied');lastBlob=blob;return 'blob:test';},revokeObjectURL(){}};
function setTimeout(){}function setInterval(){}
function boot(){
  els=new Map();document=new El();document.visibilityState='visible';window=new El();window.confirm=()=>true;window.print=()=>{};
  html.matchAll(/\bid="([^"]+)"/g).forEach(m=>els.set(m[1],new El(m[1])));
  document.getElementById=id=>els.get(id);document.createElement=()=>new El();document.body=new El();
  controls=[];
  for(const q of exam.questions){for(const f of q.fields){const el=els.get(`${q.id}-${f.id}`);el.dataset={question:q.id,response:'field',field:f.id};controls.push(el);}for(const key of ['reasoning','selfStatus','confidence','assistance','assistanceDetail']){const el=els.get(`${q.id}-${key}`);el.dataset={question:q.id,response:key};controls.push(el);}}
  document.querySelectorAll=()=>controls;els.get('exam-data').textContent=JSON.stringify(exam);load(`${ROOT}/exam.js`);
}
async function input(id,value){els.get(id).value=value;await els.get(id).emit('input');}
async function submit(){await els.get('exam-form').emit('submit');assert(els.get('submit-dialog').open,'Submission dialog');await els.get('confirm-submit').emit('click');}
(async()=>{
  boot();assert(els.get('progress-text').textContent.includes('0 / 14'),'Empty progress');
  await input('student-alias','测试学生');await input('Q04-a','9²+12²=225，所以15');await input('Q04-b','17²−8²=225，所以15');await input('Q04-reasoning','<script>not executable</script>\n先找斜边');await input('Q04-confidence','sure');await input('Q04-assistance','independent');
  assert(els.get('progress-text').textContent.includes('1 / 14'),'Count attempted questions, not fields');
  const persisted=Object.values(storage)[0];assert(JSON.parse(persisted).draft.responses.Q04.reasoning.includes('<script>'),'Text is not destroyed by serialization');
  boot();assert(els.get('Q04-a').value.includes('225'),'Restore typed answer after reload');
  await submit();const first=downloads[0].payload;assert(first.status==='submitted'&&first.revision===1&&first.submissionId,'Submission identity');assert(first.responses.Q04.assistance==='independent','Assistance retained');assert(first.responses.Q01.assistance===''&&first.responses.Q01.fields.a==='','Missing evidence not fabricated');assert(first.examSnapshot.questions.length===14&&first.examFingerprint===exam.fingerprint,'Self-contained exam provenance');
  await input('Q04-a','修改后的答案');await els.get('redownload').emit('click');assert(downloads[1].payload.responses.Q04.fields.a!=='修改后的答案','Past submission immutable');
  await submit();assert(downloads[2].payload.revision===2&&downloads[2].payload.responses.Q04.fields.a==='修改后的答案','Revised submission separate');
  const invalid=JSON.parse(JSON.stringify(first));invalid.examId='wrong';els.get('import-file').files=[{size:100,text:async()=>JSON.stringify(invalid)}];await els.get('import-file').emit('change');assert(els.get('restore-note').textContent.includes('导入失败')&&els.get('Q04-a').value==='修改后的答案','Reject wrong-version import without destroying current work');
  els.get('import-file').files=[{size:100,text:async()=>JSON.stringify(first)}];await els.get('import-file').emit('change');assert(els.get('Q04-a').value===first.responses.Q04.fields.a,'Import restores original submission');
  await els.get('save-draft').emit('click');assert(downloads[downloads.length-1].payload.status==='draft','Draft export clearly distinguished');
  storage={};denyStorage=true;boot();await input('Q01-a','25');assert(els.get('save-status').className==='error','Storage denial surfaced');await submit();assert(downloads[downloads.length-1].payload.responses.Q01.fields.a==='25','Export works without localStorage');
  denyDownload=true;await els.get('show-backup').emit('click');assert(JSON.parse(els.get('backup-text').value).responses.Q01.fields.a==='25','Copy fallback complete');await els.get('redownload').emit('click');assert(!els.get('backup-panel').hidden&&els.get('export-status').className==='error','Blocked download copy fallback');
  print('PASS: answer/metadata persistence, reload, immutable submissions, partial submission, revisions, JSON import validation, denied storage and blocked-download fallback. DOM simulation only.');
})().catch(error=>{print(error.stack);throw error;});
